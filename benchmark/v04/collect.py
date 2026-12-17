"""Bounded single-response collection. No model code is executed here."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from benchmark.generate import request_completion, extract
from benchmark.v03.verifier import digest, canonical
from .catalog import DATA, PRIVATE, ROOT

MODELS = ("gpt-6.3-astra", "gpt-6.2-astra", "deepseek-v4-pro", "deepseek-flash")
PREFIX = ("Return only the complete Python source for main.py. No Markdown, no explanation, no tools, "
          "no file access, no questions. A harness will save the response. Solve in one response.\n\n")


def codex(model, prompt, *, disable_extra=()):
    args = [os.environ["CODEX_APP_RUNTIME_CLI_PATH"],"exec","--ephemeral","--ignore-user-config",
            "--skip-git-repo-check","-s","read-only","--json","--color","never","-m",model,
            "-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"']
    for tool in ("apps","shell_tool","unified_exec","multi_agent","hooks",*disable_extra):
        args.extend(["--disable",tool])
    allowed = {"PATH","HOME","LANG","USER","LOGNAME","TMPDIR","SHELL","LC_ALL","TERM",
               "HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY"}
    env = {k:v for k,v in os.environ.items() if k.upper() in allowed}
    with tempfile.TemporaryDirectory() as wd:
        path=Path(wd)/"answer"
        proc=subprocess.run(args+["-o",str(path),"-"],cwd=wd,input=prompt.encode(),
                            capture_output=True,env=env,timeout=1800)
        events=[json.loads(line) for line in proc.stdout.splitlines() if line.strip().startswith(b"{")]
        final=[e for e in events if e["type"]=="turn.completed"]
        if not final:
            raise RuntimeError("No completed turn, CLI exit "+str(proc.returncode))
        items=Counter(e["item"]["type"] for e in events if e["type"]=="item.completed")
        # In a Python-mediated episode, preserve the final script if a tool event
        # accompanied it. Native execution remains disabled by the caller.
        permitted={"agent_message","reasoning","error"}
        if disable_extra:
            permitted.add("tool_call")
        invalid=(len(final)!=1 or items["agent_message"]!=1 or
                 bool(set(items)-permitted) or
                 any("rerout" in e["type"] for e in events))
        extra={}
        if disable_extra:
            extra["native_events"]=[dict(name=str(e["item"].get("name",""))[:70],
                                         status=e["item"].get("status"))
                                    for e in events if e["type"]=="item.completed"
                                    and e["item"]["type"]=="tool_call"]
        return dict(content=path.read_text() if path.exists() else "", usage=final[0].get("usage"),
                    finish_reason="protocol" if invalid else "stop",items=items,
                    effort="medium", model_returned=None,attempts=1,**extra)


def locations(private,firmware=False,channels=False):
    cat = PRIVATE/"catalog" if private else DATA
    results = PRIVATE if private else ROOT/"runs/v04-dev"
    if channels:
        return cat/"channels",results/"channels"
    return (cat/"firmware",results/"firmware") if firmware else (cat,results)


def config(private,firmware=False,channels=False,thinking=False):
    path,_ = locations(private,firmware,channels)
    rows = (path/"queries.jsonl").read_bytes()
    return protocol(private,rows,thinking)


def protocol(private,rows,thinking=False):
    return dict(catalog=digest(rows),prefix=digest(PREFIX.encode()),models=MODELS,
                format="entire source or one fenced block",n=1,tools=False,
                deepseek=(dict(thinking=True,effort="high",max_tokens=12288) if thinking
                          else dict(temperature=0,thinking=False,max_tokens=12288)),
                codex=dict(effort="medium"), primary="all checks on all 8 inputs",
                timeout_seconds=20, unit="task", split="private" if private else "development")


def collect(folder, model, q, live, thinking=False):
    key=q["id"]
    path=folder/"records"/(key+".json")
    code=folder/"submissions"/(key+".py")
    prompt=PREFIX+q["instruction"]
    signature=dict(id=key,model=model,prompt=digest(prompt.encode()))
    if not path.exists():
        if not live:
            raise RuntimeError("Missing response. Use --live for collection.")
        start=time.monotonic()
        response=(codex(model,prompt) if model.startswith("gpt-")
                  else request_completion(model,prompt,12288,thinking=thinking))
        with path.open("x") as file:
            json.dump(dict(request=signature,elapsed=time.monotonic()-start,response=response),file)
    entry=json.loads(path.read_text())
    if entry["request"]!=signature:
        raise ValueError("Prompt or model drift")
    response=entry["response"]
    text="" if response["finish_reason"]=="protocol" else extract(response["content"])
    source=text.encode()
    if not code.exists():
        with code.open("xb") as f:
            f.write(source)
    if code.read_bytes()!=source:
        raise ValueError("Changed submission")
    return response["finish_reason"],len(source)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--firmware",action="store_true")
    group.add_argument("--channels",action="store_true")
    group.add_argument("--routing",action="store_true")
    p.add_argument("--model",choices=MODELS, required=True)
    p.add_argument("--live",action="store_true")
    p.add_argument("--thinking",action="store_true",help="Separate DeepSeek reasoning control")
    p.add_argument("--limit",type=int,default=1)
    p.add_argument("--workers",type=int,default=2)
    args=p.parse_args()
    os.umask(0o077)
    catalog,workspace=locations(args.private,args.firmware,args.channels)
    if args.routing:
        from benchmark.v041.build import DATA as SYNC_DATA, PRIVATE as SYNC_PRIVATE
        catalog=SYNC_PRIVATE/"catalog" if args.private else SYNC_DATA
        workspace=SYNC_PRIVATE if args.private else ROOT/"runs/v041-dev"
    if args.thinking and not args.model.startswith("deepseek-"):
        p.error("The extra reasoning condition is for DeepSeek only")
    folder=workspace/("thinking" if args.thinking else "models")/args.model
    for name in ["records","submissions"]:
        (folder/name).mkdir(parents=True,exist_ok=True)
    lock=folder/"protocol.json"
    wanted=canonical(protocol(args.private,(catalog/"queries.jsonl").read_bytes(),args.thinking))
    if not lock.exists():
        lock.write_bytes(wanted)
    if lock.read_bytes()!=wanted:
        raise ValueError("Protocol drift")
    jobs=list(map(json.loads,(catalog/"queries.jsonl").read_text().splitlines()))
    pending=[]
    for q in jobs:
        if (folder/"records"/(q["id"]+".json")).exists():
            collect(folder,args.model,q,False)
        else:
            pending.append(q)
    print("Missing",len(pending),"of",len(jobs),flush=True)
    if not pending:
        return
    if not args.live or args.limit<1:
        p.error("Provide --live and a positive --limit to make requests")
    failed=0
    with ThreadPoolExecutor(args.workers) as pool:
        futures={pool.submit(collect,folder,args.model,q,True,args.thinking):q["id"]
                 for q in pending[:args.limit]}
        for f in as_completed(futures):
            try:
                print(futures[f],f.result(),flush=True)
            except Exception as e:
                failed+=1
                print(futures[f],"ERROR",type(e).__name__,str(e)[:120],flush=True)
    if failed:
        raise SystemExit(f"{failed} acquisition errors. No scores imputed.")


if __name__=="__main__":
    main()
