"""Recompute task-level pass rates from one complete split of frozen submissions."""
import argparse
import json
from pathlib import Path
from statistics import mean

from .contracts import CHECKS, JOBS
from .grade import verify
from .seeds import AXES, PRIVATE, digest
from .build import PUBLIC


def summarize(run, private=False, challenge=False, strategy=False):
    root = PRIVATE/"harbor" if private else PUBLIC
    axes, checks, jobs = AXES, CHECKS, JOBS
    conditions = ["bypass","dense","sparse"]
    if challenge:
        from benchmark.v031 import contracts, seeds
        root = seeds.PRIVATE/"harbor" if private else seeds.PUBLIC
        axes, checks, jobs = seeds.AXES, contracts.CHECKS, contracts.JOBS
        conditions = ["anchor","advanced"]
    if strategy:
        from benchmark.v032 import contracts, seeds
        root = seeds.PRIVATE/"harbor" if private else seeds.PUBLIC
        axes, jobs = contracts.AXES, contracts.JOBS
        checks = {role:contracts.CHECKS for role in jobs}
        conditions = ["direct", "partial", "phase"]
    manifest = digest((root/"manifest.json").read_bytes())
    tasks = verify(root)
    wanted = {q["id"] for q in tasks}
    for folder, suffix in (("scores", ".json"), ("submissions", ".py")):
        found = {f.stem for f in (run/folder).glob("*"+suffix)}
        if found != wanted:
            raise ValueError(f"{folder} mismatch: {sorted(found ^ wanted)}")
    rows = []
    for task in tasks:
        key, role = task["id"], task["role"]
        score = json.loads((run/"scores"/(key+".json")).read_text())
        submitted = digest((run/"submissions"/(key+".py")).read_bytes())
        if (score["task"] != key or score["manifest"] != manifest
                or score["source_sha256"] != submitted):
            raise ValueError(f"Stale evidence for {key}")
        cases = score["cases"]
        expected = axes + seeds.FACTORS if challenge and role!="cut" else axes
        if [c["axis"] for c in cases] != list(expected):
            raise ValueError(f"Incomplete grid for {key}")
        for c in cases:
            actual = c["checks"]
            if (set(actual) != set(checks[role]) or any(type(x) is not bool for x in actual.values())
                    or c["passed"] is not all(actual.values()) or c["score"] != mean(actual.values())
                    or (c["error"] and any(actual.values()))):
                raise ValueError(f"Inconsistent checks for {key}")
        if (score["resolved"] is not all(c["passed"] for c in cases)
                or abs(score["score"]-mean(c["score"] for c in cases)) > 1e-12):
            raise ValueError(f"Inconsistent score for {key}")
        rows.append(dict(role=role, family=task["family"], tier=task["tier"], **score))

    def aggregate(sample):
        passed = sum(row["resolved"] for row in sample)
        names = tuple(dict.fromkeys(c["axis"] for row in sample for c in row["cases"]))
        grid = {name:[c for row in sample for c in row["cases"] if c["axis"]==name] for name in names}
        detail = {}
        if strategy:
            limits = sum(any(c["error"] == "Timeout" for c in r["cases"]) for r in sample)
            detail = dict(timeout_tasks=limits, timeout_upper_bound=(passed+limits)/len(sample),
                          runtime_passed=sum(all(all(v for k,v in c["checks"].items() if k!="patch")
                                                 for c in r["cases"]) for r in sample),
                          timeouts=sum(c["error"]=="Timeout" for r in sample for c in r["cases"]),
                          checks_passed={key:sum(all(c["checks"][key] for c in r["cases"])
                                                 for r in sample) for key in contracts.CHECKS})
        return dict(passed=passed, tasks=len(sample), pass_rate=passed/len(sample), **detail,
                    mean_reward=mean(row["score"] for row in sample),
                    inputs_passed={a:sum(c["passed"] for c in group) for a,group in grid.items()},
                    **({"inputs_tested":{a:len(group) for a,group in grid.items()}} if challenge or strategy else {}))

    def group(field, keys):
        return {key:aggregate([row for row in rows if row[field]==key]) for key in keys}

    result = dict(version="0.3.2" if strategy else "0.3.1" if challenge else "0.3.0",
                  split="private_eval" if private else "development",
                  manifest=manifest, overall=aggregate(rows), roles=group("role", jobs),
                  families=group("family", sorted({row["family"] for row in rows})))
    result["tiers" if challenge or strategy else "panel_conditions"] = group("tier", conditions)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--private", action="store_true")
    version = parser.add_mutually_exclusive_group()
    version.add_argument("--challenge", action="store_true", help="Use the v0.3.1 challenge")
    version.add_argument("--strategy", action="store_true", help="Use the v0.3.2 strategy games")
    args = parser.parse_args()
    report = summarize(args.run, args.private, args.challenge, args.strategy)
    (args.run/"summary.json").write_text(json.dumps(report, indent=2)+"\n")
    for label, group in [("all", report["overall"]), *report["roles"].items()]:
        print(f"{label:10} {group['passed']}/{group['tasks']}  {group['pass_rate']:.1%}"
              f"  mean reward {group['mean_reward']:.3f}")


if __name__ == "__main__":
    main()
