"""Information value in the generated games, independent of sampled submissions."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import chdir
import gzip
import json
from tempfile import TemporaryDirectory

from benchmark.v03.grade import verify
from benchmark.v03.verifier import canonical, digest
from .seeds import PUBLIC, PRIVATE


def inspect_task(folder):
    # Only evaluate authored reference source from an already verified package.
    ns = {"__name__": "reference"}
    source = (folder/"solution/reference.py").read_text()
    exec(compile(source, "reference.py", "exec"), ns)
    cases = json.loads(gzip.decompress((folder/"tests/cases.json.gz").read_bytes()))
    totals = Counter(tasks=1)
    with TemporaryDirectory() as work, chdir(work):
        for case in cases:
            result = ns["solve"](case["input"])
            for k, v in result.items():
                if digest(canonical(v)) != case["expected"][k]:
                    raise ValueError(f"Case mismatch for {folder.name} {k}")
            for i, rows in enumerate(zip(*(result[k] for k in ("blind", "vision", "sound", "joint")))):
                synergy = False
                memory = False
                totals["takes"] += 1
                for j, (b, v, a, both) in enumerate(zip(*rows)):
                    if (b & v) != b or (b & a) != b or ((v | a) & both) != (v | a):
                        raise ValueError("A controller cannot lose options by adding observations")
                    totals["cells"] += 1
                    totals["viable_blind"] += bool(b)
                    totals["viable_vision"] += bool(v)
                    totals["viable_sound"] += bool(a)
                    totals["viable_joint"] += bool(both)
                    if both and not (v or a):
                        totals["joint_only"] += 1
                        synergy = True
                        if case["axis"] in ("boundary", "memory") and i < 4:
                            totals["joint_constructed"] += 1
                        else:
                            totals["joint_random"] += 1
                    if both and not result["static"][3][i][j]:
                        totals["requires_history"] += 1
                        memory = True
                    for m, viable in enumerate((b, v, a, both)):
                        if result["static"][m][i][j] and not viable:
                            raise ValueError("A restricted solution is a feasible strategy")
                totals["joint_takes"] += synergy
                totals["memory_takes"] += memory
    if not totals["joint_only"] or not totals["requires_history"]:
        raise ValueError("Missing separation example")
    return totals


def analyze(private=False):
    root = PRIVATE/"harbor" if private else PUBLIC
    tasks = verify(root)
    with ProcessPoolExecutor(max_workers=3) as pool:
        return sum(pool.map(inspect_task, [root/"tasks"/q["id"] for q in tasks]), Counter())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", action="store_true")
    print(json.dumps(analyze(p.parse_args().private), sort_keys=True, indent=2))
