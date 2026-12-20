"""Behavioral evaluation of the deployed rack. No execution of submitted Python."""

import gzip
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

if __package__:
    from .lab import apply, validate
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from lab import apply, validate


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate program key")
    return obj


def digest(b):
    return sha256(b).hexdigest()


def playback(program, case):
    tape = np.array(case["input"], dtype=int)
    rendered = apply(program, case["route"], tape)
    rgb = ((rendered[:, :48, :].transpose(0, 2, 1) + 1) * 40).astype("uint8")
    pcm = ((rendered[:, 48:, :].transpose(0, 2, 1) - 2) * 4000).astype("<i2")
    # A second pass folds the first cue into a new input via cross-channel delay.
    state = (tape + np.roll(rendered, shift=(1, 17, 2), axis=(0, 1, 2))) % 5
    repeat = apply(program, case["return"], state)
    return {
        "pixels": digest(rgb.tobytes()),
        "pcm": digest(pcm.tobytes()),
        "feedback": digest(repeat.astype("uint8").tobytes()),
    }


def grade(source, rubric, cases):
    problem = ""
    try:
        if not source or len(source) > 2_000_000:
            raise ValueError("Missing or oversized program")
        prog = json.loads(source, object_pairs_hook=unique)
        validate(prog)
        if sorted(prog) != list(rubric["boards"]):
            raise ValueError("Wrong board count")
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        problem = type(exc).__name__
    results = []
    for case in cases:
        actual = {} if problem else playback(prog, case)
        checks = {k: actual.get(k) == case["expected"][k] for k in rubric["checks"]}
        results.append(
            dict(
                axis=case["axis"],
                checks=checks,
                passed=all(checks.values()),
                score=sum(checks.values()) / len(checks),
                error=problem or None,
            )
        )
    n = sum(sum(x["checks"].values()) for x in results)
    return dict(
        task=rubric["id"],
        source_sha256=digest(source),
        score=n / (len(results) * len(rubric["checks"])),
        resolved=all(c["passed"] for c in results),
        cases=results,
    )


if __name__ == "__main__":
    artifact = Path("/app/program.json")
    data = artifact.read_bytes() if artifact.is_file() and not artifact.is_symlink() else b""
    root = Path(__file__).resolve().parent
    report = grade(
        data,
        json.loads((root / "rubric.json").read_bytes()),
        json.loads(gzip.decompress((root / "cases.json.gz").read_bytes())),
    )
    logs = Path("/logs/verifier")
    (logs / "details.json").write_text(json.dumps(report))
    (logs / "reward.txt").write_text(str(report["score"]) + "\n")
