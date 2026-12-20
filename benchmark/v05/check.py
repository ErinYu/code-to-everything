"""Package audits, media round trips and positive and negative controls."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from benchmark.v03.grade import verify
from benchmark.v03.verifier import canonical, digest

from . import lab
from .build import ARCHIVE, PRIVATE, PUBLIC
from .contract import AXES, CHECKS
from .evidence import routes
from .identify import recover
from .judge import grade
from .sandbox import PUBLIC as FILES


def evidence(task):
    tests = task / "tests"
    return (
        json.loads((tests / "rubric.json").read_bytes()),
        json.loads(gzip.decompress((tests / "cases.json.gz").read_bytes())),
    )


def archive(root):
    with ZipFile(root / ARCHIVE) as z:
        manifest = json.loads(z.read("manifest.json"))
        assert z.testzip() is None
        assert sorted(z.namelist()) == sorted([*manifest["files"], "manifest.json"])
        for path, h in manifest["files"].items():
            assert not Path(path).is_absolute() and ".." not in Path(path).parts
            if path.endswith(".sh"):
                assert z.getinfo(path).external_attr >> 16 & 0o111
            assert digest(z.read(path)) == h
        assert (root / "manifest.json").read_bytes() == z.read("manifest.json")


def check(root):
    archive(root)
    qs = verify(root)
    seeds = [json.loads(x) for x in (root / "catalog/seeds.jsonl").read_bytes().splitlines()]
    seen = set()
    for row, q in zip(seeds, qs, strict=True):
        task = root / "tasks" / q["id"]
        env = task / "environment"
        assert q["id"] == row["id"]
        assert (task / "instruction.md").read_text() == q["instruction"]
        assert set(q["media"]) == set(FILES)
        assert set(p.name for p in env.iterdir()) == set(FILES) | {
            "Dockerfile",
            "requirements.txt",
            "docker-compose.yaml",
        }
        for file in FILES:
            assert digest((env / file).read_bytes()) == q["media"][file]
        ref = (task / "solution/program.json").read_bytes()
        program = json.loads(ref)
        lab.validate(program)
        data = lab.load(env)
        assert data["input"].min() == 0 and data["input"].max() == 4
        mode = json.loads((env / "mode.json").read_bytes())
        assert not any(lab.calibrate(program, data, mode).values())
        assert recover(data, row["seed"], q["family"], mode["errors"]) == program
        labels = routes(row["seed"], q["family"])[0]
        assert len(set(labels)) == len(labels)
        assert all(e in q["instruction"] for e in labels)
        for h in (
            digest(ref),
            q["media"]["camera.png"],
            q["media"]["sound.wav"],
            *[digest(canonical(b)) for b in program.values()],
        ):
            if h in seen:
                raise ValueError("Repeated calibration or board")
            seen.add(h)
        spec, cases = evidence(task)
        assert spec["axes"] == [c["axis"] for c in cases] == AXES and spec["checks"] == CHECKS
        assert grade(ref, spec, cases)["resolved"]
        assert grade(b"", spec, cases)["score"] == 0
        identity = [[i, 1, 0, *range(5)] for i in range(64)]
        plain = canonical(dict.fromkeys(program, identity))
        assert not grade(plain, spec, cases)["resolved"]
        for k, board in enumerate("ABC"):
            # Break exactly one clock on one board. Solo deployments of the other
            # boards still get their audio and image outputs right.
            mod = json.loads(ref)
            mod[board][0][2] = (mod[board][0][2] + 1) % 11
            r = grade(canonical(mod), spec, cases)
            assert not r["resolved"] and 0 < r["score"] < 1
            assert not r["cases"][k]["checks"]["pixels"]
            assert r["cases"][(k + 1) % 3]["checks"]["pixels"]
            assert r["cases"][(k + 1) % 3]["checks"]["pcm"]
        # An audio-only clock mutation must be visible in PCM, independently.
        mod = json.loads(ref)
        mod["B"][63][2] = (mod["B"][63][2] + 1) % 11
        r = grade(canonical(mod), spec, cases)
        assert r["cases"][1]["checks"]["pixels"] and not r["cases"][1]["checks"]["pcm"]
        if "D" in program:
            mod = json.loads(ref)
            mod["D"][48][2] = (mod["D"][48][2] + 1) % 11
            assert not grade(canonical(mod), spec, cases)["cases"][-1]["checks"]["pcm"]
    extra = sum(q["tier"] == "recorder" for q in qs)
    print(
        len(qs), "unique tasks,", 7 * len(qs) + extra, "controls", Counter(q["family"] for q in qs)
    )
    return seen


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", action="store_true")
    args = p.parse_args()
    visible = check(PUBLIC)
    if args.private:
        held = check(PRIVATE / "harbor")
        if visible & held:
            raise RuntimeError("Public and held-out boards overlap")
