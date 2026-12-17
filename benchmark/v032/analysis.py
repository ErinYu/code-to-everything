"""Recompute manuscript counts from anonymized, task-level observations."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from .contracts import CHECKS, JOBS
from .seeds import ROOT

DEFAULT = ROOT/"paper/arxiv/observations.csv"


def read_rows(path):
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    keys = ("passed", "replay", "replay_runtime", "recollected", "protocol_failure",
            *CHECKS, "timeout", "other_error", "independent_failures")
    for r in rows:
        for field in keys:
            r[field] = int(r[field])
            if r[field] < 0 or r[field] > (8 if field in ("timeout", "other_error", "independent_failures") else 1):
                raise ValueError(f"Invalid {field}")
        if r["passed"] != int(all(r[k] for k in CHECKS)):
            raise ValueError("Inconsistent program score")
        if r["passed"] != int(r["timeout"]+r["independent_failures"] == 0):
            raise ValueError("Inconsistent input counts")
        if r["timeout"] + r["independent_failures"] > 8 or r["other_error"] > r["independent_failures"]:
            raise ValueError("Inconsistent execution errors")
        if r["protocol_failure"] and (r["edit"] != "ineligible" or r["replay_runtime"]
                                      or any(r[k] for k in (*CHECKS, "timeout", "other_error"))):
            raise ValueError("Rejected response cannot contribute a model result")
        r["runtime"] = int(all(r[k] for k in CHECKS if k != "patch"))
        if r["replay"] and not r["replay_runtime"]:
            raise ValueError("Inconsistent replay score")
        if r["edit"] not in ("correct", "ineligible", "replaced"):
            raise ValueError("Unknown edit status")
        if r["edit"] != "correct" and r["patch"]:
            raise ValueError("Patch disagreement")
    return rows


def aggregate(rows):
    passed = sum(r["passed"] for r in rows)
    repaired = [r for r in rows if r["edit"] == "replaced"]
    return dict(passed=passed, tasks=len(rows), rate=passed/len(rows),
                protocol_failures=sum(r["protocol_failure"] for r in rows),
                recollected=sum(r["recollected"] for r in rows),
                recollected_passed=sum(r["passed"] for r in rows if r["recollected"]),
                runtime_passed=sum(r["runtime"] for r in rows),
                mixed_runtime=sum(len({r[k] for k in CHECKS if k != "patch"}) > 1 for r in rows),
                patch_only=sum(r["runtime"] and not r["passed"] for r in rows),
                runtime_recovered=sum(not r["runtime"] and r["replay_runtime"] for r in repaired),
                runtime_regressed=sum(r["runtime"] and not r["replay_runtime"] for r in repaired),
                both_failed=sum(not r["runtime"] and r["edit"]=="replaced" for r in rows),
                timeout_only_possible=sum(r["timeout"]>0 and not r["independent_failures"] for r in rows),
                eligible=len(repaired), recovered=sum(r["replay"] for r in repaired),
                changed_controls=sum(r["replay"] != r["passed"] for r in rows if r["edit"] != "replaced"),
                fixed_passed=sum(r["replay"] for r in rows),
                ineligible=sum(r["edit"] == "ineligible" for r in rows),
                timeout_tasks=sum(r["timeout"] > 0 for r in rows),
                timeout_inputs=sum(r["timeout"] for r in rows),
                other_errors=sum(r["other_error"] for r in rows),
                checks={k:sum(r[k] for r in rows) for k in CHECKS})


def summarize(rows):
    result = {}
    for split in ("development", "private"):
        subset = [r for r in rows if r["split"] == split]
        if (len(subset) != 30 or len({r["device"] for r in subset}) != 6
                or set(r["role"] for r in subset) != set(JOBS)
                or len({(r["device"], r["role"]) for r in subset}) != 30):
            raise ValueError("Incomplete device by contract grid")
        devices = sorted({r["device"] for r in subset})
        for key in devices:
            if Counter(r["tier"] for r in subset if r["device"] == key) != dict(direct=1, partial=1, phase=3):
                raise ValueError(f"Tier mismatch on {key}")
        group = aggregate(subset)
        group["leave_one_device_out"] = [
            mean(r["passed"] for r in subset if r["device"] != key) for key in devices]
        for field in ("tier", "role"):
            group[field] = {k:aggregate([r for r in subset if r[field] == k])
                            for k in sorted({r[field] for r in subset})}
        result[split] = group
    before = {(r["device"], r["role"]):r for r in rows if r["split"] == "counts"}
    after = {(r["device"], r["role"]):r for r in rows
             if r["split"] == "development" and r["tier"] == "phase"}
    if (len(rows) != 78 or set(before) != set(after) or len(before) != 18
            or any(r["tier"] != "group" for r in before.values())):
        raise ValueError("Incomplete paired comparison")
    result["counts"] = aggregate(list(before.values()))
    result["paired"] = {str(a)+str(b):sum(before[k]["passed"] == a and after[k]["passed"] == b for k in before)
                        for a in (0, 1) for b in (0, 1)}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", type=Path, default=DEFAULT)
    print(json.dumps(summarize(read_rows(p.parse_args().rows)), indent=2))
