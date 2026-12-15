"""Materialize a local Harbor dataset and a deterministic portable archive."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tomllib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .catalog import CATALOG, HERE, ROOT, TAXONOMY, data, queries, seeds

DEST = ROOT / "output/harbor"
ARCHIVE = DEST / "code2everything-v0.2.zip"
TEST = """#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
chmod 700 /tests /logs/verifier
exec python -IB /tests/verifier.py
"""


def settings(q, count):
    return f"""schema_version = "1.4"
artifacts = [{{ source = "/app/{q['submission']}", destination = "{q['submission']}" }}]

[task]
name = "code2everything/{q['id']}"
version = "0.2.0"

[metadata]
category = "{q['track']}"
tags = ["toe", "{q['family']}", "{q['mode']}"]
split = "public_dev"
seed_id = "{q['seed_id']}"
source_id = "{q['source_id']}"

[agent]
user = "agent"
timeout_sec = 900.0

[verifier]
user = "root"
environment_mode = "separate"
timeout_sec = {60 + 14 * count}.0

[environment]
workdir = "/app"
cpus = 1
memory_mb = 1024
storage_mb = 4096
"""


def package(q, rubric, cases, answer, seed):
    artifact = q["submission"]
    yield "instruction.md", q["instruction"]
    yield "task.toml", settings(q, len(cases))
    yield "solution/solve.sh", f"#!/bin/bash\nset -euo pipefail\ncp /solution/{artifact} /app/{artifact}\n"
    yield f"solution/{artifact}", answer
    yield "tests/test.sh", TEST
    yield "tests/verifier.py", (HERE / "verifier.py").read_bytes()
    yield "tests/case.json", data.formatted({k: v for k, v in q.items() if k != "instruction"} | {"cases": cases})
    yield "tests/rubric.json", data.formatted(rubric)
    yield "environment/docker-compose.yaml", "services:\n  main:\n    network_mode: none\n"
    base = (ROOT / "environment/Dockerfile").read_text().splitlines()[0] + "\n"
    if q["track"] == "pairs":
        yield "tests/paired.py", (HERE.parent / "pairs/paired.py").read_bytes()
    else:
        base += (
            "COPY requirements.txt /opt/requirements.txt\n"
            "RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r /opt/requirements.txt\n"
            "ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1\n"
            "COPY example.json /app/example.json\n"
        )
        yield "environment/requirements.txt", (ROOT / "environment/requirements.txt").read_bytes()
        yield "environment/example.json", json.dumps(seed["example"]) + "\n"
        for name in ("__init__", "world", "oracle", "verify"):
            yield f"tests/c2e/{name}.py", (HERE.parent / f"outputs/c2e/{name}.py").read_bytes()
    yield "environment/Dockerfile", base + (
        "WORKDIR /app\n"
        "RUN useradd --create-home --shell /bin/bash agent "
        f"&& touch {artifact} && chown -R agent:agent /app\n"
    )


def lines(rows):
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode()


def index(items):
    rows = ["# Code2Everything task index", "",
            "Author view · [Taxonomy](catalog/taxonomy.json) · [Scoring guide](README.md)", "",
            "Each row links one seed to a distinct instruction and its executable scoring contract. "
            "World numbers label the candidate rules in the order introduced in the instruction. "
            "Keep this index out of the agent workspace.", ""]
    for track, spec in TAXONOMY["tracks"].items():
        rows.extend([f"## {track.title()}", "", spec["capability"], "",
                     f"[Browse {track} seeds](catalog/seeds/{track}.jsonl)", "",
                     "| Seed | Evidence or grid | Query | Rubric |",
                     "| --- | --- | --- | --- |"])
        for q, rubric, cases, _ in items:
            if q["track"] != track:
                continue
            task = "tasks/" + q["id"]
            label = f"{len(cases)} configurations"
            if track == "pairs":
                worlds = "shared" if len(cases) == 2 else f"rule {cases[0]['rule'] + 1}"
                label = f"{q['mode']} · {worlds}"
            rows.append(f"| {q['seed_id']} | {label} | [Instruction]({task}/instruction.md) "
                        f"| [Criteria]({task}/tests/rubric.json) |")
        rows.append("")
    return "\n".join(rows).encode()


def check_coverage(records, items):
    counts = Counter(item[0]["mode"] for item in items)
    expected = dict(outputs=18, base=36, placebo=36, diagnostic=72, stated=72)
    if counts != expected or len(records) != 54 or len({r["family"] for r in records}) != 11:
        raise ValueError("Incomplete track or mechanism coverage")
    if len({q["id"] for q, *_ in items}) != 234 or len({q["instruction"] for q, *_ in items}) != 234:
        raise ValueError("Duplicate task ID or instruction")
    for track in TAXONOMY["tracks"]:
        if sum(r["track"] == track for r in records) != (36 if track == "pairs" else 3):
            raise ValueError(f"Wrong seed count for {track}")
    totals = Counter()
    for q, rubric, cases, _ in items:
        if q["track"] == "pairs":
            if len(cases) != (2 if q["mode"] in ("base", "placebo") else 1):
                raise ValueError("Incorrect evidence sharing")
            totals["members"] += len(cases)
        else:
            if any(axis["count"] == 0 for axis in rubric["axes"].values()):
                raise ValueError("Missing output axis")
            totals["configurations"] += len(cases)
    if totals != {"members": 288, "configurations": 716}:
        raise ValueError("Incomplete test coverage")
    return dict(queries=counts, seeds=len(records), tasks=len(items), **totals)


def build():
    for name, expected in data.inputs().items():
        if (data.ROOT / name).read_bytes() != expected:
            raise ValueError(f"Unverified source {name}")
    catalog = {"taxonomy.json": (CATALOG / "taxonomy.json").read_bytes()}
    records = list(seeds())
    for track in TAXONOMY["tracks"]:
        catalog[f"seeds/{track}.jsonl"] = lines(r for r in records if r["track"] == track)
    records = [json.loads(line) for name, blob in catalog.items() if name.startswith("seeds/")
               for line in blob.splitlines()]
    lookup = {r["seed_id"]: r for r in records}
    items = list(queries(records))
    summary = check_coverage(records, items)
    catalog["queries.jsonl"] = lines(q for q, *_ in items)
    catalog["rubrics.jsonl"] = lines(dict(id=q["id"], seed_id=q["seed_id"], **rubric)
                                    for q, rubric, *_ in items)
    files = {f"catalog/{name}": blob for name, blob in catalog.items()}
    for q, rubric, cases, answer in items:
        for name, blob in package(q, rubric, cases, answer, lookup[q["seed_id"]]):
            if name == "task.toml":
                tomllib.loads(blob)
            files[f"tasks/{q['id']}/{name}"] = blob.encode() if isinstance(blob, str) else blob
    files["README.md"] = (ROOT / "docs/harbor.md").read_bytes()
    files["INDEX.md"] = index(items)
    files["manifest.json"] = data.formatted(dict(
        **summary, version=TAXONOMY["version"], split=TAXONOMY["split"],
        sha256={name: sha256(blob).hexdigest() for name, blob in files.items()}))
    return files, summary


def materialize(root, files, write, extra=()):
    if root.is_symlink() or root.parent.is_symlink():
        raise ValueError(f"Unexpected symlink at {root}")
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink() or (not path.is_dir() and rel not in files and rel not in extra):
            raise ValueError(f"Unexpected path in generated dataset: {path}")
    for name, blob in files.items():
        path = root / name
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != blob:
                path.write_bytes(blob)
            if name.endswith(".sh"):
                path.chmod(0o755)
        if path.read_bytes() != blob or (name.endswith(".sh") and not path.stat().st_mode & 0o111):
            raise ValueError(f"Incorrect file contents or permissions: {name}")


def archive(files, write):
    if write:
        with ZipFile(ARCHIVE, "w") as out:
            for name, blob in sorted(files.items()):
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
                out.writestr(info, blob, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(ARCHIVE) as bundle:
        if bundle.namelist() != sorted(files) or any(bundle.read(k) != v for k, v in files.items()):
            raise ValueError("Archive differs from the dataset")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "check"))
    args = parser.parse_args()
    files, summary = build()
    write = args.action == "build"
    catalog = {name.removeprefix("catalog/"): blob for name, blob in files.items()
               if name.startswith("catalog/")}
    materialize(CATALOG, catalog, write)
    materialize(DEST, files, write, extra=(ARCHIVE.name,))
    archive(files, write)
    print(json.dumps(summary))
    print("Verified", ARCHIVE, sha256(ARCHIVE.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
