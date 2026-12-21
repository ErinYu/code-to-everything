"""Separate, bounded two-action replications on the existing v0.5 devices."""

import argparse
import csv
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from benchmark.v03.grade import verify
from benchmark.v03.verifier import digest

from .agent import ACTIONS, BUDGET, episode, episode_protocol
from .build import DATA, PRIVATE
from .providers import MODELS, client
from .report import FIELDS, audit, fingerprint, summarize, validate
from .sandbox import tool_image

CONDITIONS = [(m, ACTIONS) for m in MODELS]
BASE = PRIVATE / "followup"
LOCK = DATA / "followup.json"
CSV = DATA / "followup.csv"


def commitment():
    original = DATA / "holdout.json"
    old = json.loads(original.read_bytes())
    return dict(
        original_commitment_sha256=digest(original.read_bytes()),
        manifest=old["manifest"],
        counts=old["counts"],
        protocol=episode_protocol(MODELS[0], ACTIONS),
        design="Same 24 installations, new providers after the main results. Separate first episodes.",
    )


def tasks():
    original = json.loads((DATA / "holdout.json").read_bytes())
    if fingerprint() != original or json.loads((PRIVATE / "frozen.json").read_bytes()) != original:
        raise ValueError("Original v0.5 panel changed")
    return [PRIVATE / "harbor/tasks" / q["id"] for q in verify(PRIVATE / "harbor")]


def collect(model, limit, workers):
    all_tasks = tasks()
    complete = client(model, BUDGET)
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "GOOGLE_API_KEY"):
        os.environ.pop(k, None)
    image = tool_image()
    folder = BASE / model
    outstanding = [t for t in all_tasks if not (folder / t.name / "submitted.json").exists()]

    def run(t):
        episode(t, model, folder / t.name, image, True, complete=complete)

    failures = Counter()
    with ThreadPoolExecutor(workers) as pool:
        jobs = [pool.submit(run, t) for t in outstanding[:limit]]
        for job in as_completed(jobs):
            error = job.exception()
            if error is not None:
                kind = type(error).__name__
                failures[kind] += 1
                print("Episode incomplete", kind, flush=True)
    if failures:
        raise SystemExit(f"Resume from saved actions. Unfinished episodes {dict(failures)}")


def export(out):
    if json.loads(LOCK.read_bytes()) != commitment():
        raise ValueError("Follow-up commitment mismatch")
    all_tasks = tasks()
    rows = []
    for model in MODELS:
        index = Counter()
        for t in all_tasks:
            family = t.name.split("-")[1]
            index[family] += 1
            folder = BASE / model / t.name
            row = audit(t, model, folder, ACTIONS)
            rows.append(
                dict(model=model, action_limit=ACTIONS, family=family, device=index[family], **row)
            )
    validate(rows, CONDITIONS)
    with out.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path=CSV):
    if json.loads(LOCK.read_bytes()) != commitment():
        raise ValueError("Follow-up commitment mismatch")
    with path.open(newline="") as stream:
        rd = csv.DictReader(stream)
        if rd.fieldnames != FIELDS:
            raise ValueError("Unexpected columns")
        rows = [{k: v if k in ("model", "family") else int(v) for k, v in r.items()} for r in rd]
    validate(rows, CONDITIONS)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--live", action="store_true")
    group.add_argument("--export", type=Path)
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.freeze:
        tasks()
        if BASE.exists():
            parser.error("Follow-up already started")
        with LOCK.open("x") as stream:
            print(json.dumps(commitment(), indent=2), file=stream)
    elif args.live:
        if not args.model or not args.limit or args.limit < 1 or args.workers < 1:
            parser.error("Provide a model and a positive limit and worker count")
        if json.loads(LOCK.read_bytes()) != commitment():
            parser.error("Use the committed follow-up protocol")
        os.umask(0o077)
        collect(args.model, args.limit, args.workers)
    else:
        if args.export:
            export(args.export)
        print(json.dumps(summarize(read(args.export or CSV), CONDITIONS), indent=2))
