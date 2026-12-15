"""Offline protocol checks. In-memory fixtures never enter model reports."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import experiments, generate, report, run, sandbox
from .outputs.c2e import tasks
from .pairs import paired


def fixture(model, task, base, edited):
    track, family = task.split(".")
    for variant in tasks.VARIANTS:
        score = base if variant == "base" else edited
        yield json.dumps(dict(model=model, seed=0, budget="fixture", suite="outputs",
                              task=task, track=track, family=family, mode="frozen",
                              variant=variant, passed=score == 1, score=score,
                              source_sha256=generate.digest(model + task)))


def check_analysis():
    scores = {"fixture1": 1, "fixture2": 2, "fixture3": 3}
    coding = dict(benchmark="fixture", independent=True, scores=scores)
    lines = []
    for model, rank in scores.items():
        lines.extend(fixture(model, "image.bounce", rank / 3, (4 - rank) / 3))
    report = experiments.analyze(lines, {"coding": coding})
    public = report["public_dev"]["fixture"]
    ranks = public["h1"]["spearman"]["macro"]
    assert math.isclose(ranks["base_score"], 1)
    assert math.isclose(ranks["edited_score"], -1)
    assert public["h2"]["reversals"]["macro"]
    assert report["h3"] is None
    assert experiments.analyze(lines[:-1])["incomplete"]
    for bad in (lines + [lines[0]], [lines[0], lines[1].replace(
            generate.digest("fixture1image.bounce"), generate.digest("changed"))]):
        try:
            experiments.analyze(bad)
        except ValueError:
            continue
        raise AssertionError("Duplicate or mutated observation accepted")

    arm = dict(vendor="fixture", parent="fixture", training_protocol="fixture",
               training_families=["fixture_train"])
    design = dict(budget="fixture", seeds=[0], tasks=["image.fixture_reserved"],
                  provenance="fixture", sealed=True, base=dict(arm, model="before"),
                  execution_feedback=dict(arm, model="after"))
    holdout = list(fixture("before", design["tasks"][0], 1, 0))
    holdout.extend(fixture("after", design["tasks"][0], 1, 1))
    effect = experiments.analyze(holdout, {"h3": design})["h3"]["effect"]
    assert effect["delta"]["edited_passed"] == 1
    assert experiments.analyze(holdout[:-1], {"h3": design})["h3"]["effect"] is None
    for change in ({"tasks": ["image.bounce"]}, {"tasks": ["image.fixture_train"]},
                   {"execution_feedback": dict(arm, model="after", parent="different")}):
        try:
            experiments.analyze([], {"h3": dict(design, **change)})
        except ValueError:
            continue
        raise AssertionError("Invalid training contrast accepted")


def check_evidence():
    selected = run.cases("full")
    lines = []
    for mode in paired.MODES:
        programs = paired.control(mode, "two_rule")
        entries = {key: (json.dumps(value), "fixture") for key, value in programs.items()}
        rows = run.score_pairs(mode, entries, selected,
                               dict(model="fixture", seed=0, budget="fixture"))
        lines.extend(map(json.dumps, rows))
    report = experiments.analyze(lines)
    assert report["rows"] == 288 and not report["incomplete"]
    evidence = report["public_dev"]["fixture"]["pair_evidence"]["fixture"]
    assert evidence["modes"]["diagnostic"]["mean"]["both"] == 1
    assert evidence["modes"]["placebo"]["mean"]["both"] == 0
    for profile, expected in (("smoke", 24), ("pilot", 54), ("full", 234)):
        plan = list(run.jobs(profile, "both", run.cases(profile)))
        assert len(plan) == len({item["id"] for _, item in plan}) == expected


def check_rule_protocol():
    mode, item = next(run.jobs("smoke", "pairs", run.cases("smoke")))
    protocols = [(256, "original"), (1024, "original"), (1024, "array")]
    assert len({run.protocol(*settings) for settings in protocols}) == 3
    with TemporaryDirectory() as folder, patch.object(generate, "request_completion") as request:
        request.return_value = {"content": '["a", "k"]'}
        args = (Path(folder), "fixture", 0, mode, item)
        keys = []
        for tokens, style in protocols:
            result, key = generate.completion(*args, offline=False, rule_tokens=tokens,
                                              rule_format=style)
            instruction = generate.ARRAY_INSTRUCTION if style == "array" else None
            request.assert_called_with("fixture", item["prompt"], tokens, instruction)
            assert generate.completion(*args, offline=True, rule_tokens=tokens,
                                       rule_format=style) == (result, key)
            keys.append(key)
        assert request.call_count == len(set(keys)) == 3
        assert generate.completion(*args, offline=True)[1] == keys[0]
    assert report.invalid_json_reason("incomplete", "length") == "truncated"
    assert report.invalid_json_reason("[“a”, “k”]", "stop") == "curly_quotes"
    assert report.invalid_json_reason("text\n```json\n[]\n```", "stop") == "mixed_markdown"


def check_worker():
    worker = sandbox.image_id()
    reference = Path(__file__).parent / "outputs" / "baselines" / "reference.py"
    source = reference.read_text(encoding="utf-8")
    for task in tasks.TASKS:
        config = tasks.quartet(task, 0)["base"]
        result = sandbox.evaluate(source, config, worker)
        assert result["resolved"], (task, result["reason"])
    config = tasks.quartet("image.bounce", 0)["base"]
    assert not sandbox.evaluate("print(42)", config, worker)["resolved"]
    config = tasks.quartet("control.courier", 0)["base"]
    assert not sandbox.evaluate("print('X')", config, worker)["resolved"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    check_analysis()
    check_evidence()
    check_rule_protocol()
    if args.worker:
        check_worker()
    print("TOE protocol checks passed")


if __name__ == "__main__":
    main()
