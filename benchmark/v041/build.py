"""Generate an independent set of multimodal routing and planning challenges."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from random import Random
import secrets

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical, digest
from benchmark.v032.build import verifier
from benchmark.v032.patch import board, read_patch, sheet
from benchmark.v04.build import reference
from benchmark.v04.catalog import ROOT, expressions
from benchmark.v04.contracts import DOMAINS, ROLES, AXES, CHECKS, PROMPT
from benchmark.v04.scenes import instance

DATA = ROOT/"data/v0.4.1"
PUBLIC = ROOT/"output/harbor-v041"
PRIVATE = ROOT/"runs/v041-private"
ARCHIVE = "code2everything-v0.4.1.zip"
TESTS = [*CHECKS,"patch"]
TIERS = {"partial":"Four singleton measurements plus exact group counts",
         "phase":"Three ten-reading parity sweeps, one inversion per sweep"}
BOOT = """## Synchronize the camera and the microphone

The eight camera tiles are in logical order. The eight stereo blocks are
in physical order. Connect tile i to physical block PATCH[i]. The recorder
needs this routing table before Python starts. In main.py include exactly
one top-level assignment PATCH = [...] with a literal list of eight integers,
a permutation of 0..7. The loader reads it from the syntax tree, without
executing your program. Use that mapping for all recordings. The input WAV
is still in physical order. Your code must index it using PATCH.

{measurements}

## Sensor fusion"""


def root(private):
    return PRIVATE/"harbor" if private else PUBLIC


def tasks(private):
    salt = (PRIVATE/"salt").read_text().strip() if private else "C2E-sync-041-public"
    if private and len(salt)!=64:
        raise ValueError("Invalid split salt")
    mappings = set()
    for i,(domain,desc) in enumerate(DOMAINS.items()):
        title,state,vision,sound,action = desc
        for j in range(1 if private else 3):
            for k,(role,job) in enumerate(ROLES.items()):
                seed = sha256(f"{salt}/{domain}/{j}/{role}".encode()).hexdigest()
                rng = Random(seed)
                d = dict(domain=domain,seed=seed,rgb=rng.sample(range(3),3),
                         dx=rng.randrange(1,8),lag=rng.randrange(6,8) if private else rng.randrange(6),
                         flip=rng.randrange(8),weight=rng.choice([-2,-1,1,2]),bias=rng.randrange(5),
                         mask=rng.randrange(1,8),mode=rng.randrange(1,5))
                tier = "partial" if (i+j+k)%3==0 else "phase"
                patch,rows = board(seed,tier)
                if tuple(patch) in mappings or patch==list(range(8)):
                    raise ValueError("Duplicate or trivial routing")
                mappings.add(tuple(patch))
                sensor,law = expressions(d)
                text = PROMPT.format(title=title, state=state, action=action, vision=vision,
                                     sound=sound, sensor=sensor, law=law, role=role, job=job)
                text = text.replace("## Sensor fusion",BOOT.format(measurements=sheet(rows,tier)))
                text = text.replace("frames 8*i through 8*i+7",
                                    "frames 8*PATCH[i] through 8*PATCH[i]+7")
                assert "frames 8*PATCH[i]" in text and "frames 8*i" not in text
                q = dict(id=f"sync-{domain}-{seed[:8]}-{role}",family=domain,role=role,seed=seed,
                         tier=tier,instruction=text)
                spec = dict(id=q["id"],axes=AXES,checks=TESTS,
                            partial="Mean over 56 checks. The same boot constant is checked on each input.",
                            resolved="One source passes all checks on all eight inputs.")
                yield d,q,spec,rows


def package(row):
    d,q,spec,_ = row
    patch,_ = board(q["seed"],q["tier"])
    original = reference(d,q["role"])
    segment = "frames[8*i:8*i+8]"
    if original.count(segment)!=1:
        raise ValueError("Sensor implementation drift")
    source = f"PATCH = {patch!r}\n"+original.replace(segment,"frames[8*PATCH[i]:8*PATCH[i]+8]")
    assert read_patch(source)==patch
    ns = {"__name__":"reference"}
    exec(compile(source,"reference.py","exec"),ns)
    cases = []
    for axis in AXES:
        obj = instance(q,axis)
        hashes = harbor.expected(ns["solve"],obj,CHECKS)
        hashes["patch"] = digest(canonical(patch))
        cases.append(dict(axis=axis,input=obj,expected=hashes))
    for field in ("events","evidence","audio","video"):
        assert len({c["expected"][field] for c in cases[:4]})==4
    sample = instance(q,"sample")
    example = harbor.expected(ns["solve"],sample,CHECKS)
    cfg = harbor.config(q).replace('version = "0.3.0"', 'version = "0.4.1"')
    _,files = harbor.package_task(q,spec,cases,sample,example,source,cfg)
    files["tests/verifier.py"] = verifier()
    return files


def build(private,check,workers):
    rows = list(tasks(private))
    taxonomy = dict(version="0.4.1", domains=DOMAINS, objectives=ROLES,tiers=TIERS,
                    axes=AXES,checks=TESTS,split="holdout" if private else "development",
                    unit="Independent wiring and device per task. One program per task.")
    catalog = {"taxonomy.json":harbor.encode(taxonomy),
               "queries.jsonl":harbor.jsonl(q for d,q,s,r in rows),
               "seeds.jsonl":harbor.jsonl(dict(**d,id=q["id"],measurements=r,tier=q["tier"],
                    source="Synthetic audiovisual calibration board") for d,q,s,r in rows),
               "rubrics.jsonl":harbor.jsonl(s for d,q,s,r in rows)}
    dest = PRIVATE/"catalog" if private else DATA
    for k,b in catalog.items():
        if not check:
            dest.mkdir(parents=True,exist_ok=True)
            (dest/k).write_bytes(b)
        if (dest/k).read_bytes()!=b:
            raise ValueError("Cannot reproduce catalog")
    files = {"catalog/"+k:b for k,b in catalog.items()}
    index = ["# Code2Everything v0.4.1", "", "Run `harbor run -p tasks -a oracle -n 2`.",
             "Give the agent only one instruction and its environment.","",
             "| Scene | Wiring | Objective |","| --- | --- | --- |"]
    with ProcessPoolExecutor(workers) as pool:
        for (_,q,_,_),blobs in zip(rows,pool.map(package,rows),strict=True):
            key = q["id"]
            files.update({f"tasks/{key}/"+k:b for k,b in blobs.items()})
            index.append(f"| {q['family']} | {q['tier']} | [{q['role']}](tasks/{key}/instruction.md) |")
    files["INDEX.md"]=("\n".join(index)+"\n").encode()
    files["manifest.json"]=harbor.encode(dict(count=len(rows),files={k:digest(b) for k,b in files.items()}))
    harbor.materialize(files,root(private),check,ARCHIVE)
    print(len(rows),"tasks",digest(files["manifest.json"]))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private",action="store_true")
    parser.add_argument("--init",action="store_true")
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--workers",type=int,default=3)
    args=parser.parse_args()
    if args.private:
        os.umask(0o077)
    if args.init:
        if not args.private or args.check:
            parser.error("--init creates one new private split")
        PRIVATE.mkdir(exist_ok=False,parents=True)
        (PRIVATE/"salt").write_text(secrets.token_hex(32)+"\n")
    build(args.private,args.check,args.workers)
