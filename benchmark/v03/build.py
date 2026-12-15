"""Build a standalone local Harbor dataset. Private mechanism sources are never required for dev."""
import argparse
import gzip
import json
import os
from contextlib import chdir
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .contracts import CHECKS, JOBS, DENSE_STUDIO
from .seeds import ROOT, HERE, PRIVATE, AXES, instance, catalog, families, digest
from .verifier import canonical, decode

PUBLIC = ROOT/"output/harbor-v03"
DATA = ROOT/"data/v0.3"
TEST = """#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
chmod 700 /tests /logs/verifier
exec python -IB /tests/verifier.py
"""
SOLVE = """#!/bin/bash
set -euo pipefail
cp /solution/reference.py /app/main.py
"""
BOOT = """import sys, json
from pathlib import Path

if __name__ == "__main__":
    answer = solve(json.load(sys.stdin))
    Path("result.json").write_text(json.dumps(answer))
"""


def config(q):
    return f'''schema_version = "1.4"
artifacts = [{{ source = "/app/main.py", destination = "main.py" }}]

[task]
name = "code2everything/{q['id']}"
version = "0.3.0"

[metadata]
category = "{q['role']}"
tags = ["code2everything", "{q['family']}", "{q['tier']}"]

[agent]
user = "agent"
timeout_sec = 900.0

[verifier]
user = "root"
environment_mode = "separate"
timeout_sec = 180.0

[environment]
workdir = "/app"
cpus = 1
memory_mb = 1024
storage_mb = 4096
'''


def reference(family, role):
    panel = "" if role == "replay" else (HERE/"panel.py").read_text()
    return "\n\n".join([family.code, panel, (HERE/f"{role}.py").read_text(), BOOT])


def expected(solver, payload, keys):
    with tempfile.TemporaryDirectory() as work, chdir(work):
        value = solver(json.loads(canonical(payload)))
        Path("result.json").write_bytes(canonical(value))
        hashes = decode(Path.cwd(), len(payload["rows"]), keys)
        if set(hashes) != set(keys):
            raise ValueError("Incomplete reference output")
        return hashes


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2)+"\n").encode()


def build_task(family, q):
    role = q["role"]
    spec = dict(id=q["id"], checks=CHECKS[role], axes=list(AXES),
                partial="Mean of required check fractions across six equally weighted inputs.",
                resolved="All checks on every input with one frozen source.")
    source = reference(family, role)
    scope = {"__name__": "oracle"}
    exec(compile(source, "authored_reference.py", "exec"), scope)
    cases = []
    for axis in AXES:
        obj = instance(q["seed"], role, axis, q["tier"])
        cases.append(dict(axis=axis, input=obj, expected=expected(scope["solve"], obj, spec["checks"])))
    if len({canonical(r["expected"]) for r in cases[:4]}) != 4:
        raise ValueError(f"Non-identifiable edits on {q['id']}")
    sample = instance(q["seed"], role, "sample")
    example_hash = expected(scope["solve"], sample, spec["checks"])
    return package_task(q, spec, cases, sample, example_hash, source, config(q))


def package_task(q, spec, cases, sample, example_hash, source, task_config):
    """Package already evaluated examples without exposing the verifier to the agent."""
    check = (HERE/"verifier.py").read_text().split("def execute(")[0]
    check += (f"expected = {example_hash!r}\nactual = decode(Path.cwd(), 8, expected)\n"
              "print({k: actual.get(k) == v for k,v in expected.items()})\n"
              "sys.exit(0 if actual == expected else 1)\n")
    base = (ROOT/"environment/Dockerfile").read_text().split("COPY worker.py")[0]
    return spec, {
        "instruction.md": q["instruction"].encode(),
        "task.toml": task_config.encode(),
        "environment/Dockerfile": (base+"WORKDIR /app\nCOPY example.json smoke.py /app/\n"
                                   "RUN useradd --create-home --shell /bin/bash agent "
                                   "&& touch main.py && chown -R agent:agent /app\n").encode(),
        "environment/docker-compose.yaml": b"services:\n  main:\n    network_mode: none\n",
        "environment/requirements.txt": (ROOT/"environment/requirements.txt").read_bytes(),
        "environment/example.json": canonical(sample)+b"\n",
        "environment/smoke.py": check.encode(),
        "tests/cases.json.gz": gzip.compress(canonical(cases), mtime=0),
        "tests/rubric.json": encode(spec),
        "tests/verifier.py": (HERE/"verifier.py").read_bytes(),
        "tests/test.sh": TEST.encode(),
        "solution/solve.sh": SOLVE.encode(),
        "solution/reference.py": source.encode(),
    }


def jsonl(rows):
    return b"".join(canonical(row)+b"\n" for row in rows)


def generate(private=False, include=None):
    files, seeds, queries, rubrics = {}, {}, [], []
    seen = set()
    for family, q in catalog(private):
        if include is not None and q["id"] not in include:
            continue
        if q["id"] in seen:
            raise ValueError("Duplicate identifier")
        seen.add(q["id"])
        rubric, package = build_task(family, q)
        seeds[q["family"]] = dict(id=q["seed"], mechanism=family.key, scenario=family.title,
                                  contract=family.spec, source="Original synthetic discrete-time system")
        queries.append(q)
        rubrics.append(rubric)
        files.update({f"tasks/{q['id']}/{name}": value for name, value in package.items()})
    expected_count = len(include) if include is not None else 12 if private else 24
    if len(seen) != expected_count:
        raise ValueError("Incomplete mechanism set")
    files["catalog/seeds.jsonl"] = jsonl(seeds.values())
    files["catalog/queries.jsonl"] = jsonl(queries)
    files["catalog/rubrics.jsonl"] = jsonl(rubrics)
    files["catalog/taxonomy.json"] = encode(dict(
        version="0.3.0", split="private_eval" if private else "development",
        unit="one frozen Python program per mechanism and job", roles=JOBS,
        variants={"studio_dense": DENSE_STUDIO},
        axes=dict(base="nominal", A="gain", B="gap", AB="both",
                  stress="long unseen input", boundary="zeroes, ties and extreme inputs")))
    table = ["# Code2Everything v0.3", "", "Private evaluation" if private else "Public development",
             "", "Extract the archive and run `harbor run -p tasks -a oracle -n 2` with Docker.",
             "Give the agent only the task instruction and environment. Keep solutions, tests and the catalog outside its workspace.",
             "One main.py must pass all six inputs. The Harbor reward gives partial credit.",
             "Report the fraction of tasks with reward 1.0 separately for each split and job.",
             "", "| Mechanism | Job | Rubric |", "| --- | --- | --- |"]
    for q in queries:
        t = "tasks/"+q["id"]
        table.append(f"| {q['family']} | [{q['role']}]({t}/instruction.md) | [Checks]({t}/tests/rubric.json) |")
    files["INDEX.md"] = ("\n".join(table)+"\n").encode()
    files["manifest.json"] = encode(dict(count=len(queries), files={k:digest(v) for k,v in files.items()}))
    return files


def materialize(files, dest, check=False, archive="code2everything-v0.3.zip"):
    package = dest/archive
    if dest.is_symlink() or dest.parent.is_symlink():
        raise ValueError("Unsafe destination")
    for p in dest.rglob("*"):
        if p.is_symlink() or (p.is_file() and p != package and p.relative_to(dest).as_posix() not in files):
            raise ValueError(f"Unexpected generated file {p}")
    for name, blob in files.items():
        path = dest/name
        if not check:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(blob)
            if name.endswith(".sh"):
                path.chmod(0o755)
        if path.read_bytes() != blob:
            raise ValueError(f"Drift in {name}")
    if not check:
        with ZipFile(package, "w") as z:
            for name, blob in sorted(files.items()):
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644)<<16
                z.writestr(info, blob, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(package) as z:
        if z.namelist() != sorted(files) or any(z.read(name)!=blob for name,blob in files.items()):
            raise ValueError("Archive contents differ")
    print(dest, digest(package.read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    if args.private:
        os.umask(0o077)
    dest = PRIVATE/"harbor" if args.private else PUBLIC
    files = generate(args.private)
    if not args.private:
        for name, blob in files.items():
            if name.startswith("catalog/"):
                path = DATA/Path(name).name
                if not args.check:
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(blob)
                if path.read_bytes() != blob:
                    raise ValueError(f"Catalog mismatch in {path}")
    materialize(files, dest, args.check)


if __name__ == "__main__":
    main()
