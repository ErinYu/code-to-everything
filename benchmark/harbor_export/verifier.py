"""Harbor verifier entry point. Run in a fresh verifier container, never on host submissions."""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
from statistics import mean
import subprocess
import sys
import tempfile

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))


def grade_pair(spec, source):
    import paired

    try:
        code = json.loads(source)
    except (ValueError, RecursionError):
        code = None
    members = []
    for item in spec["cases"]:
        case = (spec["family"], item["a"], item["b"], item["k"])
        checks = paired.check(case, item["rule"], code)
        score = mean(checks[name] for name in spec["rubric"]["groups"]["pairs"])
        members.append(dict(**item, checks=checks, score=score, passed=bool(checks["all"])))
    return dict(score=max(row["score"] for row in members),
                resolved=any(row["passed"] for row in members), members=members)


def interact(process, config):
    from c2e.world import World

    world = World(config)
    actions = []
    for _ in range(world.optimal + 2):
        process.stdin.write(json.dumps(dict(config, obs=world.obs())).encode() + b"\n")
        process.stdin.flush()
        line = process.stdout.readline(8)
        if not line:
            break
        action = line.decode("ascii").rstrip("\r\n")
        actions.append(action)
        try:
            if world.step(action):
                break
        except ValueError:
            break
    process.stdin.close()
    if process.stdout.read(1):
        raise ValueError("Extra action after the last observation")
    return actions


def timeout(*_):
    raise TimeoutError("Exceeded 12 seconds")


def execute(config, source, root):
    from c2e import verify

    path = root / "main.py"
    path.write_bytes(source)
    work = root / "out"
    work.mkdir()
    identity = {}
    if os.geteuid() == 0:
        root.chmod(0o711)
        path.chmod(0o444)
        os.chown(work, 65534, 65534)
        identity = dict(user=65534, group=65534, extra_groups=[])
    interactive = config["task"].startswith("control.")
    proc = subprocess.Popen(
        [sys.executable, "-IBu", str(path)], cwd=work, start_new_session=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE if interactive else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        **identity,
    )
    actions = None
    try:
        signal.alarm(12)
        if interactive:
            actions = interact(proc, config)
        else:
            proc.communicate(json.dumps(config).encode() + b"\n")
        if proc.wait():
            raise ValueError("Program exited with an error")
    finally:
        signal.alarm(0)
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        for stream in (proc.stdin, proc.stdout):
            if stream:
                stream.close()
    remaining = 16 * 1024 * 1024
    for index, entry in enumerate(work.rglob("*")):
        if index >= 256 or entry.is_symlink():
            raise ValueError("Invalid file tree")
        if entry.is_dir():
            continue
        if not entry.is_file() or entry.stat().st_nlink != 1:
            raise ValueError("Expected regular files")
        remaining -= entry.stat().st_size
        if remaining < 0:
            raise ValueError("Output exceeds 16 MiB")
    return verify.grade(config, work, actions)


def grade_outputs(spec, source):
    from c2e import verify

    signal.signal(signal.SIGALRM, timeout)
    rows = []
    axes = defaultdict(list)
    for item in spec["cases"]:
        config = dict(task=item["task"], params=item["params"])
        try:
            with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
                result = execute(config, source, Path(tmp))
        except Exception as exc:
            result = verify.failed(type(exc).__name__ + ": " + str(exc))
        result.pop("measurements", None)
        rows.append(dict(**item, **result))
        axes[item["axis"]].append(result["score"])
    scores = {name: mean(values) for name, values in axes.items()}
    reward = sum(scores[name] * axis["weight"] for name, axis in spec["rubric"]["axes"].items())
    return dict(score=reward, resolved=all(row["resolved"] for row in rows),
                axes=scores, configurations=rows)


def evaluate(spec, path):
    result = dict(id=spec["id"], track=spec["track"], mode=spec["mode"],
                  family=spec["family"], source_id=spec["source_id"])
    missing = path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1024 * 1024
    source = b"" if missing else path.read_bytes()
    if missing:
        result["reason"] = "Missing, empty or oversized submission"
        if spec["track"] != "pairs":
            failed = dict(resolved=False, score=0, checks={"execution": False})
            return dict(result, source_sha256=sha256(source).hexdigest(), **failed,
                        axes=dict.fromkeys(spec["rubric"]["axes"], 0),
                        configurations=[dict(**item, **failed) for item in spec["cases"]])
    grade = grade_pair if spec["track"] == "pairs" else grade_outputs
    return dict(result, source_sha256=sha256(source).hexdigest(), **grade(spec, source))


def main():
    logs = Path("/logs/verifier")
    logs.mkdir(parents=True, exist_ok=True)
    spec = json.loads((TESTS / "case.json").read_text())
    spec["rubric"] = json.loads((TESTS / "rubric.json").read_text())
    result = evaluate(spec, Path("/app") / spec["submission"])
    (logs / "details.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    (logs / "reward.txt").write_text(str(result["score"]) + "\n")


if __name__ == "__main__":
    main()
