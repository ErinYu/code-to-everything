"""Audit frozen routing programs and export first-response and diagnostic outcomes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path

from benchmark.v03 import grade
from benchmark.v03.verifier import canonical, digest
from benchmark.v032.patch import read_patch
from benchmark.v032.repair import replace
from benchmark.v04.collect import MODELS, protocol
from benchmark.v04.report import record
from .build import AXES, TESTS, PRIVATE, root


def diagnostic(task, folder, signature, container):
    """Score a change to just the literal if the submitted mapping is valid but wrong."""
    source = (folder/"submissions"/(task.name+".py")).read_bytes()
    correct = read_patch((task/"solution/reference.py").read_bytes())
    if correct is None:
        raise ValueError("Missing reference permutation")
    proposed = read_patch(source)
    if proposed is None or proposed==correct:
        return {"literal":"missing" if proposed is None else "correct"}
    modified = replace(source,correct)
    out = folder/"counterfactual"/(task.name+".json")
    if not out.exists():
        if container is None:
            raise ValueError("Run --replay to generate the missing diagnostic")
        result = grade.evaluate(task,modified,container)
        out.parent.mkdir(exist_ok=True)
        with out.open("x") as f:
            json.dump(dict(result,manifest=signature,image=container,original=digest(source)),f,indent=2)
    result = json.loads(out.read_bytes())
    cases = result["cases"]
    if (result["source_sha256"]!=digest(modified) or result["original"]!=digest(source)
            or result["manifest"]!=signature or result["task"]!=task.name
            or [case["axis"] for case in cases]!=AXES
            or any(set(c["checks"])!=set(TESTS) or c["passed"]!=all(c["checks"].values()) for c in cases)
            or result["resolved"]!=all(c["passed"] for c in cases)):
        raise ValueError("Stale or invalid counterfactual replay")
    return dict(literal="wrong",replay_pass=int(result["resolved"]),
                replay_timeouts=sum(c["error"]=="Timeout" for c in cases))


def export(out,replay=False,workers=2):
    dest = root(True)
    tasks = grade.verify(dest)
    signature = digest((dest/"manifest.json").read_bytes())
    plan = protocol(True,(dest/"catalog/queries.jsonl").read_bytes())
    container = grade.image(dest/"tasks"/tasks[0]["id"]) if replay else None

    def audit(job):
        model,q = job
        folder = PRIVATE/"models"/model
        if (folder/"protocol.json").read_bytes()!=canonical(plan):
            raise ValueError("Sampling protocol mismatch")
        score = record(folder,q,model,signature,AXES,TESTS)
        followup = diagnostic(dest/"tasks"/q["id"],folder,signature,container)
        return dict(model=model,domain=q["family"],role=q["role"],tier=q["tier"],**score,**followup)

    with ThreadPoolExecutor(workers) as pool:
        jobs = [(m,q) for m in MODELS for q in tasks]
        rows = list(pool.map(audit,jobs))
    fields = ["model","domain","role","tier","finish","passed","failed_inputs","errors",
              "timeouts","output_tokens","reasoning_tokens",*TESTS,"literal","replay_pass","replay_timeouts"]
    with out.open("x",newline="") as file:
        writer = csv.DictWriter(file,fieldnames=fields,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"outcomes",signature)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--replay",action="store_true",help="Run missing diagnostic controls in Docker")
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    export(args.out,args.replay,args.workers)
