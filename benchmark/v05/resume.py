"""Re-execute an interrupted final action unchanged, with no generation calls."""

import argparse
import base64
import json
import os
from concurrent.futures import ThreadPoolExecutor

from benchmark.v03.grade import verify
from benchmark.v03.verifier import digest

from . import followup
from .agent import ACTIONS, EXTENDED, MODELS, action, episode, message, write
from .build import PRIVATE
from .report import fingerprint
from .sandbox import OUTPUT, tool_image


def finalize_timeout(task, model, folder, limit, seconds):
    """Record an already-observed >=3600s watchdog timeout on a saved final action."""
    history = []
    work = {}
    for turn in range(1, limit):
        reply = json.loads((folder / f"response-{turn}.json").read_bytes())
        prompt = message(task, history, limit)
        if reply["prompt"] != digest(prompt.encode()):
            raise ValueError("Prompt drift")
        code = action(reply["response"]["content"])
        trace = json.loads((folder / f"tool-{turn}.json").read_bytes())
        if trace["code"] != digest(code.encode()):
            raise ValueError("Tool trace and response disagree")
        work = {k: base64.b64decode(v) for k, v in trace["files"].items()}
        history.append((code, trace["feedback"]))
    final_prompt = message(task, history, limit)
    final_reply = json.loads((folder / f"response-{limit}.json").read_bytes())
    if final_reply["prompt"] != digest(final_prompt.encode()):
        raise ValueError("Final prompt drift")
    final_code = action(final_reply["response"]["content"])
    if OUTPUT in work:
        raise ValueError("Unexpected prior program.json before final timeout")
    feedback = dict(
        stdout="",
        exit=124,
        calibration=f"Timed out after {seconds}s watchdog.",
        fit=False,
        timed_out=True,
        watchdog_seconds=seconds,
    )
    write(
        folder / f"tool-{limit}.json",
        dict(
            code=digest(final_code.encode()),
            feedback=feedback,
            files={k: base64.b64encode(v).decode() for k, v in work.items()},
        ),
    )
    with (folder / "submitted.json").open("xb") as f:
        f.write(b"")
    return episode(task, model, folder, None, live=False, limit=limit)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=(*MODELS, *followup.MODELS), required=True)
    p.add_argument("--extended", action="store_true")
    p.add_argument("--seconds", type=int, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--record-timeout", action="store_true")
    p.add_argument("--finalize-verified-timeout", action="store_true")
    p.add_argument("--task", action="append", required=True)
    args = p.parse_args()
    os.umask(0o077)
    if args.seconds <= 900 or args.workers < 1 or (args.extended and args.model != MODELS[0]):
        p.error("Expected an increased watchdog and an existing protocol")
    if (args.record_timeout or args.finalize_verified_timeout) and args.seconds < 3600:
        p.error("Recording a final timeout requires at least a 3600s watchdog")
    if fingerprint() != json.loads((PRIVATE / "frozen.json").read_bytes()):
        raise ValueError("Panel drift")
    root = PRIVATE / "harbor"
    limit = EXTENDED if args.extended else ACTIONS
    folders = PRIVATE / ("extended" if args.extended else "models") / args.model
    if args.model in followup.MODELS:
        if json.loads(followup.LOCK.read_bytes()) != followup.commitment():
            p.error("Follow-up commitment mismatch")
        if args.finalize_verified_timeout:
            p.error("Replay the saved follow-up action with the longer watchdog")
        followup.tasks()
        folders = followup.BASE / args.model
    tasks = {q["id"] for q in verify(root)}
    if not set(args.task) <= tasks or len(set(args.task)) != len(args.task):
        p.error("Unknown or duplicate task")
    for name in args.task:
        folder = folders / name
        needed = [
            "lock.json",
            *[f"response-{k}.json" for k in range(1, limit + 1)],
            *[f"tool-{k}.json" for k in range(1, limit)],
        ]
        if not all((folder / k).is_file() for k in needed) or any(
            (folder / k).exists() for k in ("submitted.json", f"tool-{limit}.json", "score.json")
        ):
            p.error("Only an interrupted final execution with a saved reply can be resumed")
    if args.finalize_verified_timeout:
        for name in args.task:
            result = finalize_timeout(
                root / "tasks" / name, args.model, folders / name, limit, args.seconds
            )
            print(name, result["actions"], "actions, verified timeout recorded", flush=True)
        return
    image = tool_image()

    def run(name):
        result = episode(
            root / "tasks" / name,
            args.model,
            folders / name,
            image,
            live=False,
            limit=limit,
            seconds=args.seconds,
            record_timeout=args.record_timeout,
        )
        print(name, result["actions"], "actions, candidate recorded", flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(run, args.task))


if __name__ == "__main__":
    main()
