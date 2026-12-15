"""The same decoder is used for the visible smoke check and the private verifier."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import wave


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate key")
    return dict(items)


def decode(root, n, keys):
    result = {}
    try:
        record = json.loads((root/"result.json").read_bytes(), object_pairs_hook=unique)
        wanted = set(keys) - {"video", "audio"}
        if isinstance(record, dict) and set(record) == wanted:
            result.update({k: digest(canonical(v)) for k, v in record.items()})
    except (OSError, ValueError, RecursionError):
        pass
    if "audio" in keys:
        try:
            samples = (8000*n+15)//30
            with wave.open(str(root/"mix.wav"), "rb") as w:
                if w.getparams()[:5] == (2, 2, 8000, samples, "NONE"):
                    pcm = w.readframes(samples)
                    if len(pcm) == samples*4:
                        result["audio"] = digest(pcm)
        except (OSError, EOFError, wave.Error, ValueError):
            pass
    if "video" in keys:
        from PIL import Image
        try:
            with Image.open(root/"atlas.png") as im:
                if (im.format == "PNG" and im.mode == "RGB" and im.size == (512, n//8*48)
                        and getattr(im, "n_frames", 1) == 1 and "transparency" not in im.info):
                    result["video"] = digest(im.tobytes())
        except (OSError, ValueError, Image.DecompressionBombError):
            pass
    return result


def execute(source, case):
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        root = Path(folder)
        script = root/"main.py"
        script.write_bytes(source)
        script.chmod(0o444)
        root.chmod(0o711)
        work = root/"work"
        work.mkdir()
        os.chown(work, 65534, 65534)
        proc = subprocess.Popen(
            [sys.executable, "-IB", str(script)], cwd=work, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
            user=65534, group=65534, extra_groups=[], start_new_session=True,
        )
        try:
            proc.communicate(canonical(case["input"])+b"\n", timeout=20)
            if proc.returncode:
                raise ValueError("Program exit")
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        total = 0
        for i, path in enumerate(work.rglob("*")):
            if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1 or i >= 32:
                raise ValueError("Unexpected file tree")
            total += path.stat().st_size
            if total > 16*1024*1024:
                raise ValueError("Output limit")
        return decode(work, len(case["input"]["rows"]), case["expected"])


def main():
    tests = Path(__file__).resolve().parent
    if os.geteuid() != 0:
        raise RuntimeError("Use the isolated verifier container")
    rubric = json.loads((tests/"rubric.json").read_bytes())
    cases = json.loads(gzip.decompress((tests/"cases.json.gz").read_bytes()))
    submission = Path("/app/main.py")
    valid = not submission.is_symlink() and submission.is_file() and 0 < submission.stat().st_size <= 1048576
    source = submission.read_bytes() if valid else b""
    results = []
    for case in cases:
        found = {}
        reason = None
        try:
            if not source.strip():
                raise ValueError("Missing or invalid source")
            found = execute(source, case)
        except subprocess.TimeoutExpired:
            reason = "Timeout"
        except Exception as exc:
            reason = type(exc).__name__ + " " + str(exc)[:80]
        checks = {k: found.get(k) == case["expected"][k] for k in rubric["checks"]}
        results.append(dict(axis=case["axis"], checks=checks, passed=all(checks.values()),
                            score=sum(checks.values())/len(checks), error=reason))
    report = dict(task=rubric["id"], source_sha256=digest(source),
                  score=sum(r["score"] for r in results)/len(results),
                  resolved=all(r["passed"] for r in results), cases=results)
    logs = Path("/logs/verifier")
    (logs/"details.json").write_bytes(canonical(report))
    (logs/"reward.txt").write_text(str(report["score"])+"\n")


if __name__ == "__main__":
    main()
