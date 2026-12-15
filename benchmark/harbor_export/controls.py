"""Run trusted package controls offline, with Docker isolation and no mounted host paths."""
import argparse
import inspect
from pathlib import Path
import subprocess


def run_suite(suite):
    import io
    import json
    from pathlib import Path
    import subprocess
    import sys
    from zipfile import ZipFile

    bundle = ZipFile(io.BytesIO(sys.stdin.buffer.read()))
    queries = [json.loads(line) for line in bundle.read("catalog/queries.jsonl").splitlines()]
    logs = Path("/logs/verifier")
    checked = units = 0
    for q in queries:
        if (q["track"] == "pairs") != (suite == "pairs"):
            continue
        name = q["id"]
        prefix = f"tasks/{name}/"
        submission = Path("/app") / q["submission"]
        tests = Path("/tests")
        solution = Path("/solution")
        for filename in bundle.namelist():
            if filename.startswith(prefix):
                rel = filename.removeprefix(prefix)
                if rel.startswith(("tests/", "solution/")):
                    path = Path("/") / rel
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(bundle.read(filename))

        def verify():
            for file in ("reward.txt", "details.json"):
                (logs / file).unlink(missing_ok=True)
            subprocess.run(["bash", "/tests/test.sh"], check=True)
            details = json.loads((logs / "details.json").read_text())
            assert details["id"] == name
            assert float((logs / "reward.txt").read_text()) == details["score"]
            return details

        submission.write_bytes(b"")
        blank = verify()
        assert blank["score"] == 0 and not blank["resolved"], name
        row_key = "members" if suite == "pairs" else "configurations"
        assert blank[row_key] and all(row["score"] == 0 for row in blank[row_key]), name
        if suite == "pairs":
            submission.write_text('["1//0","k"]')
            invalid = verify()
            assert invalid["score"] == 0 and not invalid["resolved"], name
            submission.write_text('["a","k"]')
            replay = verify()
            assert 0 < replay["score"] < 1 and not replay["resolved"], name
        elif checked == 0:
            submission.write_text("raise SystemExit(1)")
            broken = verify()
            assert broken["score"] == 0 and not broken["resolved"], name
            source = (solution / "main.py").read_text()
            replace = 'c=json.loads(line)'
            frozen = json.dumps(json.loads(bundle.read(prefix + "environment/example.json")))
            submission.write_text(source.replace(replace, f"c=json.loads({frozen!r})"))
            replay = verify()
            assert replay["axes"]["base"] == 1 and 0 < replay["score"] < 1, name
            assert not replay["resolved"], name
        subprocess.run(["bash", "/solution/solve.sh"], check=True)
        for file in solution.iterdir():
            file.unlink()
        solution.rmdir()
        result = verify()
        assert result["score"] == 1 and result["resolved"], (name, str(result)[:800])
        rubric = json.loads((tests / "rubric.json").read_text())
        assert len(blank[row_key]) == rubric["case_count"]
        if suite == "pairs":
            rows = result["members"]
            assert sum(row["passed"] for row in rows) == 1, name
            assert set(rubric["groups"]["pairs"]) <= rows[0]["checks"].keys()
        else:
            rows = result["configurations"]
            keys = {f"{group}.{key}" for group, checks in rubric["groups"].items() for key in checks}
            assert all(set(row["checks"]) == keys and row["resolved"] for row in rows), name
        assert len(rows) == rubric["case_count"]
        checked += 1
        units += len(rows)
        if suite == "outputs" or checked % 36 == 0:
            print(f"{suite} verified {checked} tasks / {units} cases", flush=True)
    assert (checked, units) == ((216, 288) if suite == "pairs" else (18, 716))


def main():
    from .__main__ import ARCHIVE, DEST, archive, build, materialize

    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("outputs", "pairs", "both"), default="both")
    args = parser.parse_args()
    files, _ = build()
    materialize(DEST, files, False, extra=(ARCHIVE.name,))
    archive(files, False)
    for suite, sample in (("pairs", "c2e-bell-*"), ("outputs", "c2e-image-bounce")):
        if args.suite not in ("both", suite):
            continue
        context = next((DEST / "tasks").glob(sample)) / "environment"
        image = subprocess.check_output(["docker", "build", "-q", str(context)], text=True).strip()
        command = inspect.getsource(run_suite) + f"\nrun_suite({suite!r})"
        with ARCHIVE.open("rb") as stream:
            subprocess.run(["docker", "run", "-i", "--rm", "--network", "none", "--memory", "1g",
                            "--pids-limit", "128", image, "python", "-IBc", command],
                           stdin=stream, check=True)


if __name__ == "__main__":
    main()
