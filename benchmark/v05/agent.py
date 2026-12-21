"""One bounded interactive episode per task. Preserve individual actions for audit."""

import argparse
import base64
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from benchmark.generate import request_completion
from benchmark.v03.verifier import canonical, digest
from benchmark.v04.collect import MODELS, codex

from .build import PRIVATE, PUBLIC, ROOT, trial
from .contract import PAIRED
from .sandbox import OUTPUT, execute, tool_image
from .sandbox import PUBLIC as FILES

ACTIONS = 2
EXTENDED = 6
BUDGET = 32768
DISABLED = ("code_mode_host", "image_generation", "view_image", "sleep_tool", "shell_snapshot")
INSTRUCTION = """You control a real offline Python 3.11 tool. Return ONLY executable Python, without backticks,
to issue the next action. No native shell, browser or host tools. The harness runs your Python in a fresh
process and feeds you stdout, exceptions and the public calibration check. Work toward a program.json file.
The grader runs separately after your interaction. You have up to {limit} Python actions. When the file fits
all public observations, it is automatically submitted. Otherwise the last file at the end is submitted.
Each action has 1 CPU and 1 GiB memory. Scripts are saved as turn1.py, turn2.py etc. Regular top-level
files with simple names persist up to 2 MB total. No variables persist. Use print for feedback (6200 chars).
The working directory already contains the read-only originals lab.py, labels.json, mode.json, camera.png,
sound.wav. Only code in your response executes. Do not output a prose explanation or a tool-call JSON.
"""


def fixed(task):
    return {name: digest((task / "environment" / name).read_bytes()) for name in FILES}


def instruction(limit):
    return INSTRUCTION.format(limit={2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}[limit])


def protocol(limit=ACTIONS):
    return dict(
        action_limit=limit,
        prefix_sha256=digest(instruction(limit).encode()),
        models=list(MODELS),
        agent="offline_python",
        feedback="stdout and public calibration",
        gpt_effort="medium",
        deepseek_thinking=True,
        deepseek_effort="high",
        deepseek_max_tokens=BUDGET,
        episodes_per_task=1,
        tool_limits=dict(
            cpus=1,
            memory_mib=1024,
            network=False,
            timeout_policy="unscored interruption",
            output_chars=6200,
            persist_bytes=2_000_000,
        ),
    )


def action(text):
    match = re.search(r"```(?:python|py)?[ \t]*\n(.*?)```", text, re.S | re.I)
    return (match[1] if match else text).strip() + "\n"


def message(task, history, limit=ACTIONS):
    prompt = instruction(limit) + "\n" + (task / "instruction.md").read_text()
    for n, (code, feedback) in enumerate(history, 1):
        prompt += f"\n--- You ran turn{n}.py ---\n{code}\n--- Tool feedback ---\n{json.dumps(feedback, ensure_ascii=False)}\n"
    return prompt + f"\nAction {len(history) + 1}/{limit}. Return only the next Python script."


def write(path, obj):
    with path.open("xb") as f:
        f.write(canonical(obj))


def episode(
    task,
    model,
    dest,
    container,
    live=False,
    limit=ACTIONS,
    *,
    seconds=900,
    record_timeout=False,
    complete=None,
):
    dest.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = dict(
        task=task.name,
        model=model,
        files=fixed(task),
        protocol=episode_protocol(model, limit),
        instruction=digest((task / "instruction.md").read_bytes()),
    )
    meta = dest / "lock.json"
    if not meta.exists():
        write(meta, lock)
    if meta.read_bytes() != canonical(lock):
        raise ValueError("Protocol drift")
    history = []
    work = {}
    usage = 0
    for turn in range(1, limit + 1):
        prompt = message(task, history, limit)
        signature = digest(prompt.encode())
        reply = dest / f"response-{turn}.json"
        if not reply.exists():
            if not live:
                raise RuntimeError("Missing action. Use --live with a bounded task count.")
            start = time.monotonic()
            response = (
                complete(model, prompt)
                if complete is not None
                else (
                    codex(model, prompt, disable_extra=DISABLED)
                    if model.startswith("gpt-")
                    else request_completion(model, prompt, BUDGET, thinking=True)
                )
            )
            write(
                reply, dict(prompt=signature, response=response, seconds=time.monotonic() - start)
            )
        entry = json.loads(reply.read_bytes())
        if entry["prompt"] != signature:
            raise ValueError("Prompt drift")
        res = entry["response"]
        if model.startswith("deepseek") and res["model_returned"] != model:
            raise ValueError("Unexpected DeepSeek alias")
        if res["finish_reason"] == "protocol":
            raise RuntimeError("Unrecognized session events. Review the turn without resampling.")
        code = action(res["content"])
        trace = dest / f"tool-{turn}.json"
        if not trace.exists():
            if container is None:
                raise RuntimeError("Cannot execute tools in audit mode")
            updated, feedback = execute(
                container,
                task / "environment",
                work,
                code,
                turn,
                seconds=seconds,
                record_timeout=record_timeout,
            )
            write(
                trace,
                dict(
                    code=digest(code.encode()),
                    feedback=feedback,
                    files={k: base64.b64encode(v).decode() for k, v in updated.items()},
                ),
            )
        record = json.loads(trace.read_bytes())
        if record["code"] != digest(code.encode()):
            raise ValueError("Tool trace and response disagree")
        feedback = record["feedback"]
        work = {k: base64.b64decode(v) for k, v in record["files"].items()}
        history.append((code, feedback))
        stats = res.get("usage") or {}
        usage += stats.get("output_tokens", stats.get("completion_tokens", 0))
        if live:
            print(
                task.name,
                model,
                turn,
                res["finish_reason"],
                feedback["exit"],
                feedback["fit"],
                flush=True,
            )
        if feedback["fit"]:
            break
    submission = work.get(OUTPUT, b"")
    saved = dest / "submitted.json"
    if not saved.exists() and container is None:
        raise RuntimeError("No saved candidate in audit mode")
    if not saved.exists():
        with saved.open("xb") as f:
            f.write(submission)
    if saved.read_bytes() != submission:
        raise ValueError("Modified final candidate")
    return dict(
        actions=len(history),
        output_tokens=usage,
        calibration=feedback["fit"],
        source_sha256=digest(submission),
    )


def episode_protocol(model, limit):
    if model in MODELS:
        return protocol(limit)
    from .providers import MODELS as extra

    if model not in extra or limit != ACTIONS:
        raise ValueError("Unknown follow-up condition")
    policy = protocol(limit)
    return dict(
        models=list(extra),
        reasoning="provider default",
        max_tokens=BUDGET,
        **{
            k: v
            for k, v in policy.items()
            if k != "models" and not k.startswith(("gpt_", "deepseek_"))
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", action="store_true")
    p.add_argument("--extended", action="store_true", help="Separate full-panel GPT-6.3 control")
    p.add_argument(
        "--pilot-actions", type=int, choices=(2, 3, 4, 5, 6), help="Public calibration cohort only"
    )
    p.add_argument("--model", choices=MODELS, required=True)
    p.add_argument("--limit", type=int, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    if args.limit < 1 or args.workers < 1:
        p.error("Positive limits required")
    os.umask(0o077)
    root = PRIVATE / "harbor" if args.private else PUBLIC
    dest = (PRIVATE if args.private else ROOT / "runs/v05-dev") / "models" / args.model
    from benchmark.v03.grade import verify

    tasks = [root / "tasks" / q["id"] for q in verify(root)]
    limit = args.pilot_actions or ACTIONS
    if args.extended:
        if not args.private or args.pilot_actions or args.model != MODELS[0]:
            p.error("The extended control is reserved for the private GPT-6.3 panel")
        limit = EXTENDED
        dest = PRIVATE / "extended" / args.model
    if args.pilot_actions:
        if args.private:
            p.error("Pilot budgets are restricted to public tasks")
        names = {trial(f, (6 - limit) % 4)[1] for f in PAIRED}
        tasks = [task for task in tasks if task.name in names]
        dest = dest / f"pilot-{limit}"
    if args.private:
        from .report import fingerprint

        if fingerprint() != json.loads((PRIVATE / "frozen.json").read_bytes()):
            raise ValueError("Run the experiment only on the frozen panel")
    container = tool_image() if args.live else None
    todo = []
    for task in tasks:
        if (dest / task.name / "submitted.json").exists():
            episode(task, args.model, dest / task.name, container, limit=limit)
        else:
            todo.append(task)
    failed = 0
    with ThreadPoolExecutor(args.workers) as pool:
        futures = {
            pool.submit(episode, t, args.model, dest / t.name, container, args.live, limit): t.name
            for t in todo[: args.limit]
        }
        for job in as_completed(futures):
            try:
                job.result()
            except Exception as e:
                print(futures[job], "ERROR", type(e).__name__, str(e)[:125], flush=True)
                failed += 1
    if failed:
        raise SystemExit("Unfinished episodes. Resume from saved actions.")


if __name__ == "__main__":
    main()
