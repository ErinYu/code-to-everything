"""Deterministic paired edits. The mechanism file is the unit of split assignment."""
import json
import random
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from .contracts import COMMON, JOBS, DENSE_STUDIO

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "runs/v03-private"
AXES = ("base", "A", "B", "AB", "stress", "boundary")
LENGTHS = {"replay": (256, 768, 32), "cut": (768, 18000, 40), "studio": (64, 192, 24)}


def digest(b):
    return sha256(b).hexdigest()


def mechanism(path):
    namespace = {}
    text = path.read_text()
    exec(compile(text, str(path), "exec"), namespace)
    code = text[text.index("def trace("):]
    return SimpleNamespace(key=path.stem, title=namespace["TITLE"], spec=namespace["SPEC"],
                           trace=namespace["trace"], code=code)


def families(private=False):
    directory = PRIVATE / "sources" if private else HERE / "mechanisms"
    if directory.is_symlink():
        raise ValueError("Unexpected symlink")
    return [mechanism(p) for p in sorted(directory.glob("[a-z]*.py"))]


def panel_input(seed, role, variant, tier, *, include_map=False):
    if variant in ("boundary", "sample"):
        return (None, []) if include_map else None
    rng = random.Random(digest(f"{seed}|{role}|{variant}|patch".encode()))
    p, d, count = (2, 21, 760) if role == "cut" else (3, 9, 1200)
    errors = 0
    if variant == "stress":
        errors = 1 if tier=="dense" else 6
        if errors == 6:
            p, d, count = 2, 21, 38
    size = p**d
    # Elementary row operations preserve invertibility over the chosen field.
    matrix = [[int(i==j) for j in range(d)] for i in range(d)]
    for _ in range(20*d):
        i,j = rng.sample(range(d), 2)
        matrix[i] = [(a+b) % p for a,b in zip(matrix[i], matrix[j])]
    bias = [rng.randrange(p) for _ in range(d)]
    powers = [p**i for i in range(d)]

    def address(x):
        digits = [x//v % p for v in powers]
        return sum(m*((b+sum(a*c for a,c in zip(row, digits))) % p)
                   for m,b,row in zip(powers,bias,matrix))

    markers = rng.sample(range(size), count)
    readings = list(map(address, markers))
    excluded = set(readings)
    for i in range(errors):
        replacement = rng.randrange(size)
        while replacement in excluded:
            replacement = rng.randrange(size)
        excluded.add(replacement)
        readings[i] = replacement
    rng.shuffle(readings)
    rng.shuffle(markers)
    check = digest(",".join(str(address(x)) for x in [0]+powers).encode())
    panel = dict(markers=markers, readings=readings, check=check, errors=errors, radix=p, width=d)
    if include_map:
        return panel, [address(i) for i in [0]+powers]
    return panel


def instance(seed, role, axis, tier="sparse"):
    length = LENGTHS[role]
    variant = axis if axis in ("stress", "boundary", "sample") else "paired"
    n = {"paired": length[0], "stress": length[1], "boundary": length[2], "sample": 8}[variant]
    rng = random.Random(digest(f"{seed}|{role}|{variant}".encode()))
    gain, gap = {"paired": (7 if "A" in axis else 4, 5 if "B" in axis else 2),
                 "stress": (6, 4), "boundary": (8, 3), "sample": (5, 2)}[variant]
    rows = []
    for t in range(n):
        x = [rng.randrange(16) for _ in range(4)]
        if t%37 < 8:
            x = [rng.randrange(4) for _ in range(4)]
            x[(t//37)%4] = 15
        if t%41 in (21, 22, 23):
            x = [0]*4
        if variant == "boundary" and t%4 < 2:
            x = [0 if t%4 == 0 else 15]*4
        if variant == "sample" and t>=3:
            x = [rng.randrange(16) for _ in range(4)]
        rows.append(x)
    data = dict(gain=gain, gap=gap, rows=rows)
    if role == "replay":
        edits = [[0, 0, 0], [0, 0, 0], [n-1, 3, 15], [0, 0, rows[0][0]]]
        edits.extend([rng.randrange(n), rng.randrange(4), rng.randrange(16)]
                     for _ in range({"paired": 16, "stress": 36, "boundary": 4, "sample": 0}[variant]))
        data["edits"] = edits
    else:
        data["panel"] = panel_input(seed, role, variant, tier)
        data["cost"] = [[rng.randrange(16) for _ in range(4)] for _ in range(4)]
        if variant == "boundary":
            data["cost"] = [[0]*4 for _ in range(4)]
        if role == "cut":
            windows = [[0, n], [0, 1], [n-1, n], [1, n-1]]
            for _ in range(2*n-len(windows)):
                a, b = sorted(rng.sample(range(n+1), 2))
                windows.append([a,b])
            data["windows"] = windows
        if role == "studio":
            light, voice = {"sample": (26, 6), "boundary": (42, 12),
                            "paired": (142, 47), "stress": (620, 164)}[variant]
            profiles = [[0, voice, 1], [light, 0, 2], [light, voice, 1], [light//2, voice//2, 2]]
            if variant != "sample":
                profiles += [[light, voice, k] for k in (2, 3, 4, 17, 128, 32767)]
                profiles += [[rng.randint(0, light), rng.randint(0, voice),
                              rng.choice([1, 2, 3, 10, 100, 1000, 32767])] for _ in range(54)]
            data.update(light=light, voice=voice, profiles=profiles)
    return data


def catalog(private=False):
    groups = families(private)
    seeds = {f.key:digest(("c2e-v03|" + f.key).encode())[:16] for f in groups}
    dense = set(sorted(seeds.values())[::4])
    for family in groups:
        seed = seeds[family.key]
        for role, contract in JOBS.items():
            tier = "bypass" if role=="replay" else "sparse"
            if role == "studio" and seed in dense:
                tier, contract = "dense", DENSE_STUDIO
            sample = instance(seed, role, "sample")
            events = family.trace(sample["rows"], sample["gain"], sample["gap"])
            instruction = (f"# {family.title} / {role}\n\n{COMMON}\n{family.spec}\n\n{contract}\n\n"
                           "Small input (also in /app/example.json)\n\n    " + json.dumps(sample)
                           + "\n\nOriginal cues before selection or corrections for this example\n\n    "
                           + json.dumps(events) + "\n\nIn the task container, try "
                           "`python -I /app/main.py < /app/example.json && python -I /app/smoke.py`.\n")
            yield family, dict(id=f"c3-{family.key}-{role}", family=family.key, seed=seed,
                               role=role, tier=tier, instruction=instruction)
