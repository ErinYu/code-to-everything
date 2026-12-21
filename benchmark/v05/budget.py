"""One longer final response on four shared, censored DeepSeek prompts."""

import argparse
import base64
import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmark.generate import request_completion
from benchmark.v03.grade import verify
from benchmark.v03.verifier import digest

from .agent import BUDGET, MODELS, action, message, write
from .build import DATA, PRIVATE
from .check import evidence
from .judge import grade
from .sandbox import OUTPUT, execute, tool_image

FAMILIES = ("vault", "duplex", "master", "track")
MODELS_DS = MODELS[2:]
LIMIT = 2 * BUDGET
FIELDS = (
    "model",
    "family",
    "device",
    "max_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "capped",
    "empty_response",
    "python_error",
    "submitted",
    "passed",
)


def probe(job, image, live):
    model, task, family = job
    original = PRIVATE / "models" / model / task.name
    first = json.loads((original / "response-1.json").read_bytes())["response"]
    prior = json.loads((original / "response-2.json").read_bytes())
    trace = json.loads((original / "tool-1.json").read_bytes())
    code = action(first["content"])
    prompt = message(task, [(code, trace["feedback"])])
    if (
        prior["prompt"] != digest(prompt.encode())
        or trace["code"] != digest(code.encode())
        or prior["response"]["finish_reason"] != "length"
        or prior["response"]["content"].strip()
    ):
        raise ValueError("Expected an identical, previously truncated final prompt")
    folder = PRIVATE / "budget" / model / task.name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "reply.json"
    if not path.exists():
        if not live:
            raise RuntimeError("Missing budget probe. Live collection requires --live")
        response = request_completion(model, prompt, LIMIT, thinking=True)
        write(path, dict(prompt=prior["prompt"], response=response, limit=LIMIT))
    saved = json.loads(path.read_bytes())
    res = saved["response"]
    if (
        saved["prompt"] != prior["prompt"]
        or saved["limit"] != LIMIT
        or res["model_returned"] != model
    ):
        raise ValueError("Probe protocol drift")
    script = action(res["content"])
    record = folder / "replay.json"
    if not record.exists():
        if not live:
            raise RuntimeError("Missing replay")
        files = {k: base64.b64decode(b) for k, b in trace["files"].items()}
        files, fb = execute(image, task / "environment", files, script, 2)
        write(
            record,
            dict(
                exit=fb["exit"],
                script=digest(script.encode()),
                artifact=base64.b64encode(files.get(OUTPUT, b"")).decode(),
            ),
        )
    run = json.loads(record.read_bytes())
    if run["script"] != digest(script.encode()):
        raise ValueError("Probe execution drift")
    submitted = base64.b64decode(run["artifact"])
    result = grade(submitted, *evidence(task))
    usage = res["usage"]
    row = dict(
        model=model,
        family=family,
        device=1,
        max_tokens=LIMIT,
        completion_tokens=usage["completion_tokens"],
        reasoning_tokens=usage["completion_tokens_details"]["reasoning_tokens"],
        capped=int(res["finish_reason"] == "length"),
        empty_response=int(not script.strip()),
        python_error=int(run["exit"] != 0),
        submitted=int(bool(submitted)),
        passed=int(result["resolved"]),
    )
    print(model, family, "capped", row["capped"], "passed", row["passed"], flush=True)
    return row


def export(out, live):
    root = PRIVATE / "harbor"
    tasks = verify(root)
    jobs = [
        (m, root / "tasks" / next(q["id"] for q in tasks if q["family"] == f), f)
        for m in MODELS_DS
        for f in FAMILIES
    ]
    image = tool_image() if live else None
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(lambda job: probe(job, image, live), jobs))
    with out.open("x", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_probes(path):
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames) != FIELDS:
            raise ValueError("Budget columns changed")
        rows = list(reader)
    if [(r["model"], r["family"]) for r in rows] != [(m, f) for m in MODELS_DS for f in FAMILIES]:
        raise ValueError("Missing or duplicated probes")
    for row in rows:
        if (
            int(row["max_tokens"]) != LIMIT
            or int(row["device"]) != 1
            or not 0 <= int(row["reasoning_tokens"]) <= int(row["completion_tokens"]) <= LIMIT
            or not 0 <= int(row["passed"]) <= int(row["submitted"]) <= 1
            or any(row[k] not in ("0", "1") for k in FIELDS[-5:])
        ):
            raise ValueError("Invalid response diagnostics")
    return rows


def analyze(path):
    rows = read_probes(path)
    for m in MODELS_DS:
        print(m, {k: sum(int(r[k]) for r in rows if r["model"] == m) for k in FIELDS[-5:]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.live and not args.export:
        parser.error("Set --export for a separate diagnostic")
    if args.export:
        export(args.export, args.live)
    analyze(args.export or DATA / "budget.csv")
