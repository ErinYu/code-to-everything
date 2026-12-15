"""Build and audit TOE v0.2 public development inputs using only the stdlib."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from benchmark.outputs.c2e import tasks
from benchmark.pairs import paired

VERSION = "v0.2"
ROOT = Path(__file__).resolve().parents[1] / "data" / VERSION
OUTPUTS = "outputs/prompts.jsonl"
GRID = "outputs/configs.jsonl"
SUITES = {"outputs": OUTPUTS, **{mode: f"pairs/{mode}.jsonl" for mode in paired.MODES}}
PROMPT_SHA256 = {
    OUTPUTS: "49c4459561b1c064c9477d7d2fb855e9d7645f33acd3998ca6f20d8df97ed0a9",
    "pairs/base.jsonl": "2465fee60844aa8b05308555f7c1b2ffbe708faf212a7f52c4057bc31d6a467a",
    "pairs/placebo.jsonl": "5cb05c7cfc0508f38032466f4a597bf524c5052a82fe886be684e621f6f887df",
    "pairs/diagnostic.jsonl": "a42035be4f613df2c08c9096d36e496a56a8cd7c164f7f2d5a4d04e68d1def1a",
    "pairs/stated.jsonl": "38fe2b996914c1a1932f39978404191b55536cc622c4ed5118a0e2a8d512d501",
}


def verify_prompt_file(name, data):
    if sha256(data).hexdigest() != PROMPT_SHA256[name]:
        raise ValueError(f"{name} differs from the original {VERSION} prompts")


def read_prompts(suite: str):
    """Yield runner records. Send only prompt to the model, keeping id locally."""
    if suite not in SUITES:
        raise ValueError(f"Unknown prompt suite: {suite!r}")
    name = SUITES[suite]
    data = (ROOT / name).read_bytes()
    verify_prompt_file(name, data)
    for line in data.splitlines():
        row = json.loads(line)
        yield {"id": row["id"], "prompt": row["prompt"]}


def configurations():
    for task in tasks.TASKS:
        domain = tasks.PARAMS[task.split(".")[1]]
        first, second = domain.values()
        for index, values in enumerate(product(first, second)):
            axis = ("A" if values[0] != first[0] else "") + ("B" if values[1] != second[0] else "")
            yield {
                "id": f"{task}:{index}",
                "task": task,
                "params": dict(zip(domain, values)),
                "axis": axis or "base",
            }


def split_index(prompts):
    """Keep each mechanism together across tracks, evidence modes and suites."""
    groups = {}
    for row in prompts["outputs"]:
        track, family = row["id"].split(".")
        if (track, family) != (row["track"], row["family"]):
            raise ValueError(f"Inconsistent output family: {row['id']}")
        groups.setdefault(family, {}).setdefault("outputs", []).append(row["id"])

    for mode in paired.MODES:
        for case in paired.instances():
            group = groups.setdefault(case[0], {}).setdefault(mode, set())
            for rule in (0, 1):
                group.add(paired.hid(paired.prompt(case, rule, mode)))

    for suite, rows in prompts.items():
        assigned = []
        for group in groups.values():
            if suite in group:
                group[suite] = sorted(group[suite])
                assigned.extend(group[suite])
        ids = {row["id"] for row in rows}
        if len(ids) != len(rows) or len(assigned) != len(ids) or set(assigned) != ids:
            raise ValueError(f"Missing, duplicate or cross-family IDs in {suite}")
    return {"public_dev": groups}


def formatted(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()


def inputs():
    prompts = {"outputs": tasks.records(), **{mode: paired.records(mode) for mode in paired.MODES}}
    grid = list(configurations())
    axes = Counter(row["axis"] for row in grid)
    if axes != {"base": 18, "A": 86, "B": 104, "AB": 508}:
        raise ValueError("Unexpected output axis counts")
    keys = {(row["task"], tuple(row["params"].items())) for row in grid}
    tasks_in_grid = {row["task"] for row in grid}
    if len(keys) != 716 or tasks_in_grid != {item["id"] for item in prompts["outputs"]}:
        raise ValueError("Incomplete or duplicate output configurations")

    if set(SUITES.values()) != set(PROMPT_SHA256):
        raise ValueError("Unexpected prompt suites")
    files = {"splits.json": formatted(split_index(prompts))}
    for suite, rows in prompts.items():
        name = SUITES[suite]
        files[name] = "".join(
            json.dumps(row, ensure_ascii=suite != "outputs") + "\n" for row in rows
        ).encode()
        verify_prompt_file(name, files[name])
    files[GRID] = "".join(json.dumps(row) + "\n" for row in grid).encode()
    manifest = {
        "version": VERSION,
        "split": "public_dev",
        "axis_counts": axes,
        "files": {},
    }
    for name, data in files.items():
        metadata = {"sha256": sha256(data).hexdigest()}
        if name.endswith(".jsonl"):
            metadata["rows"] = data.count(b"\n")
        manifest["files"][name] = metadata
    files["manifest.json"] = formatted(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args()
    try:
        files = inputs()
        if ROOT.is_symlink() or ROOT.parent.is_symlink():
            raise ValueError("Expected a local data directory")
        for path in ROOT.rglob("*"):
            name = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or (path.is_file() and name not in files):
                raise ValueError(f"Unexpected file in public data: {path}")
        if args.command == "build":
            for name, data in files.items():
                path = ROOT / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        for name, data in files.items():
            if (ROOT / name).read_bytes() != data:
                raise ValueError(f"Unexpected content in {name}")
        if args.command == "check":
            if not __debug__:
                raise ValueError("Run without -O so paired.tests() assertions are enabled")
            paired.tests()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{VERSION} public development inputs verified")


if __name__ == "__main__":
    main()
