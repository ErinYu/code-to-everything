"""Evaluate frozen programs on every public configuration without calling a model."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import fmean

from . import data, generate, sandbox


def programs(directory, model, seed):
    items = list(data.read_prompts("outputs"))
    if directory is None:
        source = Path(__file__).parent / "outputs" / "baselines" / "reference.py"
        return {item["id"]: source.read_text(encoding="utf-8") for item in items}
    result = {}
    for item in items:
        response, _ = generate.completion(directory / "responses", model, seed,
                                          "outputs", item, offline=True)
        result[item["id"]] = generate.extract(response["content"])
    return result


def grade(config, sources, image):
    task = config["task"]
    source = sources[task]
    payload = {"task": task, "params": config["params"]}
    outcome = sandbox.evaluate(source, payload, image)
    return dict(config, source_sha256=generate.digest(source), passed=outcome["resolved"],
                score=outcome["score"], reason=outcome["reason"], checks=outcome["checks"])


def summary(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["task"], row["axis"]].append(row["passed"])
    counts = Counter(row["axis"] for row in rows)
    return {
        "configurations": len(rows),
        "passed": sum(row["passed"] for row in rows),
        "by_axis": {
            axis: {
                "n": counts[axis],
                "passed": sum(row["passed"] for row in rows if row["axis"] == axis),
                "task_macro_pass": fmean(fmean(flags) for (_, label), flags in grouped.items()
                                         if label == axis),
            }
            for axis in ("base", "A", "B", "AB")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--model", help="one model cached by benchmark.run")
    source.add_argument("--reference", action="store_true", help="trusted positive control")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    root = args.directory
    image = sandbox.image_id()
    if args.reference:
        model, seed, cache = "reference", 0, None
    else:
        manifest = json.loads((root / "run.json").read_text())
        if args.model not in manifest["models"] or manifest["image"] != image:
            parser.error("model or worker image differs from original run")
        model, seed, cache = args.model, manifest["seed"], root
    sources = programs(cache, model, seed)
    configs = list(data.configurations())
    expected = "".join(json.dumps(row) + "\n" for row in configs).encode()
    if expected != (data.ROOT / data.GRID).read_bytes():
        parser.error("invalid configuration grid, run python -m benchmark.data check")
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{model}.grid.jsonl"
    temp = target.with_suffix(".partial")
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool, temp.open("w") as output:
        for row in pool.map(lambda config: grade(config, sources, image), configs):
            record = dict(row, model=model, seed=seed, image=image)
            output.write(json.dumps(record) + "\n")
            rows.append(row)
            if len(rows) % 50 == 0:
                print(f"{model} {len(rows)}/{len(configs)}", flush=True)
                output.flush()
    temp.replace(target)
    generate.write_json(target.with_suffix(".json"), summary(rows))
    print(f"Completed {model} grid with {len(rows)} configurations")


if __name__ == "__main__":
    main()
