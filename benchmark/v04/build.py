"""Build isolated Harbor tasks from the taxonomy and recording seeds."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical, digest
from .catalog import HERE, PRIVATE, DATA, VERSION, ZIP, root, records, queries, expressions
from .contracts import AXES, CHECKS
from .scenes import instance


def reference(device,role):
    sensor,law = expressions(device)
    # Only generator-owned arithmetic and numeric installation parameters enter the source.
    return "\n\n".join([(HERE/(role+".py")).read_text(), (HERE/"media.py").read_text(),
                          "def sensors(P,L,R):\n"+sensor+"\n    return V,W",
                          "def step(i,h,x,u,v,w):\n"+law+"\n    return [z,o,r]", harbor.BOOT])


def task(row):
    device,q,spec = row
    source = reference(device,q["role"])
    env = {"__name__":"oracle"}
    exec(compile(source,"reference.py","exec"),env)
    cases = []
    for axis in AXES:
        obj = instance(q,axis)
        cases.append(dict(axis=axis,input=obj,expected=harbor.expected(env["solve"],obj,CHECKS)))
    for part in ("events","evidence","video","audio"):
        if len({c["expected"][part] for c in cases[:4]})!=4:
            raise ValueError(f"Degenerate interventions in {q['id']} for {part}")
    sample = instance(q,"sample")
    example = harbor.expected(env["solve"],sample,CHECKS)
    cfg = harbor.config(q).replace('version = "0.3.0"',f'version = "{VERSION}"')
    _,payload = harbor.package_task(q,spec,cases,sample,example,source,cfg)
    return q["id"],payload


def build(private,check,workers):
    catalog = records(private)
    dest = PRIVATE/"catalog" if private else DATA
    for name,blob in catalog.items():
        if not private and not check:
            dest.mkdir(parents=True,exist_ok=True)
            (dest/name).write_bytes(blob)
        if (dest/name).read_bytes()!=blob:
            raise ValueError("Catalog drift")
    rows = [(d,q,json.loads(r)) for (d,q),r in zip(queries(private),catalog["rubrics.jsonl"].splitlines(),strict=True)]
    files = {"catalog/"+k:v for k,v in catalog.items()}
    index = ["# Code2Everything v0.4","", "Run `harbor run -p tasks -a oracle -n 2` with Docker.",
             "Give the agent only the instruction and environment for one task.",
             "A pass requires all checks across all eight inputs.","",
             "| Domain | Objective | Task |","| --- | --- | --- |"]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for (d,q,spec),(key,payload) in zip(rows,pool.map(task,rows),strict=True):
            if q["id"]!=key or spec["id"]!=key:
                raise ValueError("Misaligned task")
            files.update({"tasks/"+key+"/"+k:v for k,v in payload.items()})
            index.append(f"| {q['family']} | {q['role']} | [{key}](tasks/{key}/instruction.md) |")
            print(key,flush=True)
    files["INDEX.md"]=("\n".join(index)+"\n").encode()
    files["manifest.json"]=harbor.encode(dict(count=len(rows),files={k:digest(v) for k,v in files.items()}))
    harbor.materialize(files,root(private),check,ZIP)
    if not check:
        for folder in (root(private)/"tasks").glob("*/solution"):
            folder.chmod(0o755)
            (folder/"reference.py").chmod(0o644)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true")
    p.add_argument("--check",action="store_true")
    p.add_argument("--workers",type=int,default=3)
    args=p.parse_args()
    if args.private:
        os.umask(0o077)
    build(args.private,args.check,args.workers)
