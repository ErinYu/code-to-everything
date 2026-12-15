"""Transport for a single program in a disposable container."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

request = json.loads(sys.stdin.buffer.readline())
program = Path("/tmp/main.py")
program.write_text(request["source"])
workspace = Path("/tmp/work")
workspace.mkdir()
os.chdir(workspace)
command = [sys.executable, "-IBu", str(program)]
if request["interactive"]:
    print("ready", flush=True)
    os.execv(sys.executable, command)

completed = subprocess.run(
    command,
    input=json.dumps(request["config"]).encode() + b"\n",
    stdout=subprocess.DEVNULL,
    timeout=12,
)
if completed.returncode:
    sys.exit(1)

limit = 16 * 1024 * 1024
files = {}
for index, entry in enumerate(workspace.rglob("*")):
    if index >= 256 or entry.is_symlink():
        sys.exit(2)
    if entry.is_dir():
        continue
    if not entry.is_file() or entry.stat().st_nlink != 1:
        sys.exit(2)
    limit -= entry.stat().st_size
    if limit < 0:
        sys.exit(2)
    name = entry.relative_to(workspace).as_posix()
    if name in ("score.png", "sound.wav", "solid.npy") or name.startswith("frames/") and name.endswith(".png"):
        files[name] = base64.b64encode(entry.read_bytes()).decode("ascii")
print(json.dumps(files))
