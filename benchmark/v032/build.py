"""Assemble deterministic Harbor tasks without shipping the private mixers."""
import argparse
import inspect
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical, digest
from .contracts import AXES, JOBS, CHECKS
from .scenes import instance
from .patch import board, read_patch
from .seeds import ARCHIVE, DATA, PUBLIC, PRIVATE, catalog, rule

HERE = Path(__file__).resolve().parent


def verifier():
    # Extend the existing decoder only inside this version's isolated verifier.
    # The visible smoke script gets no digest of the boot constant.
    base = (harbor.HERE/"verifier.py").read_text()
    prefix, execution = base.split("def execute(", 1)
    hook = '''
decode_media = decode


def decode(root, n, keys):
    result = decode_media(root, n, set(keys)-{"patch"})
    patch = read_patch(Path("/app/main.py").read_bytes())
    if patch is not None:
        result["patch"] = digest(canonical(patch))
    return result


'''
    return (prefix+"import ast\n\n"+inspect.getsource(read_patch)+hook+"def execute("+execution).encode()


def task(pair):
    device, q = pair
    patch, _ = board(q["seed"], q["tier"])
    source = "\n\n".join([(HERE/"game.py").read_text(), (HERE/"stage.py").read_text(),
                           f"DEVICE = {device!r}\nROLE = {q['role']!r}\nPATCH = {patch!r}", harbor.BOOT])
    ns = {"__name__": "oracle"}
    exec(compile(source, "reference.py", "exec"), ns)
    spec = dict(id=q["id"], checks=CHECKS, axes=list(AXES),
                partial="Mean fraction of checks passed across equally weighted inputs.",
                resolved="One source passes every check on all eight inputs.")
    cases = []
    for axis in AXES:
        obj = instance(device, q, axis)
        hashes = harbor.expected(ns["solve"], obj, CHECKS[:-1])
        hashes["patch"] = digest(canonical(patch))
        cases.append(dict(axis=axis, input=obj, expected=hashes))
    if len({c["expected"]["events"] for c in cases[:4]}) != 4:
        raise ValueError("Indistinguishable interventions")
    sample = instance(device, q, "sample")
    config = harbor.config(q).replace('version = "0.3.0"', 'version = "0.3.2"')
    example = harbor.expected(ns["solve"], sample, CHECKS[:-1])
    _, files = harbor.package_task(q, spec, cases, sample, example, source, config)
    files["tests/verifier.py"] = verifier()
    return spec, files


def generate(private=False, workers=3):
    rows = list(catalog(private))
    files, seeds, rubrics = {}, [], []
    index = ["# Code2Everything v0.3.2", "", "Private evaluation" if private else "Development",
             "", "Run `harbor run -p tasks -a oracle -n 2` after extraction.",
             "Expose only the instruction and agent environment to each solver.",
             "Count a task as passed only when its reward is 1.", "",
             "| Device | Contract | Checks |", "| --- | --- | --- |"]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for (device, q), (spec, package) in zip(rows, pool.map(task, rows)):
            key = q["id"]
            seeds.append(dict(id=q["seed"], device=device["key"], scenario=device["title"],
                              law=rule(device), objective=JOBS[q["role"]], tier=q["tier"],
                              captures=board(q["seed"], q["tier"])[1],
                              source="Original synthetic projection and audio controller"))
            rubrics.append(spec)
            root = "tasks/"+key
            index.append(f"| {q['family']} | [{q['role']}]({root}/instruction.md) | [Checks]({root}/tests/rubric.json) |")
            files.update({root+"/"+k: v for k, v in package.items()})
            print(key, flush=True)
    files["INDEX.md"] = ("\n".join(index)+"\n").encode()
    files["catalog/seeds.jsonl"] = harbor.jsonl(seeds)
    files["catalog/queries.jsonl"] = harbor.jsonl(q for _, q in rows)
    files["catalog/rubrics.jsonl"] = harbor.jsonl(rubrics)
    files["catalog/taxonomy.json"] = harbor.encode(dict(
        version="0.3.2", split="private_eval" if private else "development", roles=JOBS,
        unit="One fixed program per controller and contract", axes=AXES,
        tiers={"direct": "7 singleton counts", "partial": "4 singleton counts and group counts",
               "phase": "three phase sweeps with one inverted reading each"},
        sensors=["blind", "vision", "sound", "joint"], checks=CHECKS))
    files["manifest.json"] = harbor.encode(dict(count=len(rows),
        files={k: digest(v) for k, v in files.items()}))
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if args.private:
        os.umask(0o077)
    files = generate(args.private, args.workers)
    if not args.private:
        for name, blob in files.items():
            if name.startswith("catalog/"):
                path = DATA/Path(name).name
                if not args.check:
                    DATA.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(blob)
                if path.read_bytes() != blob:
                    raise ValueError("Catalog drift")
    dest = PRIVATE/"harbor" if args.private else PUBLIC
    harbor.materialize(files, dest, args.check, ARCHIVE)
    # Harbor uploads the solution directory as root and runs it as the agent.
    # The enclosing private package stays owner-only on the evaluator host.
    if not args.check:
        for folder in (dest/"tasks").glob("*/solution"):
            folder.chmod(0o755)
            (folder/"reference.py").chmod(0o644)


if __name__ == "__main__":
    main()
