"""Run one standalone submission per disposable Linux container. The grader stays outside."""
import base64
import json
import os
from pathlib import Path
import re
import select
import subprocess
import tempfile
import time
import uuid

from .outputs.c2e import verify
from .outputs.c2e.world import World

IMAGE = "toe-worker:v0.2"
LIMIT = 16 * 1024 * 1024
ARTIFACT = re.compile(r"score\.png|sound\.wav|solid\.npy|frames/[0-9]{3}\.png")


def image_id():
    process = subprocess.run(
        ["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"],
        capture_output=True, text=True, timeout=15,
    )
    if process.returncode:
        raise RuntimeError(f"Start Docker and run docker build -t {IMAGE} environment")
    return process.stdout.strip()


def receive(stream, deadline, limit, line=False):
    data = bytearray()
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
            raise TimeoutError("execution deadline exceeded")
        chunk = os.read(stream.fileno(), 65536)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > limit:
            raise ValueError("output too large")
        if line and b"\n" in data:
            if data.count(b"\n") != 1 or not data.endswith(b"\n"):
                raise ValueError("expected one action")
            break
    return bytes(data)


def exchange(process, source, config):
    interactive = config["task"].startswith("control.")
    request = dict(source=source, config=config, interactive=interactive)
    process.stdin.write(json.dumps(request).encode() + b"\n")
    process.stdin.flush()
    deadline = time.monotonic() + 12
    actions = []
    if interactive:
        if receive(process.stdout, deadline, 32, line=True) != b"ready\n":
            raise RuntimeError("worker did not initialize")
        world = World(config)
        for _ in range(world.optimal + 2):
            process.stdin.write(json.dumps(dict(config, obs=world.obs())).encode() + b"\n")
            process.stdin.flush()
            action = receive(process.stdout, deadline, 32, line=True).decode("ascii").strip()
            actions.append(action)
            if world.step(action):
                break
    process.stdin.close()
    raw = receive(process.stdout, deadline, 24 * 1024 * 1024 if not interactive else 32)
    status = process.wait(timeout=2)
    if status in (125, 126, 127):
        raise RuntimeError(f"Docker failed to start worker ({status})")
    if status:
        raise ValueError(f"worker exited with status {status}")
    if interactive and raw.strip():
        raise ValueError("unexpected extra action")
    return {} if interactive else json.loads(raw), actions


def unpack(files, root):
    if not isinstance(files, dict) or len(files) > 75:
        raise ValueError("invalid output manifest")
    remaining = LIMIT
    for name, payload in files.items():
        if not ARTIFACT.fullmatch(name) or not isinstance(payload, str):
            raise ValueError("invalid artifact")
        data = base64.b64decode(payload, validate=True)
        remaining -= len(data)
        if remaining < 0:
            raise ValueError("output exceeds 16 MiB")
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)


def evaluate(source, config, image):
    if not source.strip() or len(source.encode()) > 128 * 1024:
        return verify.failed("empty or oversized source")
    name = "toe-" + uuid.uuid4().hex
    command = [
        "docker", "run", "--rm", "-i", "--name", name, "--pull=never",
        "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--user=65534:65534", "--memory=512m", "--memory-swap=512m",
        "--cpus=1", "--pids-limit=32", "--ulimit", "nofile=128:128",
        "--tmpfs", "/tmp:rw,nosuid,noexec,nodev,size=20m,mode=1777", image,
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        try:
            files, actions = exchange(process, source, config)
            with tempfile.TemporaryDirectory() as root:
                unpack(files, Path(root))
                return verify.grade(config, root, actions)
        except (ValueError, OSError, EOFError, SyntaxError, RecursionError,
                OverflowError, subprocess.TimeoutExpired) as error:
            if process.poll() in (125, 126, 127):
                raise RuntimeError("Docker failed to run worker") from error
            return verify.failed(f"{type(error).__name__}: {error}")
        finally:
            if process.poll() is None:
                process.kill()
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
