"""Analyze TOE observation JSONL locally. See docs/experiments.md."""

import argparse
from collections import defaultdict
from itertools import product
import json
import math
from pathlib import Path
import re
import sys

from . import analysis
from .outputs.c2e.tasks import TASKS, TRACKS, VARIANTS, quartet
from .pairs.paired import FAMILIES, MODES, NAMES, instances

PUBLIC_FAMILIES = {task.split(".")[1] for task in TASKS} | FAMILIES.keys()
PAIR_CASES = {case[:3] for case in instances()}
FLAGS = ("valid", *NAMES[:-1])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"invalid JSON number {value}")


def parse(line):
    return json.loads(line, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def label(value):
    return isinstance(value, str) and bool(value) and value.strip() == value


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def seed_index(value):
    return type(value) is int and value >= 0


def family_id(value):
    return label(value) and re.fullmatch(r"[a-z][a-z0-9_-]*", value)


def check_fields(obj, fields):
    require(isinstance(obj, dict) and obj.keys() == set(fields.split()),
            f"expected exactly these fields: {fields}")


def check_list(values, predicate, name):
    require(isinstance(values, list) and values and all(map(predicate, values))
            and len(set(values)) == len(values), f"invalid or duplicate {name}")


def validate_metadata(meta):
    """Validate a single external coding scale and optional sealed training contrast."""
    require(isinstance(meta, dict) and meta.keys() <= {"coding", "h3"},
            "metadata allows only coding and h3")
    if "coding" in meta:
        coding = meta["coding"]
        check_fields(coding, "benchmark independent scores")
        scores = coding["scores"]
        require(label(coding["benchmark"]) and coding["independent"] is True,
                "coding requires an independent benchmark")
        require(isinstance(scores, dict) and scores and
                all(label(model) and number(value) for model, value in scores.items()),
                "expected finite independent coding scores keyed by model")
    if "h3" not in meta:
        return set()

    design = meta["h3"]
    check_fields(design, "budget seeds tasks provenance sealed base execution_feedback")
    require(label(design["budget"]) and label(design["provenance"]) and design["sealed"] is True,
            "H3 requires a budget and sealed family holdout provenance")
    check_list(design["seeds"], seed_index, "H3 seeds")
    check_list(design["tasks"], label, "H3 tasks")
    families = set()
    for task in design["tasks"]:
        track, _separator, family = task.partition(".")
        require(track in TRACKS and family_id(family) and family not in PUBLIC_FAMILIES,
                f"H3 needs a new non-public family, got {task!r}")
        families.add(family)

    for arm in ("base", "execution_feedback"):
        checkpoint = design[arm]
        check_fields(checkpoint, "model vendor parent training_protocol training_families")
        identifiers = ("model", "vendor", "parent", "training_protocol")
        require(all(label(checkpoint[field]) for field in identifiers),
                f"missing {arm} checkpoint provenance")
        train = checkpoint["training_families"]
        check_list(train, family_id, "training families")
        require(families.isdisjoint(train),
                f"{arm} training overlaps held-out families")
    base, feedback = design["base"], design["execution_feedback"]
    require(base["model"] != feedback["model"], "H3 requires distinct checkpoints")
    for field in ("vendor", "parent", "training_protocol"):
        require(base[field] == feedback[field], f"H3 {field} mismatch")
    require(set(base["training_families"]) == set(feedback["training_families"]),
            "H3 training families differ")
    return set(design["tasks"])


def validate_row(row, holdout):
    require(isinstance(row, dict), "expected a JSON object")
    for field in ("model", "budget", "suite", "task", "family", "track", "mode",
                  "variant", "source_sha256"):
        require(label(row.get(field)), f"invalid or missing {field}")
    require(seed_index(row.get("seed")), "seed must be a nonnegative integer")
    require(type(row.get("passed")) is bool, "passed must be boolean")
    require(number(row.get("score")) and 0 <= row["score"] <= 1, "invalid score")
    task = row["task"]
    if row["suite"] == "outputs":
        require((task in TASKS or task in holdout)
                and task == f'{row["track"]}.{row["family"]}', "unknown or inconsistent task")
        require(row["mode"] == "frozen" and row["variant"] in VARIANTS,
                "expected frozen output variant")
        if task in TASKS and "params" in row:
            expected = quartet(task, row["seed"])[row["variant"]]["params"]
            require(row["params"] == expected, "params do not match quartet(task, seed)")
        return (task, row["seed"]), row["variant"]

    require(row["suite"] == row["track"] == "pairs" and row["mode"] in MODES
            and row["variant"] == "member", "invalid pair suite, track, mode or variant")
    mode, _separator, prompt_id = task.partition(":")
    require(mode == row["mode"] and label(prompt_id), "expected pair task mode:prompt_id")
    require(all(type(row.get(field)) is int for field in ("a", "b", "rule"))
            and row["rule"] in (0, 1), "invalid pair coordinates")
    case = (row["family"], row["a"], row["b"])
    require(case in PAIR_CASES, "unknown public pair instance")
    for field in FLAGS:
        require(type(row.get(field)) is int and row[field] in (0, 1), f"invalid pair flag {field}")
    require(row["valid"] or not any(row[field] for field in NAMES[:-1]), "invalid program with hits")
    require(row["passed"] == all(row[field] for field in FLAGS), "inconsistent pair pass")
    return (*case, row["seed"]), row["rule"]


def collect(lines, holdout):
    """Group rows by sampling unit and enforce shared-source invariants."""
    groups = defaultdict(dict)
    for line_number, line in enumerate(lines, 1):
        try:
            row = parse(line)
            key, member = validate_row(row, holdout)
            mode = row["mode"]
            group = groups[row["budget"], row["model"], mode, key]
            require(member not in group, f"duplicate {mode} observation {key} {member}")
            if group and mode in ("frozen", "base", "placebo"):
                first = next(iter(group.values()))
                require(first["source_sha256"] == row["source_sha256"],
                        f"source changed within {mode} {key}")
                if mode != "frozen":
                    shared = ("task", "valid", "preview", "B", "keep")
                    require(all(first[field] == row[field] for field in shared)
                            and not any(first[field] and row[field] for field in ("A", "AB", "use")),
                            "incompatible outcomes for a shared pair prompt")
            group[member] = row
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"line {line_number}: {exc}") from exc
    return groups


def training_contrast(design, held_cells):
    expected = set(product(design["tasks"], design["seeds"]))
    models = [design[field]["model"] for field in ("base", "execution_feedback")]
    arms = [held_cells.get((design["budget"], model), {}) for model in models]
    missing = {model: sorted(expected - cells.keys()) for model, cells in zip(models, arms)}
    return {
        "design": design, "missing_or_incomplete": missing,
        "effect": None if any(missing.values()) else analysis.family_effects(*arms),
    }


def analyze(lines, metadata=None):
    """Analyze JSONL strings without merging inference budgets or evaluation splits."""
    meta = {} if metadata is None else metadata
    holdout = validate_metadata(meta)
    groups = collect(lines, holdout)
    outputs = defaultdict(lambda: defaultdict(dict))
    pairs = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    held_cells = defaultdict(dict)
    incomplete = []
    for (budget, model, mode, key), group in sorted(groups.items()):
        if mode == "frozen":
            if key[0] in holdout:
                design = meta["h3"]
                require(budget == design["budget"] and key[1] in design["seeds"]
                        and model in (design["base"]["model"], design["execution_feedback"]["model"]),
                        "held-out row outside declared H3 model, budget or seeds")
                cells = held_cells[budget, model]
            else:
                cells = outputs[budget][model]
            expected, measure = VARIANTS, analysis.quartet_metrics
        else:
            cells = pairs[budget][model][mode]
            expected, measure = (0, 1), analysis.pair_metrics
        missing = [member for member in expected if member not in group]
        if missing:
            incomplete.append(dict(budget=budget, model=model, mode=mode,
                                   key=key, missing=missing))
        else:
            cells[key] = measure(group)

    public = {}
    for budget in sorted(outputs.keys() | pairs.keys()):
        models = outputs.get(budget, {})
        public[budget] = {
            "h1": analysis.coding_associations(models, meta.get("coding")) if models else None,
            "h2": analysis.fidelity(models) if models else None,
            "pair_evidence": {model: analysis.evidence(modes)
                              for model, modes in pairs.get(budget, {}).items()} or None,
        }
    return {
        "rows": sum(map(len, groups.values())),
        "incomplete": incomplete, "public_dev": public,
        "h3": training_contrast(meta["h3"], held_cells) if "h3" in meta else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", help="JSONL path or - for stdin")
    parser.add_argument("--metadata", type=Path, help="independent coding scores and/or H3 design")
    args = parser.parse_args()
    try:
        metadata = parse(args.metadata.read_text(encoding="utf-8")) if args.metadata else {}
        require(isinstance(metadata, dict), "metadata must be a JSON object")
        if args.observations == "-":
            result = analyze(sys.stdin, metadata)
        else:
            with open(args.observations, encoding="utf-8") as lines:
                result = analyze(lines, metadata)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OverflowError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
