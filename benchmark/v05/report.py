"""Recompute all first-episode outcomes and release only anonymous counts."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

from benchmark.v03.grade import verify
from benchmark.v03.verifier import canonical, digest

from . import lab
from .agent import ACTIONS, EXTENDED, MODELS, episode, protocol
from .build import DATA, PRIVATE, PUBLIC, trial
from .check import evidence
from .contract import AXES, CHECKS, PAIRED, SPLIT
from .judge import grade
from .package import PANEL

FIELDS = [
    "model",
    "action_limit",
    "family",
    "device",
    "actions",
    "python_errors",
    "protocol_events",
    "capped",
    "timed_out",
    "output_tokens",
    "submitted",
    "valid",
    "calibrated",
    "pixels",
    "pcm",
    "feedback",
    "passed",
]


CONDITIONS = [(m, ACTIONS) for m in MODELS] + [(MODELS[0], EXTENDED)]


def control():
    return dict(protocol(EXTENDED), models=[MODELS[0]])


def fingerprint():
    root = PRIVATE / "harbor"
    return dict(
        protocol=protocol(),
        extended_control=control(),
        counts=PANEL,
        goal=[0.3, 0.5],
        manifest=digest((root / "manifest.json").read_bytes()),
        catalog=digest((root / "catalog/queries.jsonl").read_bytes()),
        public_manifest=digest((PUBLIC / "manifest.json").read_bytes()),
        primary="All nine deployments, all three checks, first episode",
        unit="One newly generated rack. No failed tasks excluded.",
    )


def audit(task, model, folder, limit):
    # A score never causes a model call. Reject missing tools and stale files.
    if not (folder / "submitted.json").is_file():
        raise ValueError("Incomplete episode")
    n = len(list(folder.glob("response-*.json")))
    if {p.stem for p in folder.glob("tool-*.json")} != {f"tool-{i}" for i in range(1, n + 1)}:
        raise ValueError("Incomplete tool evidence")
    summary = episode(task, model, folder, None, False, limit=limit)
    if n != summary["actions"] or not 1 <= n <= limit:
        raise ValueError("Extra responses")
    errors = protocols = capped = timed_out = 0
    for turn in range(1, n + 1):
        reply = json.loads((folder / f"response-{turn}.json").read_bytes())["response"]
        trace = json.loads((folder / f"tool-{turn}.json").read_bytes())
        if reply["finish_reason"] not in ("protocol", "length", "stop"):
            raise ValueError("No completed model turn")
        if model.startswith("gpt-") and reply["effort"] != "medium":
            raise ValueError("GPT effort drift")
        is_timeout = bool(trace["feedback"].get("timed_out"))
        errors += int(trace["feedback"]["exit"] != 0 and not is_timeout)
        protocols += int(bool(reply.get("native_events")))
        capped += int(reply["finish_reason"] == "length")
        timed_out += int(is_timeout)
    source = (folder / "submitted.json").read_bytes()
    spec, cases = evidence(task)
    details = grade(source, spec, cases)
    valid = not any(c["error"] for c in details["cases"])
    fits = valid and not any(lab.check(json.loads(source), task / "environment").values())
    if fits != summary["calibration"] or (not fits and n < limit):
        raise ValueError("Public feedback mismatch")
    if details["source_sha256"] != summary["source_sha256"]:
        raise ValueError("Artifact modified")
    saved = folder / "score.json"
    if not saved.exists():
        with saved.open("xb") as f:
            f.write(canonical(details))
    if saved.read_bytes() != canonical(details):
        raise ValueError("Score drift")
    return dict(
        actions=n,
        python_errors=errors,
        protocol_events=protocols,
        capped=capped,
        timed_out=timed_out,
        submitted=int(bool(source)),
        valid=int(valid),
        calibrated=int(fits),
        output_tokens=summary["output_tokens"],
        passed=int(details["resolved"]),
        **{k: sum(c["checks"][k] for c in details["cases"]) for k in CHECKS},
    )


def export(out):
    rows = []
    root = PRIVATE / "harbor"
    if fingerprint() != json.loads((PRIVATE / "frozen.json").read_bytes()):
        raise ValueError("Split or collection changed after freeze")
    tasks = verify(root)
    for model, limit in CONDITIONS:
        counts = Counter()
        for q in tasks:
            family = q["family"]
            counts[family] += 1
            folder = PRIVATE / ("models" if limit == ACTIONS else "extended") / model / q["id"]
            rows.append(
                dict(
                    model=model,
                    action_limit=limit,
                    family=family,
                    device=counts[family],
                    **audit(root / "tasks" / q["id"], model, folder, limit),
                )
            )
    validate(rows)
    with out.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def validate(rows, conditions=CONDITIONS):
    want = {(m, lmt, k, i + 1) for m, lmt in conditions for k, n in PANEL.items() for i in range(n)}
    got = {(r["model"], r["action_limit"], r["family"], r["device"]) for r in rows}
    if got != want or len(rows) != len(want):
        raise ValueError("Missing, duplicated or extra results")
    for r in rows:
        n = r["actions"]
        if (
            not 1 <= n <= r["action_limit"]
            or not 0 <= r["passed"] <= r["valid"] <= r["submitted"] <= 1
            or not 0 <= r["calibrated"] <= r["valid"]
            or r["output_tokens"] < 0
            or (n < r["action_limit"] and not r["calibrated"])
            or any(
                not 0 <= r[k] <= n
                for k in ("python_errors", "protocol_events", "capped", "timed_out")
            )
            or any(not 0 <= r[k] <= len(AXES) * r["valid"] for k in CHECKS)
            or r["passed"] != all(r[k] == len(AXES) for k in CHECKS)
        ):
            raise ValueError("Inconsistent deployment scores")


def read(path=DATA / "outcomes.csv"):
    commitment = json.loads((DATA / "holdout.json").read_bytes())
    if (
        commitment["counts"] != PANEL
        or commitment["protocol"] != protocol()
        or commitment["extended_control"] != control()
    ):
        raise ValueError("Experiment differs from published panel")
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError("Invalid columns")
        rows = [
            {k: v if k in ("model", "family") else int(v) for k, v in row.items()} for row in reader
        ]
    validate(rows)
    return rows


def counts(rows):
    result = {k: sum(r[k] for r in rows) for k in FIELDS[4:]}
    return dict(
        n=len(rows),
        rate=result["passed"] / len(rows),
        median_actions=median(r["actions"] for r in rows),
        median_output=median(r["output_tokens"] for r in rows),
        **result,
    )


def pilots(path=DATA / "pilots.csv"):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    expected = {
        (limit, f, trial(f, (6 - limit) % 4)[1]) for limit in (2, 3, 4, 5, 6) for f in PAIRED
    }
    if len(rows) != len(expected):
        raise ValueError("Incorrect pilot count")
    out = {}
    for row in rows:
        limit = int(row["actions_allowed"])
        expected.remove((limit, row["family"], row["task"]))
        actions, errors, submission, passed = [
            int(row[k]) for k in ("actions_taken", "python_errors", "submitted", "passed")
        ]
        if not (0 <= errors <= actions <= limit and actions and 0 <= passed <= submission <= 1):
            raise ValueError("Invalid pilot result")
        if not passed and actions < limit:
            raise ValueError("Unexpected early exit")
        entry = out.setdefault(limit, dict(tasks=0, passed=0, detached_passed=0))
        entry["tasks"] += 1
        entry["passed"] += passed
        entry["detached_passed"] += passed * int(row["family"] in SPLIT)
    return out


def summarize(rows, conditions=CONDITIONS):
    validate(rows, conditions)
    out = {}
    for m, limit in conditions:
        group = [r for r in rows if r["model"] == m and r["action_limit"] == limit]
        out[f"{m}/{limit}"] = dict(
            total=counts(group),
            strata={
                name: counts([r for r in group if r["family"] in keys])
                for name, keys in [
                    ("other", PANEL.keys() - PAIRED.keys()),
                    ("paired", PAIRED.keys() - SPLIT.keys()),
                    ("detached", SPLIT.keys()),
                ]
            },
            families={
                f: counts([r for r in group if r["family"] == f]) for f, n in PANEL.items() if n
            },
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--pilots", action="store_true")
    group.add_argument("--export", type=Path)
    group.add_argument("--csv", type=Path, default=DATA / "outcomes.csv")
    args = p.parse_args()
    if args.pilots:
        print(json.dumps(pilots(), indent=2))
    elif args.freeze:
        doc = fingerprint()
        with (PRIVATE / "frozen.json").open("xb") as f:
            f.write(canonical(doc))
        print(json.dumps(doc, indent=2))
    else:
        print(
            json.dumps(summarize(export(args.export) if args.export else read(args.csv)), indent=2)
        )
