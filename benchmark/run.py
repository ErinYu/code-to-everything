"""Run a reproducible TOE development panel. Live generation requires an explicit flag."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
import json
from pathlib import Path
import sys

from . import data, generate, sandbox
from .outputs.c2e import tasks
from .pairs import paired

MODELS = ("deepseek-flash", "deepseek-v4-pro")


def protocol(rule_tokens, rule_format):
    budget = f"v0.2:single-pass:temperature-0:no-thinking:4096py:{rule_tokens}expr:12s"
    if rule_format == "array":
        budget += ":array-" + generate.digest(generate.ARRAY_INSTRUCTION)[:12]
    return budget


def cases(profile):
    if profile == "full":
        return list(paired.instances())
    count = 1 if profile == "smoke" else 2
    selected = []
    for _, group in groupby(paired.instances(), key=lambda case: case[0]):
        members = list(group)
        selected.extend(members[:1] if count == 1 else [members[0], members[-1]])
    return selected


def jobs(profile, suite, selected):
    if suite != "pairs":
        for item in data.read_prompts("outputs"):
            if profile == "smoke" and tasks.TASKS.index(item["id"]) % 3:
                continue
            yield "outputs", item
    if suite != "outputs":
        for mode in paired.MODES:
            needed = {paired.hid(paired.prompt(case, rule, mode))
                      for case in selected for rule in (0, 1)}
            for item in data.read_prompts(mode):
                if item["id"] in needed:
                    yield mode, item


def score_outputs(task, source, image, common):
    track, family = task.split(".")
    for variant, config in tasks.quartet(task, common["seed"]).items():
        result = sandbox.evaluate(source, config, image)
        yield dict(common, suite="outputs", task=task, track=track, family=family,
                   mode="frozen", variant=variant, params=config["params"],
                   source_sha256=generate.digest(source), passed=result["resolved"],
                   score=result["score"], reason=result["reason"], checks=result["checks"])


def score_pairs(mode, entries, selected, common):
    programs = {}
    for pid, (text, _) in entries.items():
        try:
            programs[pid] = json.loads(text)
        except (ValueError, RecursionError):
            programs[pid] = None
    for case in selected:
        family, first, second, _ = case
        for rule in (0, 1):
            pid = paired.hid(paired.prompt(case, rule, mode))
            text, cache_key = entries[pid]
            checks = paired.check(case, rule, programs[pid])
            score = sum(checks[name] for name in paired.NAMES[:-1]) / 6
            yield dict(common, suite="pairs", task=f"{mode}:{pid}", track="pairs",
                       mode=mode, variant="member", family=family, a=first, b=second,
                       rule=rule, source_sha256=generate.digest(text), cache_key=cache_key,
                       passed=bool(checks["all"]), score=score, **checks)


def run_model(model, args, plan, selected, image):
    common = dict(model=model, budget=protocol(args.rule_tokens, args.rule_format), seed=args.seed)
    cache = args.directory / "responses"
    cache.mkdir(parents=True, exist_ok=True)
    entries = {mode: {} for mode in paired.MODES}
    usage = []
    target = args.directory / f"{model}.jsonl"
    temp = target.with_suffix(".partial")

    def fetch(job):
        suite, item = job
        return generate.completion(cache, model, args.seed, suite, item, offline=not args.live,
                                   rule_tokens=args.rule_tokens, rule_format=args.rule_format)

    def batches(pool):
        for start in range(0, len(plan), args.workers):
            batch = plan[start:start + args.workers]
            yield from zip(batch, pool.map(fetch, batch))

    with temp.open("w", encoding="utf-8") as stream, ThreadPoolExecutor(args.workers) as pool:
        for index, (job, result) in enumerate(batches(pool), 1):
            suite, item = job
            response, key = result
            usage.append(dict(suite=suite, task=item["id"], cache_key=key,
                              **{field: value for field, value in response.items() if field != "content"}))
            text = generate.extract(response["content"])
            if suite == "outputs":
                rows = score_outputs(item["id"], text, image, dict(common, cache_key=key))
                for row in rows:
                    stream.write(json.dumps(row) + "\n")
            else:
                entries[suite][item["id"]] = text, key
            stream.flush()
            print(f"{model} {index}/{len(plan)} {suite} {item['id']}", flush=True)
        for mode, programs in entries.items():
            if programs:
                for row in score_pairs(mode, programs, selected, common):
                    stream.write(json.dumps(row) + "\n")
    generate.write_json(target.with_suffix(".usage.json"), usage)
    temp.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["smoke", "pilot", "full"], default="smoke")
    parser.add_argument("--suite", choices=["outputs", "pairs", "both"], default="both")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    parser.add_argument("--seed", type=int, default=0, help="quartet seed and sample index")
    parser.add_argument("--rule-tokens", type=int, help="rule completion token cap (default 1024)")
    parser.add_argument("--rule-format", choices=["original", "array"],
                        help="rule response instruction (default array)")
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=1,
                        help="parallel generation requests per model")
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="allow paid DeepSeek requests")
    parser.add_argument("--plan", action="store_true", help="report request counts without running")
    args = parser.parse_args()
    if args.seed < 0 or len(set(args.models)) != len(args.models):
        parser.error("use a nonnegative seed and unique models")
    path = args.directory / "run.json"
    previous = json.loads(path.read_text()) if path.is_file() else None
    if args.suite == "outputs":
        if args.rule_tokens is not None or args.rule_format is not None:
            parser.error("rule options require the pairs suite")
        args.rule_tokens, args.rule_format = 256, "original"
    if args.rule_tokens is None:
        args.rule_tokens = previous.get("rule_tokens", 256) if previous else 1024
    if args.rule_format is None:
        args.rule_format = previous.get("rule_format", "original") if previous else "array"
    if not 1 <= args.rule_tokens <= 8192:
        parser.error("use a rule budget between 1 and 8192 tokens")
    selected = cases(args.profile)
    plan = list(jobs(args.profile, args.suite, selected))
    budget = protocol(args.rule_tokens, args.rule_format)
    print(f"{len(plan)} prompts per model, {len(plan) * len(args.models)} planned completions, "
          f"budget {budget}", flush=True)
    if args.plan:
        return
    image = sandbox.image_id() if args.suite != "pairs" else None
    manifest = dict(profile=args.profile, suite=args.suite, seed=args.seed, budget=budget,
                    image=image, data_version=data.VERSION, models=sorted(args.models))
    if (args.rule_tokens, args.rule_format) != (256, "original"):
        manifest.update(rule_tokens=args.rule_tokens, rule_format=args.rule_format)
    args.directory.mkdir(parents=True, exist_ok=True)
    if previous is not None and previous != manifest:
        parser.error("run settings changed, use a different directory")
    generate.write_json(path, manifest)
    with ThreadPoolExecutor(max_workers=len(args.models)) as pool:
        futures = [pool.submit(run_model, model, args, plan, selected, image)
                   for model in args.models]
        for future in futures:
            future.result()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError) as error:
        sys.exit(str(error))
