"""Validate the complete held-out grid. Keep diagnostics separate from pass@1."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

from benchmark.v04.collect import MODELS
from benchmark.v04.contracts import DOMAINS, ROLES, CHECKS
from .build import DATA, TESTS, TIERS


def read(path=DATA/"outcomes.csv"):
    with path.open(newline="") as f:
        rows=list(csv.DictReader(f))
    expected={(m,d,r,"partial" if (i+k)%3==0 else "phase")
              for m in MODELS for i,d in enumerate(DOMAINS) for k,r in enumerate(ROLES)}
    if (len(rows)!=len(expected)
            or {(r["model"],r["domain"],r["role"],r["tier"]) for r in rows}!=expected):
        raise ValueError("Unexpected or incomplete model panel")
    for row in rows:
        for key in ["output_tokens","reasoning_tokens","replay_pass","replay_timeouts"]:
            row[key]=int(row[key]) if row[key] else None
            if row[key] is not None and row[key]<0:
                raise ValueError("Invalid auxiliary count")
        for key in ["passed","failed_inputs","errors","timeouts",*TESTS]:
            row[key]=int(row[key])
            if not 0<=row[key]<=(1 if key=="passed" else 8):
                raise ValueError("Invalid check count")
        bad=row["errors"]+row["timeouts"]
        if (row["passed"]!=all(row[k]==8 for k in TESTS)
                or row["passed"]!=(row["failed_inputs"]==0)
                or bad>row["failed_inputs"]
                or any(not 8-row["failed_inputs"]<=row[k]<=8-bad for k in TESTS)
                or row["finish"] not in ("length","stop","protocol")
                or row["finish"]=="protocol" and row["passed"]):
            raise ValueError("Inconsistent primary score")
        if (row["literal"] not in ("correct","wrong","missing")
                or row["patch"]!=(8-bad if row["literal"]=="correct" else 0)):
            raise ValueError("Inconsistent source mapping")
        if row["literal"]=="wrong":
            if (row["replay_pass"] not in (0,1) or row["replay_timeouts"] is None
                    or row["replay_timeouts"]>8 or row["replay_pass"] and row["replay_timeouts"]):
                raise ValueError("Invalid counterfactual replay")
        elif row["replay_pass"] is not None or row["replay_timeouts"] is not None:
            raise ValueError("Replay without an incorrect permutation")
    return rows


def counts(rows):
    passed=sum(r["passed"] for r in rows)
    usage=[r["output_tokens"] for r in rows if r["output_tokens"] is not None]
    return dict(n=len(rows),passed=passed,rate=passed/len(rows),
                correct=sum(r["literal"]=="correct" for r in rows),
                missing=sum(r["literal"]=="missing" for r in rows),
                wrong=sum(r["literal"]=="wrong" for r in rows),
                recovered=sum(r["replay_pass"]==1 for r in rows),
                runtime_only=sum(all(r[k]==8 for k in CHECKS) and not r["passed"] for r in rows),
                timeouts=sum(r["timeouts"] for r in rows),
                replay_timeouts=sum(r["replay_timeouts"] or 0 for r in rows),
                with_errors=sum(r["errors"]>0 for r in rows),
                finish=dict(Counter(r["finish"] for r in rows)),
                median_tokens=median(usage) if len(usage)==len(rows) else None)


def summarize(rows):
    result={}
    for m in MODELS:
        group=[r for r in rows if r["model"]==m]
        result[m]=dict(total=counts(group),
                       tiers={k:counts([r for r in group if r["tier"]==k]) for k in TIERS},
                       objectives={k:counts([r for r in group if r["role"]==k]) for k in ROLES},
                       input_checks={k:sum(r[k] for r in group) for k in TESTS})
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,default=DATA/"outcomes.csv")
    args=p.parse_args()
    print(json.dumps(summarize(read(args.csv)),indent=2))
