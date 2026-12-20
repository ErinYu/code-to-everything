"""Interactive Python actions. No host mounts, model credentials or private tests."""

import base64
import json
import re
import subprocess
import uuid
from pathlib import Path

from benchmark.v03.grade import image

from . import lab
from .build import ROOT

PUBLIC = ("lab.py", "mode.json", "labels.json", "sound.wav", "camera.png")
OUTPUT = "program.json"
MAX_BYTES = 2_000_000

# The tool sees only an expendable filesystem. Recreate that workspace for
# every action. Files returned by this wrapper are opaque bytes on the host.
WRAPPER = r"""
import base64,json,subprocess,sys,os,resource,stat
from pathlib import Path
os.chdir("/tmp")
job=json.load(sys.stdin)
for k,v in job["files"].items():
    Path(k).write_bytes(base64.b64decode(v))
script=job["script"]
Path(script).write_text(job["code"])
resource.setrlimit(resource.RLIMIT_FSIZE,(8000000,8000000))
with open(".log","wb") as f:
    rc=subprocess.run([sys.executable,"-B",script],stdin=subprocess.DEVNULL,stdout=f,stderr=f).returncode
def readfile(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            return b""
        return f.read(limit)
try:
    text=readfile(".log",48000).decode(errors="replace")
except Exception:
    text=""
files={}
left=2000000
for p in sorted(Path(".").iterdir(),key=lambda p:(p.name!="program.json",p.name)):
    if p.name.startswith(".") or p.name in job["fixed"] or left<=0:continue
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>left: continue
        b=readfile(p,left)
        files[p.name]=base64.b64encode(b).decode()
        left-=len(b)
    except OSError:pass
print(json.dumps(dict(files=files,log=text,exit=rc)))
"""


def tool_image():
    import tempfile

    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        env = root / "environment"
        env.mkdir()
        (env / "requirements.txt").write_bytes((ROOT / "environment/requirements.txt").read_bytes())
        base = (ROOT / "environment/Dockerfile").read_text().split("COPY worker.py")[0]
        (env / "Dockerfile").write_text(base)
        return image(root)


def execute(container, env, cache, code, turn, seconds=900, *, record_timeout=False):
    fixed = {name: (env / name).read_bytes() for name in PUBLIC}
    files = {k: base64.b64encode(b).decode() for k, b in {**cache, **fixed}.items()}
    req = dict(files=files, fixed=list(fixed), code=code, script=f"turn{turn}.py")
    name = "c2e5-" + uuid.uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "-i",
        "--network",
        "none",
        "--read-only",
        "--user",
        "65534:65534",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        "64",
        "--cpus",
        "1",
        "--memory",
        "1g",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m",
        container,
        "python",
        "-IB",
        "-c",
        WRAPPER,
    ]
    try:
        proc = subprocess.run(
            cmd, input=json.dumps(req).encode(), capture_output=True, timeout=seconds
        )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)
        if not record_timeout:
            raise
        changed = dict(cache)
        fit = False
        verdict = f"Timed out after {seconds}s watchdog."
        if OUTPUT in changed:
            try:
                check = lab.check(json.loads(changed[OUTPUT]), env)
                verdict = f"Timed out after {seconds}s watchdog. Prior columns: {check}"
                fit = not any(check.values())
            except (ValueError, TypeError, RecursionError, IndexError, OverflowError) as e:
                verdict = f"Timed out after {seconds}s watchdog. Prior program.json invalid: {str(e)[:150]}"
        return changed, dict(
            stdout="",
            exit=124,
            calibration=verdict,
            fit=fit,
            timed_out=True,
            watchdog_seconds=seconds,
        )
    if proc.returncode:
        raise RuntimeError("Tool infrastructure failure " + str(proc.returncode))
    res = json.loads(proc.stdout)
    if type(res["exit"]) is not int or type(res["log"]) is not str:
        raise ValueError("Corrupt tool report")
    changed = {
        k: base64.b64decode(v, validate=True)
        for k, v in res["files"].items()
        if re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,100}", k) and k not in PUBLIC
    }
    if sum(map(len, changed.values())) > MAX_BYTES:
        raise ValueError("Excessive tool output")
    output = res["log"]
    if len(output) > 6200:
        output = output[:2300] + "\n[excerpt]\n" + output[-3900:]
    fit = False
    verdict = "No program.json yet."
    if OUTPUT in changed:
        try:
            check = lab.check(json.loads(changed[OUTPUT]), env)
            verdict = "Inconsistent columns: " + str(check)
            fit = not any(check.values())
        except (ValueError, TypeError, RecursionError, IndexError, OverflowError) as e:
            verdict = "Invalid program.json: " + str(e)[:200]
    return changed, dict(stdout=output, exit=res["exit"], calibration=verdict, fit=fit)
