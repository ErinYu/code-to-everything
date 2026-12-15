"""Grade an external model's saved text responses under the same development protocol."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from . import experiments, generate, run, sandbox
from .pairs import paired


def score(submission, profile, suite):
    experiments.check_fields(submission, "model budget seed responses")
    if not all(experiments.label(submission[field]) for field in ("model", "budget")):
        raise ValueError("model and budget must identify the exact checkpoint and protocol")
    selected = run.cases(profile)
    plan = list(run.jobs(profile, suite, selected))
    expected = {item["id"] for _, item in plan}
    answers = submission["responses"]
    if not experiments.seed_index(submission["seed"]):
        raise ValueError("seed must be a nonnegative integer")
    if not isinstance(answers, dict) or set(answers) != expected:
        raise ValueError(f"expected exactly {len(expected)} response IDs for {profile}/{suite}")
    if not all(isinstance(text, str) for text in answers.values()):
        raise ValueError("responses must be text, use an empty string for a recorded blank response")

    image = sandbox.image_id() if suite != "pairs" else None
    common = {field: submission[field] for field in ("model", "budget", "seed")}
    entries = {mode: {} for mode in paired.MODES}
    for mode, item in plan:
        key = item["id"]
        text = generate.extract(answers[key])
        if mode == "outputs":
            yield from run.score_outputs(key, text, image, dict(common, image=image))
        else:
            entries[mode][key] = text, None
    for mode, programs in entries.items():
        if programs:
            yield from run.score_pairs(mode, programs, selected, common)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("--profile", choices=["smoke", "pilot", "full"], default="full")
    parser.add_argument("--suite", choices=["outputs", "pairs", "both"], default="both")
    args = parser.parse_args()
    try:
        raw = args.submission.read_bytes()
        fingerprint = sha256(raw).hexdigest()
        records = list(score(experiments.parse(raw), args.profile, args.suite))
        for row in records:
            print(json.dumps(dict(row, submission_sha256=fingerprint), allow_nan=False))
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
