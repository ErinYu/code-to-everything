"""Validate the paired panel and recompute pass counts from anonymous outcomes."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean, median

from .catalog import DATA
from .collect import MODELS
from .contracts import DOMAINS, ROLES, CHECKS
from .firmware import CHIPS, CHECKS as BEHAVIOR
from .channels import VIEWS

TRACKS = {"planning":(2,ROLES,CHECKS),"firmware":(1,CHIPS,BEHAVIOR),"channels":(1,VIEWS,BEHAVIOR)}
OUTCOMES = DATA/"outcomes.csv"
COUNTS = ("errors","timeouts","failed_inputs")
CHECK_COLUMNS = tuple(CHECKS+BEHAVIOR)


def read(path=OUTCOMES):
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        _,_,checks = TRACKS[row["track"]]
        for key in ("output_tokens","reasoning_tokens"):
            if row[key]!="":
                row[key]=int(row[key])
                if row[key]<0:
                    raise ValueError("Invalid token count")
        for k in (*COUNTS,"passed",*checks):
            row[k] = int(row[k])
            if not 0<=row[k]<=(1 if k=="passed" else 8):
                raise ValueError("Invalid count")
        if any(row[k]!="" for k in set(CHECK_COLUMNS)-set(checks)):
            raise ValueError("Foreign check")
        if (row["passed"]!=all(row[k]==8 for k in checks)
                or row["passed"]!=(row["failed_inputs"]==0)
                or row["errors"]+row["timeouts"]>row["failed_inputs"]
                or any(row[k]<8-row["failed_inputs"] for k in checks)
                or any(row[k]>8-row["errors"]-row["timeouts"] for k in checks)
                or (row["finish"]=="protocol" and row["passed"])
                or row["finish"] not in ("stop","length","protocol")):
            raise ValueError("Inconsistent outcome")
    return rows


def tally(rows):
    passed = sum(r["passed"] for r in rows)
    tokens = [r["output_tokens"] for r in rows if r["output_tokens"]!=""]
    return dict(passed=passed,n=len(rows),rate=passed/len(rows),
                median_output_tokens=median(tokens) if len(tokens)==len(rows) else None,
                timeouts=sum(r["timeouts"] for r in rows),
                errors=sum(r["errors"] for r in rows),
                affected=sum(r["errors"]>0 for r in rows),
                truncated=sum(r["finish"]=="length" for r in rows),
                protocol=sum(r["finish"]=="protocol" for r in rows),
                timeout_only=sum(0<r["timeouts"]==r["failed_inputs"] for r in rows))


def summarize(rows,thinking=False):
    models = MODELS[2:] if thinking else MODELS
    tracks = {"channels":TRACKS["channels"]} if thinking else TRACKS
    want = {(model,track,domain,index,role) for model in models
            for track,(n,roles,_) in tracks.items() for domain in DOMAINS
            for index in range(1,n+1) for role in roles}
    found = {(r["model"],r["track"],r["domain"],int(r["device"]),r["role"]) for r in rows}
    if found!=want or len(rows)!=len(want):
        raise ValueError("Incomplete, duplicated or mismatched model grid")
    results = {}
    for model in models:
        panel = [r for r in rows if r["model"]==model]
        result = dict(total=tally(panel),tracks={})
        for track,(_,roles,checks) in tracks.items():
            group = [r for r in panel if r["track"]==track]
            summary = tally(group)
            summary["roles"] = {k:tally([r for r in group if r["role"]==k]) for k in roles}
            summary["all_inputs"] = {k:sum(r[k]==8 for r in group) for k in checks}
            summary["leave_domain_out"] = [
                mean(r["passed"] for r in group if r["domain"]!=d) for d in DOMAINS]
            if track=="channels":
                states = Counter("".join(str(next(r["passed"] for r in group
                                                   if r["domain"]==d and r["role"]==role))
                                      for role in roles) for d in DOMAINS)
                summary["patterns_direct_integral_threshold"] = dict(states)
            result["tracks"][track] = summary
        results[model] = result
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows",type=Path,default=OUTCOMES)
    p.add_argument("--thinking",action="store_true")
    args=p.parse_args()
    path = DATA/"thinking.csv" if args.thinking and args.rows==OUTCOMES else args.rows
    print(json.dumps(summarize(read(path),args.thinking),indent=2))
