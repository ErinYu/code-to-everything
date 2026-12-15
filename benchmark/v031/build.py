"""Build the v0.3.1 challenge, keeping previously released task contracts intact."""
import argparse
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical
from .seeds import ROOT, PRIVATE, PUBLIC, AXES, FACTORS, instance, catalog, digest, planted
from .contracts import JOBS, CHECKS

HERE = Path(__file__).resolve().parent
ARCHIVE = "code2everything-v0.3.1.zip"
DATA = ROOT/"data/v0.3.1"
SOLVE = """def solve(data):
    result = {"wiring": correct(data)}
    if "offers" in data:
        result.update(reconcile(data))
        cues = result["cues"]
    else:
        cues = trace(data["rows"], data["gain"], data["gap"])
    if "profiles" in data:
        value, starts, profiles = cycle_select(cues, data["cost"], data["light"],
                                               data["voice"], data["profiles"])
        render(cues, starts)
        result.update(value=value, starts=starts, profiles=profiles)
    return result
"""


def source_for(device,role):
    if role=="cut":
        return harbor.reference(device,role)
    parts = [device.code,(harbor.HERE/"panel.py").read_text()]
    if role!="encore":
        parts.append((HERE/"splice.py").read_text())
    if role!="splice":
        parts.extend((HERE/name).read_text() for name in ("encore.py","media.py"))
    return "\n\n".join(parts+[SOLVE,harbor.BOOT])


def task(args):
    device, q = args
    role,seed = q["role"],q["seed"]
    axes = AXES if role=="cut" else AXES+FACTORS
    spec = dict(id=q["id"], checks=CHECKS[role],axes=list(axes),
                partial="Mean of check fractions across equally weighted inputs.",
                resolved="One frozen source must pass every check on every input.")
    source = source_for(device,role)
    scope = {"__name__":"oracle"}
    exec(compile(source,"reference.py","exec"),scope)
    # Compute target answers with the known installation. The packaged reference must
    # independently recover the wiring from observations and reproduce these targets.
    def answer(obj):
        panel = obj["panel"]
        if panel is None:
            w = []
        else:
            mode = "stress" if panel["errors"] else "paired"
            expected,w = planted(seed,role,mode)
            if panel!=expected:
                raise ValueError("Marker mismatch")
        scope["register"] = lambda _: w
        return harbor.expected(scope["solve"],obj,spec["checks"])

    cases = []
    for axis in axes:
        obj = instance(seed,role,axis)
        cases.append(dict(axis=axis,input=obj,expected=answer(obj)))
    if len({canonical(c["expected"]) for c in cases[:4]})!=4:
        raise ValueError("Unidentifiable panel edits on "+q["id"])
    sample = instance(seed,role,"sample")
    config = harbor.config(q).replace('version = "0.3.0"', 'version = "0.3.1"')
    return harbor.package_task(q,spec,cases,sample,answer(sample),source,config)


def generate(private=False, workers=2):
    rows = list(catalog(private))
    if len(rows)!=(16 if private else 32):
        raise ValueError("Incomplete mechanism split")
    # Only serializable source text crosses the worker boundary.
    from types import SimpleNamespace
    jobs = [(SimpleNamespace(code=f.code),q) for f,q in rows]
    files, seeds, rubrics = {}, {}, []
    index = ["# Code2Everything v0.3.1", "", "Private evaluation" if private else "Development",
             "", "Run `harbor run -p tasks -a oracle -n 2` in the extracted directory.",
             "Keep the catalog, tests and solutions outside agent workspaces.",
             "A task passes when one program earns full credit on every input.",
             "", "| Device | Assignment | Rubric |", "| --- | --- | --- |"]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for (f,q),(rubric,package) in zip(rows,pool.map(task,jobs)):
            key = q["id"]
            seeds[q["seed"]] = dict(id=q["seed"],mechanism=f.key,scenario=f.title,contract=f.spec,
                                    source="Original synthetic discrete-time system",
                                    tier=q["tier"])
            rubrics.append(rubric)
            root = "tasks/"+key
            index.append(f"| {f.key} | [{q['role']}]({root}/instruction.md) | [Checks]({root}/tests/rubric.json) |")
            files.update({root+"/"+name:blob for name,blob in package.items()})
            print(key,flush=True)
    files["INDEX.md"] = ("\n".join(index)+"\n").encode()
    files["catalog/seeds.jsonl"] = harbor.jsonl(seeds.values())
    files["catalog/queries.jsonl"] = harbor.jsonl(q for _,q in rows)
    files["catalog/rubrics.jsonl"] = harbor.jsonl(rubrics)
    files["catalog/taxonomy.json"] = harbor.encode(dict(
        version="0.3.1", split="private_eval" if private else "development",
        roles=JOBS, units="one standalone program per job and device",
        tiers={"anchor":["cut"],"advanced":["splice","encore","premiere"]},
        common_axes=list(AXES), advanced_extra_axes=list(FACTORS)))
    files["manifest.json"] = harbor.encode(dict(count=len(rows),
        files={key:digest(blob) for key,blob in files.items()}))
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private",action="store_true")
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--workers",type=int,default=2)
    args = parser.parse_args()
    if args.private:
        os.umask(0o077)
    dest = PRIVATE/"harbor" if args.private else PUBLIC
    files = generate(args.private,args.workers)
    if not args.private:
        for name,blob in files.items():
            if name.startswith("catalog/"):
                path = DATA/Path(name).name
                if not args.check:
                    DATA.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(blob)
                if path.read_bytes()!=blob:
                    raise ValueError("Stale catalog")
    harbor.materialize(files,dest,args.check,ARCHIVE)


if __name__=="__main__":
    main()
