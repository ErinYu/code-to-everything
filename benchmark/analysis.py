"""Descriptive TOE statistics. Inputs are validated, complete, matched units."""

from collections import defaultdict
from itertools import combinations, groupby
from math import comb
from statistics import correlation, fmean

from .outputs.c2e.tasks import TRACKS, VARIANTS
from .pairs.paired import MODES, NAMES


def average(rows):
    """Equal weight for each unit. Never replace an undefined rate with zero."""
    rows = list(rows)
    if not rows:
        return None
    return {metric: fmean(row[metric] for row in rows) for metric in rows[0]}


def difference(after, before):
    return {metric: after[metric] - before[metric] for metric in before}


def quartet_metrics(rows):
    metrics = {}
    for field in ("passed", "score"):
        values = {variant: rows[variant][field] for variant in VARIANTS}
        values["edited"] = fmean(values[variant] for variant in ("A", "B", "AB"))
        values["change"] = values["edited"] - values["base"]
        metrics.update({f"{variant}_{field}": value for variant, value in values.items()})
    base = rows["base"]["passed"]
    edits = all(rows[variant]["passed"] for variant in ("A", "B", "AB"))
    metrics.update(all_edits=edits, all_four=base and edits,
                   lost=base and not edits, gained=edits and not base)
    return metrics


def summarize(cells):
    """Weight tasks equally within tracks and condition on base success after aggregation."""
    tasks = defaultdict(list)
    for (task, seed), metrics in sorted(cells.items()):
        tasks[task].append(metrics)
    by_task = {task: average(rows) for task, rows in tasks.items()}
    tracks = defaultdict(list)
    for task, metrics in by_task.items():
        tracks[task.split(".")[0]].append(metrics)
    by_track = {track: average(rows) for track, rows in tracks.items()}
    macro = average(by_track.values())
    for metrics in [*by_task.values(), *by_track.values(), macro]:
        if metrics:
            base = metrics["base_passed"]
            metrics["retained_given_base"] = metrics["all_four"] / base if base else None
    return {
        "quartets": len(cells),
        "seeds_per_task": {task: len(rows) for task, rows in tasks.items()},
        "by_task": by_task,
        "by_track": by_track,
        "macro": macro,
    }


def ranks(values):
    """One-based midranks, including ties."""
    result = [None] * len(values)
    start = 1
    ordered = sorted(range(len(values)), key=values.__getitem__)
    for _value, indices in groupby(ordered, key=values.__getitem__):
        group = list(indices)
        for index in group:
            result[index] = start + (len(group) - 1) / 2
        start += len(group)
    return result


def spearman(coding_scores, performance):
    """Round TOE means before ranking to preserve ties across floating-point sums."""
    performance = [round(value, 12) for value in performance]
    if len(coding_scores) < 3 or len(set(coding_scores)) == 1 or len(set(performance)) == 1:
        return None
    return correlation(ranks(coding_scores), ranks(performance))


def panel(models):
    """Intersect whole (task, seed) cells, never separately by condition."""
    common = set.intersection(*(set(cells) for cells in models.values())) if models else set()
    seeds_by_task = defaultdict(list)
    for task, seed in sorted(common):
        seeds_by_task[task].append(seed)
    coverage = {
        "models": sorted(models),
        "n_models": len(models),
        "common_quartets_per_model": len(common),
        "common_seeds": dict(seeds_by_task),
        "excluded_complete": {model: len(cells) - len(common) for model, cells in models.items()},
        "missing_tracks": sorted(set(TRACKS) - {task.split(".")[0] for task in seeds_by_task}),
    }
    scopes = {}
    if common:
        for model, cells in models.items():
            summary = summarize({key: cells[key] for key in common})
            for scope, metrics in dict(summary["by_track"], macro=summary["macro"]).items():
                scopes.setdefault(scope, {})[model] = metrics
    return coverage, scopes


def coding_associations(models, coding):
    if not coding:
        return None
    scores = coding["scores"]
    coverage, scopes = panel({model: cells for model, cells in models.items() if model in scores})
    names = coverage["models"]
    coding_scores = [scores[model] for model in names]
    associations = {}
    for scope, metrics in scopes.items():
        associations[scope] = {
            metric: spearman(coding_scores, [metrics[model][metric] for model in names])
            for metric in ("base_passed", "edited_passed", "AB_passed", "all_four",
                      "base_score", "edited_score")
        }
    return {
        "benchmark": coding["benchmark"], "panel": coverage,
        "without_score": sorted(models.keys() - scores.keys()),
        "without_outputs": sorted(scores.keys() - models.keys()),
        "spearman": associations or None,
    }


def reversals(metrics):
    flips = []
    for left, right in combinations(sorted(metrics), 2):
        for base, edits in (("base_passed", ("edited_passed", "AB_passed", "all_edits")),
                            ("base_score", ("edited_score", "AB_score"))):
            base_winner, edit_winner = sorted(
                (left, right), key=lambda model: metrics[model][base], reverse=True
            )
            gap = metrics[base_winner][base] - metrics[edit_winner][base]
            for edit in edits:
                reverse = metrics[edit_winner][edit] - metrics[base_winner][edit]
                if gap > 1e-12 and reverse > 1e-12:
                    flips.append(dict(base_metric=base, edit_metric=edit, base_winner=base_winner,
                                      edit_winner=edit_winner, base_margin=gap, edit_margin=reverse))
    return flips


def fidelity(models):
    coverage, scopes = panel(models)
    return {
        "per_model": {model: summarize(cells) for model, cells in models.items()},
        "panel": coverage,
        "matched": scopes or None,
        "reversals": ({scope: reversals(metrics) for scope, metrics in scopes.items()}
                      if scopes and len(models) >= 2 else None),
    }


def pair_metrics(members):
    flags = ("valid", *NAMES[:-1], "passed", "score")
    result = average({metric: row[metric] for metric in flags} for row in members.values())
    result["both"] = int(all(row["passed"] for row in members.values()))
    return result


def evidence(modes):
    """Match identical cases and seeds across modes independently of prompt IDs."""
    contrasts = {}
    for after, before in (("diagnostic", "placebo"), ("diagnostic", "base"),
                          ("placebo", "base"), ("stated", "base")):
        treatment = modes.get(after, {})
        reference = modes.get(before, {})
        keys = sorted(treatment.keys() & reference.keys())
        contrasts[f"{after}_minus_{before}"] = {
            "pairs": len(keys),
            "delta": average(difference(treatment[key], reference[key]) for key in keys),
        }
    return {
        "modes": {
            mode: {"pairs": len(modes.get(mode, {})), "mean": average(modes.get(mode, {}).values())}
            for mode in MODES
        },
        "contrasts": contrasts,
    }


def family_effects(base, feedback):
    """Balanced by family first. The sign test uses one vote per family."""
    groups = defaultdict(list)
    for task, seed in sorted(base):
        groups[task.split(".")[1]].append((task, seed))
    arms = [
        {family: average(cells[key] for key in keys) for family, keys in groups.items()}
        for cells in (base, feedback)
    ]
    deltas = {family: difference(arms[1][family], arms[0][family]) for family in groups}
    values = [delta["edited_passed"] for delta in deltas.values()]
    wins = sum(value > 1e-12 for value in values)
    losses = sum(value < -1e-12 for value in values)
    non_ties = wins + losses
    tail = sum(comb(non_ties, index) for index in range(min(wins, losses) + 1))
    return {
        "base": average(arms[0].values()), "feedback": average(arms[1].values()),
        "delta": average(deltas.values()), "family_deltas": deltas,
        "edited_passed_sign_test": {
            "wins": wins, "losses": losses, "ties": len(values) - non_ties,
            "p_two_sided": min(1.0, 2 * tail / (2 ** non_ties)) if non_ties else None,
        },
    }
