"""Reproduce all tables from public v0.5 records. No endpoint or private task access."""

import json
from collections import Counter
from statistics import median

from benchmark.v05 import budget, diagnose, followup, followup_actions, report
from benchmark.v05.build import DATA

TARGET = report.MODELS[0]
NAMES = {
    TARGET: "GPT-6.3 Astra",
    report.MODELS[1]: "GPT-6.2 Astra",
    report.MODELS[2]: "DeepSeek V4 Pro",
    report.MODELS[3]: "DeepSeek Flash",
    followup.MODELS[0]: "Claude Haiku 4.5",
    followup.MODELS[1]: "Gemini 3.8 Flash",
}


def key(row):
    return row["family"], int(row["device"])


def paired(rows):
    indexed = {
        n: {key(r): r for r in rows if r["model"] == TARGET and r["action_limit"] == n}
        for n in (2, 6)
    }
    a, b = indexed[2], indexed[6]
    order = [(f, i + 1) for f, n in report.PANEL.items() for i in range(n)]
    if a.keys() != b.keys() or a.keys() != set(order):
        raise ValueError("Unmatched installations")
    pairs = []
    for k in order:
        x, y = a[k], b[k]
        pairs.append(
            dict(
                family=k[0],
                device=k[1],
                short=x["passed"],
                long=y["passed"],
                short_valid=x["valid"],
                short_submitted=x["submitted"],
                timed_out=x["timed_out"],
                actions=y["actions"],
                token_change=y["output_tokens"] - x["output_tokens"],
            )
        )
    changes = [r for r in pairs if r["long"] and not r["short"]]
    sensitivity = {}
    for family in dict.fromkeys(r["family"] for r in pairs):
        remaining = [r for r in pairs if r["family"] != family]
        sensitivity[family] = sum(r["long"] - r["short"] for r in remaining) / len(remaining)
    return dict(
        pairs=pairs,
        both=sum(r["short"] and r["long"] for r in pairs),
        neither=sum(not (r["short"] or r["long"]) for r in pairs),
        gains=len(changes),
        losses=sum(r["short"] and not r["long"] for r in pairs),
        no_file_before_gain=sum(not r["short_submitted"] for r in changes),
        valid_before_gain=sum(r["short_valid"] for r in changes),
        gain_actions=dict(sorted(Counter(r["actions"] for r in changes).items())),
        fewer_tokens=sum(r["token_change"] < 0 for r in pairs),
        fewer_tokens_on_gains=sum(r["token_change"] < 0 for r in changes),
        paired_median_change=median(r["token_change"] for r in pairs),
        leave_one_family_out=sensitivity,
    )


def diagnostics(rows):
    actions = diagnose.read_actions(DATA / "actions.csv")
    probe = budget.read_probes(DATA / "budget.csv")
    results = {}
    for model in report.MODELS[2:]:
        records = {key(r): r for r in rows if r["model"] == model}
        group = [x for x in actions if x["model"] == model]
        cuts = [x for x in group if int(x["capped"])]
        by_device = Counter(key(x) for x in cuts)
        if any(x["empty_response"] != "1" or x["reasoning_tokens"] != "32768" for x in cuts):
            raise ValueError("Unexpected truncated action")
        trailers = [r for r in group if int(r["trailer"])]
        replays = [r for r in group if r["replay_pass"] != ""]
        probes = [x for x in probe if x["model"] == model]
        results[model] = dict(
            actions=len(group),
            capped_actions=len(cuts),
            affected_episodes=len(by_device),
            capped_twice=sum(n == 2 for n in by_device.values()),
            markup=len(trailers),
            recovered=sum(r["python_error"] == "1" and r["replay_error"] == "0" for r in trailers),
            net_replay=sum(int(r["replay_pass"]) - records[key(r)]["passed"] for r in replays),
            probes=len(probes),
            probe_capped=sum(int(x["capped"]) for x in probes),
            probe_passed=sum(int(x["passed"]) for x in probes),
        )
    return results


def calibration(rows):
    valid = [r for r in rows if r["valid"]]
    return dict(
        episodes=len(rows),
        submitted=sum(r["submitted"] for r in rows),
        valid=len(valid),
        calibrated=sum(r["calibrated"] for r in valid),
        calibrated_pass=sum(r["calibrated"] and r["passed"] for r in valid),
        missed=sum(not r["calibrated"] for r in valid),
        missed_pass=sum(not r["calibrated"] and r["passed"] for r in valid),
    )


def analyze():
    original = report.read()
    extra = followup.read()
    conditions = report.CONDITIONS + followup.CONDITIONS
    groups = report.summarize(original + extra, conditions)
    panel = []
    for m, n in conditions:
        data = groups[f"{m}/{n}"]
        group = [r for r in original + extra if r["model"] == m and r["action_limit"] == n]
        scored = [r for r in group if not r["timed_out"]]
        panel.append(
            dict(
                model=m,
                name=NAMES[m],
                limit=n,
                passes_by_stratum=[
                    data["strata"][k]["passed"] for k in ("other", "paired", "detached")
                ],
                affected=sum(r["capped"] > 0 for r in group),
                excluding_interruptions=report.counts(scored),
                upper_bound=(sum(r["passed"] for r in scored) + len(group) - len(scored))
                / len(group),
                **data["total"],
            )
        )
    return dict(
        conditions=panel,
        paired=paired(original),
        calibration={"original": calibration(original), "followup": calibration(extra)},
        deepseek=diagnostics(original),
        later_actions=followup_actions.analyze(extra),
        pilots=report.pilots(),
    )


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
