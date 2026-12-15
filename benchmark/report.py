"""Audit a completed local panel and write a descriptive report beside the raw runs."""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import data, experiments, generate, grid, run
from .outputs.c2e import tasks
from .pairs import paired


def records(path):
    return [experiments.parse(line) for line in path.read_text(encoding="utf-8").splitlines()]


def audit_grid(path, manifest, model, quartets):
    rows = records(path)
    configs = {item["id"]: item for item in data.configurations()}
    observed = {}
    for row in rows:
        expected = configs.pop(row["id"], None)
        if not expected or any(row[field] != value for field, value in expected.items()):
            raise ValueError(f"Unexpected configuration in {path.name}")
        if row["image"] != manifest["image"] or row["model"] != model or row["seed"] != manifest["seed"]:
            raise ValueError(f"Grid run mismatch in {path.name}")
        observed[row["task"], json.dumps(row["params"], sort_keys=True)] = row
    if configs or not quartets:
        raise ValueError(f"Incomplete sweep in {path.name}")
    sources = {row["task"]: row["source_sha256"] for row in quartets}
    if any(row["source_sha256"] != sources.get(row["task"]) for row in rows):
        raise ValueError(f"Program changed between configurations in {path.name}")
    for row in quartets:
        repeat = observed[row["task"], json.dumps(row["params"], sort_keys=True)]
        if any(row[key] != repeat[key] for key in ("score", "passed", "checks")):
            raise ValueError(f"Quartet and grid differ for {repeat['id']} in {path.name}")
    return grid.summary(rows)


def invalid_json_reason(text, finish_reason):
    if finish_reason == "length":
        return "truncated"
    if not text:
        return "empty"
    if "```" in text:
        return "mixed_markdown"
    if any(char in text for char in "“”"):
        return "curly_quotes"
    return "other"


def audit_model(root, manifest, model):
    tokens = manifest.get("rule_tokens", 256)
    style = manifest.get("rule_format", "original")
    if manifest["budget"] != run.protocol(tokens, style):
        raise ValueError("Budget or format differs from the generation protocol")
    selected = run.cases(manifest["profile"])
    jobs = list(run.jobs(manifest["profile"], manifest["suite"], selected))
    usage = experiments.parse((root / f"{model}.usage.json").read_text())
    if [(entry["suite"], entry["task"]) for entry in usage] != [
        (suite, item["id"]) for suite, item in jobs
    ]:
        raise ValueError(f"Request panel does not match manifest for {model}")
    rows = records(root / f"{model}.jsonl")
    expected = Counter()
    malformed = []
    json_errors = Counter()
    invalid_programs = []
    for (suite, item), entry in zip(jobs, usage):
        response, key = generate.completion(root / "responses", model, manifest["seed"],
                                            suite, item, offline=True, rule_tokens=tokens,
                                            rule_format=style)
        if key != entry["cache_key"] or any(entry[field] != value for field, value in
                                            response.items() if field != "content"):
            raise ValueError(f"Inconsistent request ledger for {model}")
        count = 4 if suite == "outputs" else (2 if suite in ("base", "placebo") else 1)
        text = generate.extract(response["content"])
        source = generate.digest(text)
        if suite != "outputs":
            try:
                json.loads(text)
            except (ValueError, RecursionError):
                malformed.append(item["id"])
                json_errors[invalid_json_reason(text, response["finish_reason"])] += 1
            else:
                if any(row["cache_key"] == key and not row["valid"] for row in rows):
                    invalid_programs.append(item["id"])
        task = item["id"] if suite == "outputs" else f"{suite}:{item['id']}"
        expected[task, key, source] += count
    seen = Counter((row["task"], row["cache_key"], row["source_sha256"]) for row in rows)
    if seen != expected or any(row["model"] != model or row["seed"] != manifest["seed"]
                               or row["budget"] != manifest["budget"] for row in rows):
        raise ValueError(f"Observation coverage or source mismatch for {model}")
    outputs = [row for row in rows if row["suite"] == "outputs"]
    sweep = root / f"{model}.grid.jsonl"
    ledger = {
        "requests": len(usage),
        "model_returned": sorted({entry["model_returned"] for entry in usage}),
        "truncated": [entry["task"] for entry in usage if entry["finish_reason"] == "length"],
        "rule_requests": sum(entry["suite"] != "outputs" for entry in usage),
        "rule_invalid_json": malformed,
        "rule_json_errors": dict(json_errors),
        "rule_invalid_program": invalid_programs,
        "tokens": {key: sum(entry["usage"][key] for entry in usage)
                   for key in ("prompt_tokens", "completion_tokens", "total_tokens")},
        "grid": audit_grid(sweep, manifest, model, outputs) if sweep.exists() else None,
    }
    return rows, ledger


def markdown(manifest, observations, ledger):
    models = manifest["models"]
    lines = ["# TOE v0.2 · Public development run", "",
             f"Profile `{manifest['profile']}` · Seed {manifest['seed']} · `{manifest['budget']}`",
             "", "These are descriptive counts from frozen submissions. "
             "Each evidence mode uses the same rule pairs.", "",
             "| Model | Requests | Truncated | Input tokens | Output tokens |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for model, entry in ledger.items():
        tokens = entry["tokens"]
        lines.append(f"| {model} | {entry['requests']} | {len(entry['truncated'])} | "
                     f"{tokens['prompt_tokens']} | {tokens['completion_tokens']} |")
    if manifest["suite"] != "pairs":
        lines.extend(["", "## Sampled output quartets", "",
                      "Each column counts strict passes. The final column requires the same "
                      "program to pass every variant.", "",
                      "| Model | Track | Base | A | B | AB | All four |",
                      "| --- | --- | ---: | ---: | ---: | ---: | ---: |"])
        for model in models:
            outputs = [row for row in observations[model] if row["suite"] == "outputs"]
            for track in (*tasks.TRACKS, "Total"):
                group = [row for row in outputs if track in ("Total", row["track"])]
                total = len(group) // 4
                hits = Counter(row["variant"] for row in group if row["passed"])
                by_task = Counter(row["task"] for row in group if row["passed"])
                counts = [hits[variant] for variant in tasks.VARIANTS]
                counts.append(sum(count == 4 for count in by_task.values()))
                lines.append(f"| {model} | {track} | " + " | ".join(
                    f"{count}/{total}" for count in counts) + " |")
    if manifest["suite"] != "outputs":
        lines.extend(["", "## Rule response format", "",
                      "Counts use unique requests, before the scorer expands each rule pair. "
                      "Truncation can overlap with invalid JSON. Invalid programs are parseable "
                      "JSON that fail the bounded interpreter. Strict pass rates retain all failures.",
                      "", "| Model | Requests | Invalid JSON | Invalid program |",
                      "| --- | ---: | ---: | ---: |"])
        for model, entry in ledger.items():
            lines.append(f"| {model} | {entry['rule_requests']} | {len(entry['rule_invalid_json'])} | "
                         f"{len(entry['rule_invalid_program'])} |")
        for model, entry in ledger.items():
            if entry["rule_json_errors"]:
                details = ", ".join(f"{key} {count}" for key, count in
                                    sorted(entry["rule_json_errors"].items()))
                lines.extend(["", f"Invalid JSON for {model} ({details})."])
        lines.extend(["", "## Rule evidence", "",
                      "Each pair contains two members. Base and placebo share one response "
                      "per pair, so a double success is impossible by construction.", "",
                      "| Model | Evidence | Valid members | Full passes | Both members |",
                      "| --- | --- | ---: | ---: | ---: |"])
        for model in models:
            for mode in paired.MODES:
                group = [row for row in observations[model] if row["mode"] == mode]
                valid = sum(row["valid"] for row in group)
                passed = Counter((row["family"], row["a"], row["b"]) for row in group if row["passed"])
                both = sum(count == 2 for count in passed.values())
                lines.append(f"| {model} | {mode} | {valid}/{len(group)} | "
                             f"{sum(passed.values())}/{len(group)} | {both}/{len(group)//2} |")
    if any(entry["grid"] for entry in ledger.values()):
        lines.extend(["", "## Full configuration sweep", "",
                      "Raw counts weight each configuration equally. Task-balanced rates "
                      "by axis are in `report.json`.", "",
                      "| Model | Base | A | B | AB | All configurations |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for model, entry in ledger.items():
            sweep = entry["grid"]
            if sweep:
                cells = [f"{axis['passed']}/{axis['n']}" for axis in sweep["by_axis"].values()]
                lines.append(f"| {model} | " + " | ".join(cells) +
                             f" | {sweep['passed']}/{sweep['configurations']} |")
    lines.extend(["", "This panel has no independent coding scores or matched training arms. "
                  "H1 and H3 remain unevaluated. See `report.json` for coverage, individual "
                  "truncated IDs and matched comparisons.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    manifest = experiments.parse((root / "run.json").read_text())
    observations, ledger = {}, {}
    for model in manifest["models"]:
        if model not in run.MODELS:
            parser.error("unexpected model in run manifest")
        observations[model], ledger[model] = audit_model(root, manifest, model)
    report = experiments.analyze(json.dumps(row) for rows in observations.values() for row in rows)
    if report["incomplete"]:
        parser.error("incomplete panel")
    generate.write_json(root / "report.json", dict(report, manifest=manifest, ledger=ledger))
    (root / "report.md").write_text(markdown(manifest, observations, ledger), encoding="utf-8")
    print(f"Verified {report['rows']} observations. Wrote {root}/report.md and report.json")


if __name__ == "__main__":
    main()
