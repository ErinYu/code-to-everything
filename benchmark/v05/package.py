"""Build, freeze and reproduce the two disjoint Harbor releases."""

import argparse
import gzip
import io
import os
import secrets
from concurrent.futures import ProcessPoolExecutor

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical, digest

from .build import (
    ARCHIVE,
    DATA,
    HERE,
    PRIVATE,
    PUBLIC,
    ROOT,
    VERSION,
    identifier,
    visible,
)
from .contract import AXES, CHECKS, FAMILIES, names
from .crosstalk import CONSENSUS, MIX, SPILL
from .deploy import cases

DEV_COUNT = 4
# Fixed before the first holdout request. All configurations use all 24 racks.
PANEL = dict.fromkeys(FAMILIES, 0)
PANEL.update(
    line=1,
    vault=1,
    arena=1,
    aircheck=1,
    sync=2,
    duplex=2,
    palindrome=2,
    master=2,
    track=3,
    drift=3,
    cutback=3,
    premiere=3,
)


def pack(row):
    family, index, seed, key = row
    uid = identifier(seed, family)
    rack, text, files, attempt = visible(seed, family)
    spec = dict(
        id=uid,
        axes=AXES,
        checks=CHECKS,
        boards=names(family),
        partial="Mean of 27 behavioral checks.",
        resolved="Every check on every deployment using one frozen rack program.",
    )
    tier = FAMILIES[family][1]
    q = dict(
        id=uid,
        family=family,
        role="av-patch-synthesis",
        tier=tier,
        instruction=text,
        media={k: digest(b) for k, b in files.items()},
    )
    cfg = harbor.config(q).replace("0.3.0", VERSION).replace("main.py", "program.json")
    cfg = cfg.replace("timeout_sec = 900.0", "timeout_sec = 10800.0")
    base = (ROOT / "environment/Dockerfile").read_text().split("COPY worker.py")[0]
    docker = (
        base
        + """WORKDIR /app
COPY camera.png sound.wav lab.py labels.json mode.json /app/
RUN useradd --create-home --shell /bin/bash agent && touch program.json && chown -R agent:agent /app
"""
    )
    raw = canonical(list(cases(rack, key)))
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, compresslevel=9) as g:
        g.write(raw)
    archive = {
        "instruction.md": text.encode(),
        "task.toml": cfg.encode(),
        "environment/Dockerfile": docker.encode(),
        "environment/docker-compose.yaml": b"services:\n  main:\n    network_mode: none\n",
        "environment/requirements.txt": (ROOT / "environment/requirements.txt").read_bytes(),
        "tests/lab.py": files["lab.py"],
        "tests/verifier.py": (HERE / "judge.py").read_bytes(),
        "tests/cases.json.gz": buf.getvalue(),
        "tests/rubric.json": harbor.encode(spec),
        "tests/test.sh": harbor.TEST.encode(),
        "solution/program.json": canonical(rack),
        "solution/solve.sh": b"#!/bin/bash\nset -euo pipefail\ncp /solution/program.json /app/program.json\n",
    }
    archive.update({"environment/" + k: b for k, b in files.items()})
    seedinfo = dict(
        id=uid,
        seed=seed,
        family=family,
        index=index,
        attempt=attempt,
        source="Synthetic camera and stereo rack",
        deployment_seed=key,
    )
    return archive, seedinfo, q, spec


def rows(private):
    salt = (PRIVATE / "salt").read_text().strip() if private else "dev-c2e-v05"
    if private and (len(salt) != 64 or len(bytes.fromhex(salt)) != 32):
        raise ValueError("Invalid holdout salt")
    for f in FAMILIES:
        for i in range(PANEL[f] if private else DEV_COUNT):
            seed = digest(f"{salt}/{f}/{i}".encode())
            yield f, i, seed, digest(f"{salt}/deployment/{f}/{i}".encode())


def build(private, check, workers):
    dest = PRIVATE / "harbor" if private else PUBLIC
    root = PRIVATE / "catalog" if private else DATA
    files = {}
    seeds, queries, rubrics = [], [], []
    with ProcessPoolExecutor(workers) as pool:
        for arc, seed, q, spec in pool.map(pack, rows(private)):
            seeds.append(seed)
            queries.append(q)
            rubrics.append(spec)
            files.update({f"tasks/{q['id']}/" + k: v for k, v in arc.items()})
    assert len({q["media"]["camera.png"] for q in queries}) == len(queries)
    from .contract import LOOSE, PAIRED, POOL, REPATCH, SPLIT

    tax = dict(
        version=VERSION,
        split="holdout" if private else "development",
        axes=AXES,
        checks=CHECKS,
        unit="One frozen rack program per installation",
        families={
            k: dict(
                title=v[0],
                topology=v[1],
                max_rewrites=v[2],
                symbol_errors=v[3],
                boards=names(k),
                max_returns=MIX.get(k, 0),
                detached_media=k in SPLIT,
                indicator_faults_per_port=int(k in SPLIT),
                reference_rewrites=REPATCH.get(k, (0, 0))[0],
                lead_length=REPATCH.get(k, (0, 0))[1],
                unslated=k in LOOSE,
                shared_pool=k in POOL,
                inverse_pairs=k in PAIRED,
                observation=(
                    "unanimity" if k in CONSENSUS else "multiset" if k in MIX else "labelled"
                ),
                interference_ports=SPILL.get(k, 64 if MIX.get(k, 0) > 2 else 0),
                dropped_ports={"mesh": 6, "vault": 11}.get(k, 0),
            )
            for k, v in FAMILIES.items()
        },
    )
    catalog = {
        "taxonomy.json": harbor.encode(tax),
        "seeds.jsonl": harbor.jsonl(seeds),
        "queries.jsonl": harbor.jsonl(queries),
        "rubrics.jsonl": harbor.jsonl(rubrics),
    }
    for name, payload in catalog.items():
        if not check:
            root.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(payload)
        if (root / name).read_bytes() != payload:
            raise ValueError("Catalog drift")
        files["catalog/" + name] = payload
    lines = [
        "# Code2Everything v0.5",
        "",
        "Run `harbor run -p tasks -a oracle -n 2`.",
        "Give solvers only their own instruction and environment. The submitted file is program.json.",
        "",
    ]
    for q in queries:
        lines.append(f"- [{q['id']}](tasks/{q['id']}/instruction.md)")
    files["INDEX.md"] = ("\n".join(lines) + "\n").encode()
    files["manifest.json"] = harbor.encode(
        dict(count=len(queries), files={k: digest(b) for k, b in files.items()})
    )
    harbor.materialize(files, dest, check, ARCHIVE)
    print(len(queries), "tasks", digest(files["manifest.json"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--private", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.init and (not args.private or args.check):
        parser.error("--init needs --private and cannot be used with --check")
    if args.private:
        os.umask(0o077)
    if args.init:
        PRIVATE.mkdir(parents=True, exist_ok=False)
        (PRIVATE / "salt").write_text(secrets.token_hex(32) + "\n")
    build(args.private, args.check, args.workers)
