"""Batch replay with the exact packaged test.sh in a fresh offline Docker container per program."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import subprocess
import tarfile
import uuid

from .build import PUBLIC, PRIVATE, digest


def put(tar, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o755 if name.endswith(".sh") else 0o644
    tar.addfile(info, io.BytesIO(data))


def image(task):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        dockerfile = (task/"environment/Dockerfile").read_text().split("COPY example.json")[0]
        put(tar, "Dockerfile", dockerfile.encode())
        put(tar, "requirements.txt", (task/"environment/requirements.txt").read_bytes())
    return subprocess.check_output(["docker", "build", "-q", "-"], input=buf.getvalue()).decode().strip().splitlines()[-1]


def evaluate(task, source, container):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        put(tar, "app/main.py", source)
        for f in sorted((task/"tests").iterdir()):
            put(tar, "tests/"+f.name, f.read_bytes())
    name = "c3-"+uuid.uuid4().hex
    cmd = ["docker", "run", "--rm", "-i", "--name", name, "--network", "none",
           "--security-opt", "no-new-privileges", "--pids-limit", "128", "--cpus", "1",
           "--memory", "1g", container, "bash", "-ec",
           "tar -xf - -C / && bash /tests/test.sh && cat /logs/verifier/details.json"]
    try:
        raw = subprocess.check_output(cmd, input=buf.getvalue(), timeout=185)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "stop", name], timeout=30)
        raise
    r = json.loads(raw)
    axes = json.loads((task/"tests/rubric.json").read_text())["axes"]
    if (r["source_sha256"] != digest(source) or r["task"] != task.name
            or [c["axis"] for c in r["cases"]] != axes
            or r["resolved"] != all(c["passed"] for c in r["cases"])):
        raise ValueError(f"Inconsistent result for {task.name}")
    return r


def verify(dest):
    manifest = json.loads((dest/"manifest.json").read_text())
    for name, sha in manifest["files"].items():
        path = dest/name
        if path.is_symlink() or digest(path.read_bytes()) != sha:
            raise ValueError(f"Unexpected payload {name}")
    return [json.loads(s) for s in (dest/"catalog/queries.jsonl").read_text().splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true")
    version = parser.add_mutually_exclusive_group()
    version.add_argument("--challenge", action="store_true", help="Use the v0.3.1 challenge")
    version.add_argument("--strategy", action="store_true", help="Use the v0.3.2 strategy games")
    version.add_argument("--fusion", action="store_true", help="Use the v0.4 sensor fusion tasks")
    version.add_argument("--routing", action="store_true", help="Use the v0.4.1 routing and planning tasks")
    version.add_argument("--firmware", action="store_true", help="Use the v0.4 controller synthesis tasks")
    version.add_argument("--channels", action="store_true", help="Use the matched v0.4 evidence tasks")
    parser.add_argument("--control", choices=["oracle", "blank", "frozen"])
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    dest = PRIVATE/"harbor" if args.private else PUBLIC
    if args.challenge:
        from benchmark.v031 import seeds
        dest = seeds.PRIVATE/"harbor" if args.private else seeds.PUBLIC
    if args.strategy:
        from benchmark.v032 import seeds
        dest = seeds.PRIVATE/"harbor" if args.private else seeds.PUBLIC
    if args.fusion:
        from benchmark.v04.catalog import root
        dest = root(args.private)
    if args.routing:
        from benchmark.v041.build import root
        dest = root(args.private)
    if args.firmware or args.channels:
        from benchmark.v04.hardware import location
        dest = location(args.private,args.channels)
    queries = verify(dest)
    if args.only:
        queries = [q for q in queries if q["id"] in args.only]
        if len(queries) != len(set(args.only)):
            parser.error("Unknown task")
    folder = args.run/(args.control or "scores")
    folder.mkdir(parents=True, exist_ok=True)
    container = image(dest/"tasks"/queries[0]["id"])
    signature = digest((dest/"manifest.json").read_bytes())

    def run(q):
        key = q["id"]
        task = dest/"tasks"/key
        if args.control == "blank":
            source = b""
        elif args.control:
            source = (task/"solution/reference.py").read_bytes()
            if args.control == "frozen":
                fixed = b"gain=0, gap=0" if args.strategy or args.fusion or args.routing else b"gain=4, gap=2"
                source = source.replace(b"solve(json.load(sys.stdin))",
                                       b"solve(dict(json.load(sys.stdin), "+fixed+b"))")
                if args.firmware or args.channels:
                    source = b"def tick(v,w,s):\n    return 0\n"
        else:
            source = (args.run/"submissions"/(key+".py")).read_bytes()
        output = folder/(key+".json")
        if output.exists():
            result = json.loads(output.read_text())
            if (result["manifest"] != signature or result["source_sha256"] != digest(source)
                    or result["task"] != key):
                raise ValueError(f"Stale result {output}")
        else:
            result = dict(evaluate(task, source, container), manifest=signature, image=container)
            output.write_text(json.dumps(result, indent=2)+"\n")
        print(key, result["resolved"], round(result["score"], 4),
              [r["axis"] for r in result["cases"] if not r["passed"]], flush=True)
        return result

    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(run, queries))
    print(sum(r["resolved"] for r in results), "/", len(results))
    if args.control == "oracle" and not all(r["resolved"] for r in results):
        raise SystemExit("Reference failure")
    if args.control == "blank" and any(r["score"] for r in results):
        raise SystemExit("Blank submission received credit")
    if args.control == "frozen" and (args.firmware or args.channels):
        if any(r["resolved"] for r in results):
            raise SystemExit("Constant controller received full credit")
    elif args.control == "frozen" and not all(0 < r["score"] < 1 and r["cases"][0]["passed"]
                                             and not r["resolved"] for r in results):
        raise SystemExit("Edit-insensitive control was not detected")


if __name__ == "__main__":
    main()
