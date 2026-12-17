"""Evaluator-only counterfactual. Substitute the reference routing literal and nothing else."""
import argparse
import ast
from pathlib import Path
import json
from benchmark.v03.report import summarize
from .patch import read_patch
from .seeds import PRIVATE, PUBLIC


def replace(source, target):
    if read_patch(source) is None:
        raise ValueError("No complete literal permutation to replace")
    lines = source.splitlines(keepends=True)
    for stmt in ast.parse(source).body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            lhs = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            if any(isinstance(t, ast.Name) and t.id == "PATCH" for t in lhs):
                node = stmt.value
                start = sum(map(len, lines[:node.lineno-1]))+node.col_offset
                end = sum(map(len, lines[:node.end_lineno-1]))+node.end_col_offset
                new = source[:start]+str(target).encode("ascii")+source[end:]
                if read_patch(new) != target:
                    raise ValueError("Could not validate replacement")
                return new
    raise ValueError("Missing PATCH")


def prepare(run, out, private):
    if out.exists():
        raise ValueError("Use a fresh diagnostic directory")
    report = summarize(run, private, strategy=True)
    root = PRIVATE/"harbor" if private else PUBLIC
    (out/"submissions").mkdir(parents=True)
    status = {}
    for path in sorted((run/"submissions").glob("*.py")):
        target = read_patch((root/"tasks"/path.stem/"solution/reference.py").read_bytes())
        if target is None:
            raise ValueError("Malformed reference")
        original = path.read_bytes()
        patch = read_patch(original)
        if patch is None:
            status[path.stem] = "ineligible"
        elif patch == target:
            status[path.stem] = "correct"
        else:
            status[path.stem] = "replaced"
            original = replace(original, target)
        (out/"submissions"/path.name).write_bytes(original)
    note = dict(diagnostic_only=True, original_manifest=report["manifest"], status=status)
    (out/"intervention.json").write_text(json.dumps(note, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", action="store_true")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    prepare(args.run, args.out, args.private)
