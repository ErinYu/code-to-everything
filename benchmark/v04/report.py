"""Audit one first-response experiment. Export task counts without code, seeds or private IDs."""
import argparse
import csv
import json
from pathlib import Path

from benchmark.generate import extract
from benchmark.v03.grade import verify
from benchmark.v03.verifier import canonical, digest
from . import firmware, hardware
from .analysis import TRACKS, CHECK_COLUMNS, MODELS, read, summarize
from .catalog import root
from .contracts import AXES
from .collect import config, locations, PREFIX


def record(folder,q,model,signature,axes,checks):
    key = q["id"]
    source = (folder/"submissions"/(key+".py")).read_bytes()
    raw = json.loads((folder/"records"/(key+".json")).read_bytes())
    if raw["request"]!=dict(id=key,model=model,prompt=digest((PREFIX+q["instruction"]).encode())):
        raise ValueError("Mismatched request")
    response = raw["response"]
    if model.startswith("deepseek-") and response["model_returned"]!=model:
        raise ValueError("Unexpected model alias")
    finish = response["finish_reason"]
    content = "" if finish=="protocol" else extract(response["content"])
    if content.encode()!=source:
        raise ValueError("Edited submission")
    if model.startswith("gpt-"):
        if finish!="protocol" and (response["items"].get("agent_message")!=1 or
                set(response["items"])-{"agent_message","reasoning","error"}):
            raise ValueError("Protocol mismatch")
    report = json.loads((folder/"scores"/(key+".json")).read_bytes())
    if (report["manifest"]!=signature or report["source_sha256"]!=digest(source)
            or report["task"]!=key or [c["axis"] for c in report["cases"]]!=axes):
        raise ValueError("Stale score")
    cases = report["cases"]
    for c in cases:
        flags = c["checks"]
        if (set(flags)!=set(checks) or any(type(x) is not bool for x in flags.values())
                or c["passed"] is not all(flags.values()) or c["score"]!=sum(flags.values())/len(flags)
                or (c["error"] and any(flags.values()))):
            raise ValueError("Inconsistent input checks")
    # Match Python 3.11 in the verifier. Newer hosts may use compensated sum().
    total = 0.0
    for case in cases:
        total += case["score"]
    if (report["resolved"] is not all(c["passed"] for c in cases)
            or report["score"]!=total/len(cases)):
        raise ValueError("Inconsistent task checks")
    usage = response.get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    return dict(finish=finish,passed=int(report["resolved"]),
                output_tokens=usage.get("output_tokens",usage.get("completion_tokens")),
                reasoning_tokens=usage.get("reasoning_output_tokens",details.get("reasoning_tokens")),
                failed_inputs=sum(not c["passed"] for c in cases),
                errors=sum(bool(c["error"]) and c["error"]!="Timeout" for c in cases),
                timeouts=sum(c["error"]=="Timeout" for c in cases),
                **{k:sum(c["checks"][k] for c in cases) for k in checks})


def export(path,thinking=False):
    rows = []
    for track,(_,_,checks) in TRACKS.items():
        if thinking and track!="channels":
            continue
        chip,matched = track=="firmware",track=="channels"
        _,workspace = locations(True,chip,matched)
        package = hardware.location(True,matched) if chip or matched else root(True)
        axes = firmware.AXES if chip or matched else AXES
        signature = digest((package/"manifest.json").read_bytes())
        queries = verify(package)
        settings = config(True,chip,matched,thinking)
        if digest((package/"catalog/queries.jsonl").read_bytes())!=settings["catalog"]:
            raise ValueError("Collector and package disagree")
        for model in (MODELS[2:] if thinking else MODELS):
            folder = workspace/("thinking" if thinking else "models")/model
            if (folder/"protocol.json").read_bytes()!=canonical(settings):
                raise ValueError("Changed protocol")
            for sub,ext in (("submissions",".py"),("records",".json"),("scores",".json")):
                if {p.stem for p in (folder/sub).glob("*"+ext)}!={q["id"] for q in queries}:
                    raise ValueError(f"Incomplete {model} {track} {sub}")
            devices = {}
            for q in queries:
                domain = q["family"]
                names = devices.setdefault(domain,[])
                if q["seed"] not in names:
                    names.append(q["seed"])
                rows.append(dict(model=model,track=track,domain=domain,device=names.index(q["seed"])+1,
                                 role=q["role"],**record(folder,q,model,signature,axes,checks)))
    fields = ["model","track","domain","device","role","finish","passed","failed_inputs",
              "errors","timeouts","output_tokens","reasoning_tokens",*CHECK_COLUMNS]
    with path.open("x",newline="") as file:
        writer = csv.DictWriter(file,fieldnames=fields,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return summarize(read(path),thinking)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--thinking",action="store_true")
    args=p.parse_args()
    results=export(args.out,args.thinking)
    for model,r in results.items():
        print(model,r["total"])
