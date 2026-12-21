"""Offline attribution of failed Python actions. No model calls or score changes."""

import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmark.v03.grade import verify

from .agent import ACTIONS, action
from .build import DATA, PRIVATE
from .check import evidence
from .judge import grade
from .report import CONDITIONS, read
from .sandbox import OUTPUT, execute, tool_image

# Only complete, literal, trailing markup on separate lines may be removed.
TRAILER = "\n</｜｜DSML｜｜ parameter>\n</｜｜DSML｜｜ invoke>\n</｜｜DSML｜｜ calls>"
COLUMNS = [
    "model",
    "action_limit",
    "family",
    "device",
    "turn",
    "capped",
    "empty_response",
    "reasoning_tokens",
    "python_error",
    "timed_out",
    "trailer",
    "replay_error",
    "replay_pass",
]


def trim(code):
    return code.rstrip().removesuffix(TRAILER).rstrip() + "\n"


def replay(item, image):
    """Replay saved scripts in order. A changed first action gets no new model response."""
    task, folder, row = item
    scripts = []
    rows = []
    for turn in range(1, row["actions"] + 1):
        reply = json.loads((folder / f"response-{turn}.json").read_bytes())["response"]
        tool = json.loads((folder / f"tool-{turn}.json").read_bytes())["feedback"]
        original = action(reply["content"])
        cleaned = trim(original)
        usage = reply.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        scripts.append(cleaned)
        rows.append(
            dict(
                model=row["model"],
                action_limit=row["action_limit"],
                family=row["family"],
                device=row["device"],
                turn=turn,
                capped=int(reply["finish_reason"] == "length"),
                empty_response=int(not original.strip()),
                reasoning_tokens=details.get("reasoning_tokens", ""),
                python_error=int(tool["exit"] != 0 and not tool.get("timed_out")),
                timed_out=int(bool(tool.get("timed_out"))),
                trailer=int(cleaned != original),
                replay_error="",
                replay_pass="",
            )
        )
    if any(r["trailer"] for r in rows):
        work = {}
        for r, script in zip(rows, scripts):
            work, feedback = execute(image, task / "environment", work, script, r["turn"])
            r["replay_error"] = int(feedback["exit"] != 0)
            if feedback["fit"]:
                break
        rows[-1]["replay_pass"] = int(grade(work.get(OUTPUT, b""), *evidence(task))["resolved"])
    return rows


def export(out, workers):
    root = PRIVATE / "harbor"
    tasks = {}
    counts = Counter()
    for q in verify(root):
        f = q["family"]
        counts[f] += 1
        tasks[f, counts[f]] = root / "tasks" / q["id"]
    jobs = []
    for r in read():
        task = tasks[r["family"], r["device"]]
        folder = (
            PRIVATE
            / ("models" if r["action_limit"] == ACTIONS else "extended")
            / r["model"]
            / task.name
        )
        jobs.append((task, folder, r))
    image = tool_image()
    with ThreadPoolExecutor(workers) as pool:
        rows = [r for block in pool.map(lambda job: replay(job, image), jobs) for r in block]
    with out.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_actions(path):
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError("Diagnostic columns changed")
        rows = list(reader)
    episodes = read()

    def key(r):
        return (r["model"], int(r["action_limit"]), r["family"], int(r["device"]))

    expected = {(key(r), i + 1) for r in episodes for i in range(r["actions"])}
    if len(rows) != len(expected) or {(key(r), int(r["turn"])) for r in rows} != expected:
        raise ValueError("Missing or duplicated action")
    for row in episodes:
        group = [r for r in rows if key(r) == key(row)]
        if sum(int(r["python_error"]) for r in group) != row["python_errors"]:
            raise ValueError("Action count mismatch")
        if sum(int(r["capped"]) for r in group) != row["capped"]:
            raise ValueError("Capped action count mismatch")
        if sum(int(r["timed_out"]) for r in group) != row["timed_out"]:
            raise ValueError("Timed-out action count mismatch")
        for r in group:
            if any(
                r[name] not in {"0", "1"}
                for name in ("capped", "empty_response", "python_error", "timed_out", "trailer")
            ):
                raise ValueError("Expected binary action flags")
            if r["reasoning_tokens"] and int(r["reasoning_tokens"]) < 0:
                raise ValueError("Invalid provider token report")
        replayed = any(int(r["trailer"]) for r in group)
        if sum(r["replay_pass"] != "" for r in group) != int(replayed):
            raise ValueError("Missing replay or unexpected diagnostic")
    return rows


def analyze(path):
    rows = read_actions(path)
    for m, n in CONDITIONS:
        group = [r for r in rows if (r["model"], int(r["action_limit"])) == (m, n)]
        affected = [r for r in group if r["trailer"] == "1"]
        print(
            m,
            n,
            len(group),
            "actions",
            sum(int(r["python_error"]) for r in group),
            "errors",
            len(affected),
            "trailers",
            sum(r["replay_error"] == "0" and r["python_error"] == "1" for r in affected),
            "actions recovered",
            sum(r["replay_pass"] == "1" for r in group),
            "/",
            sum(r["replay_pass"] != "" for r in group),
            "replays passed",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.export:
        export(args.export, args.workers)
    analyze(args.export or DATA / "actions.csv")
