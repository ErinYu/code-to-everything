"""Post-collection diagnostics. Preserve the first response and score of every action."""

import argparse
import csv
import json
from pathlib import Path

from .agent import BUDGET
from .build import DATA
from .followup import BASE, MODELS, read, tasks

CSV = DATA / "followup-actions.csv"
FIELDS = [
    "model",
    "family",
    "device",
    "turn",
    "output_tokens",
    "capped",
    "empty_dict",
    "python_error",
    "timed_out",
]


def export(path, episodes):
    # Use the same within-family numbering as the score file. Release no code or IDs.
    index = {}
    counts = {}
    for task in tasks():
        family = task.name.split("-")[1]
        counts[family] = counts.get(family, 0) + 1
        index[family, counts[family]] = task.name
    rows = []
    for e in episodes:
        model, family, device = e["model"], e["family"], e["device"]
        folder = BASE / model / index[family, device]
        for i in range(1, e["actions"] + 1):
            reply = json.loads((folder / f"response-{i}.json").read_bytes())["response"]
            feedback = json.loads((folder / f"tool-{i}.json").read_bytes())["feedback"]
            if reply["model_returned"] != model:
                raise ValueError("Check the returned model version before release")
            timed_out = bool(feedback.get("timed_out"))
            rows.append(
                dict(
                    model=model,
                    family=family,
                    device=device,
                    turn=i,
                    output_tokens=reply["usage"]["output_tokens"],
                    capped=int(reply["finish_reason"] == "length"),
                    empty_dict=int(reply["content"].strip() == "{}"),
                    python_error=int(feedback["exit"] != 0 and not timed_out),
                    timed_out=int(timed_out),
                )
            )
    validate(rows, episodes)
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def key(r):
    return r["model"], r["family"], r["device"]


def validate(rows, episodes):
    expected = {(key(e), i + 1) for e in episodes for i in range(e["actions"])}
    if len(rows) != len(expected) or {(key(r), r["turn"]) for r in rows} != expected:
        raise ValueError("Missing, duplicate or unexpected action")
    for r in rows:
        if r["output_tokens"] < 0 or any(r[k] not in (0, 1) for k in FIELDS[5:]):
            raise ValueError("Invalid token count or action flag")
        if r["python_error"] and r["timed_out"]:
            raise ValueError("A watchdog interruption cannot count as a Python error")
    for e in episodes:
        group = [r for r in rows if key(r) == key(e)]
        for k in ("output_tokens", "capped", "timed_out", "python_error"):
            if sum(r[k] for r in group) != e["python_errors" if k == "python_error" else k]:
                raise ValueError("Action totals disagree with the episode")


def analyze(episodes, path=CSV):
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected action columns")
        rows = [{k: v if k in FIELDS[:2] else int(v) for k, v in r.items()} for r in reader]
    validate(rows, episodes)
    results = {}
    for model in MODELS:
        group = [r for r in rows if r["model"] == model]
        final = [r for r in group if r["turn"] == 2]
        no_file = {key(e) for e in episodes if e["model"] == model and not e["submitted"]}
        results[model] = dict(
            actions=len(group),
            second_actions=len(final),
            empty_dict=sum(r["empty_dict"] for r in group),
            second_empty_dict=sum(r["empty_dict"] for r in final),
            second_empty_dict_no_file=sum(r["empty_dict"] and key(r) in no_file for r in final),
            second_capped=sum(r["capped"] for r in final),
            above_requested_budget=sum(r["output_tokens"] > BUDGET for r in group),
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    records = read()
    if args.export:
        export(args.export, records)
    print(json.dumps(analyze(records, args.export or CSV), indent=2))
