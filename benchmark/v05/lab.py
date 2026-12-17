"""Public media reader, patch interpreter and calibration checker. Python 3.11."""

import json
import wave
from pathlib import Path

import numpy as np
from PIL import Image

PORTS, TICKS, LEVELS = 64, 11, 5


def load(folder="."):
    """Return an ordered dict of cue arrays shaped (trials,64,11). -1 is a dropped channel."""
    folder = Path(folder)
    labels = json.loads((folder / "labels.json").read_bytes())
    rgb = np.asarray(Image.open(folder / "camera.png"), dtype=int).reshape(
        len(labels), -1, TICKS, 48
    )
    with wave.open(str(folder / "sound.wav"), "rb") as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(int)
    pcm = audio.reshape(len(labels), -1, TICKS, 16)
    data = np.concatenate((rgb // 40 - 1, pcm // 4000 + 2), axis=-1).transpose(0, 1, 3, 2)
    return dict(zip(labels, data))


def validate(program):
    if type(program) is not dict or set(program) not in (set("ABC"), set("ABCD")):
        raise ValueError("Expected a JSON object with all named boards")
    for name, rows in program.items():
        if type(rows) is not list or len(rows) != PORTS:
            raise ValueError(f"{name} needs {PORTS} rows")
        for row in rows:
            if type(row) is not list or len(row) != 8 or any(type(n) is not int for n in row):
                raise ValueError("Each row needs eight integers")
            i, a, b, *lut = row
            if not (1 <= a < TICKS and 0 <= b < TICKS and sorted(lut) == list(range(LEVELS))):
                raise ValueError(f"Invalid clock or table on {name}")
        if sorted(row[0] for row in rows) != list(range(PORTS)):
            raise ValueError(f"{name} input ports must form a permutation")


def apply(program, route, data):
    """Route left to right, without modifying the input."""
    for name in route:
        board = np.asarray(program[name])
        index = board[:, 0, None]
        clock = (board[:, 1, None] * np.arange(TICKS) + board[:, 2, None]) % TICKS
        selected = data[:, index, clock]
        data = board[np.arange(PORTS)[:, None], 3 + selected]
    return data


def check(program, folder="."):
    """Number of output pin/tick columns violating the stated error allowance."""
    validate(program)
    data = load(folder)
    meta = json.loads((Path(folder) / "mode.json").read_bytes())
    return calibrate(program, data, meta)


def pool_key(trial):
    def rename(z):
        # Replace levels by the order of their first appearances.
        first = np.where(
            z.ravel()[None, :] == np.arange(LEVELS)[:, None], np.arange(z.size), z.size
        ).min(axis=1)
        return first.argsort().argsort()[z].astype("uint8").tobytes()

    return min(rename(np.roll(trial, k, axis=1)) for k in range(TICKS))


def compare_takes(before, after):
    """Find all common affine clocks and level tables explaining a take."""
    clocks = np.array(
        [(a * np.arange(TICKS) + b) % TICKS for a in range(1, TICKS) for b in range(TICKS)]
    )
    # Read a putative table at one occurrence per level of the recorded take.
    flat = after.ravel()
    indices = flat == np.arange(LEVELS)[:, None]
    if not indices.any(axis=1).all():
        return
    p, t = divmod(indices.argmax(axis=1), TICKS)
    tables = before[p, clocks[:, t]]
    for clock, inv in zip(clocks, tables):
        if len(set(inv)) == LEVELS and np.array_equal(inv[after], before[:, clock]):
            yield clock, inv.argsort()


def check_pairs(produced, observed, transforms=None):
    # All full takes in the released tasks have a unique match.
    def key(row):
        return tuple(sorted(np.bincount(row.ravel(), minlength=LEVELS)))

    pool = {}
    for i, row in enumerate(np.concatenate([track[1:] for track in observed])):
        pool.setdefault(key(row), []).append((i, row))
    used = set()
    for x, y in zip(produced, observed):
        for k, true in enumerate(x):
            choices = pool.get(key(true), []) if k else [(-1, y[0])]
            matches = [
                (i, t, palette) for i, take in choices for t, palette in compare_takes(true, take)
            ]
            if len(matches) != 1:
                return False
            i, t, palette = matches[0]
            if transforms is not None:
                transforms.append((tuple(t), tuple(palette)))
            if k:
                if i in used:
                    return False
                used.add(i)
            if k % 2 == 0:
                time, levels = t.argsort(), palette.argsort()
            elif not (np.array_equal(time, t) and np.array_equal(levels, palette)):
                return False
    return True


def calibrate(program, data, meta):
    if set(program) != set(meta.get("boards", "ABC")):
        raise ValueError("Unexpected board list")
    tolerance = meta["errors"]
    result = {}
    produced, observed = [], []
    for route, obs in data.items():
        if not route.isupper():
            continue
        expected = apply(program, route, data["input"])
        if meta.get("paired"):
            produced.append(expected)
            observed.append(obs)
            continue
        if meta.get("pool"):
            produced.extend(map(pool_key, expected[1:]))
            observed.extend(map(pool_key, obs[1:]))
            result[route] = int((expected[0] != obs[0]).sum())
            continue
        if meta.get("loose"):

            def loops(z):
                return sorted(
                    min(np.roll(trial, k, axis=1).tobytes() for k in range(TICKS))
                    for trial in z[1:]
                )

            result[route] = int((expected[0] != obs[0]).sum()) + int(loops(expected) != loops(obs))
            continue
        diff = (expected != obs) & (obs >= 0)
        result[route] = int((diff.sum(axis=0) > tolerance).sum())
    if meta.get("split"):
        maps = []
        for section in (slice(48), slice(48, None)):
            mapping = []
            ok = check_pairs(
                [r[:, section] for r in produced], [r[:, section] for r in observed], mapping
            )
            maps.append(mapping if ok else None)
        result["pairs"] = int(maps[0] is None or maps[0] != maps[1])
    elif meta.get("paired"):
        result["pairs"] = int(not check_pairs(produced, observed))
    elif meta.get("pool"):
        result["pool"] = int(sorted(produced) != sorted(observed))
    if "mixed" in meta:
        wanted = np.stack([apply(program, r, data["input"]) for r in meta["mixed"]])
        if "agree" in data:
            hit = (wanted == data["band0"]) | (wanted == data["band1"])
            same = hit.all(axis=0) | (~hit).all(axis=0)
            bad = (same != data["agree"]) & ((data["extra"] == 0) | (data["agree"] == 1))
        else:
            taps = np.stack([v for k, v in data.items() if k.startswith("tap")])
            bad = np.logical_or.reduce(
                [(taps == k).sum(axis=0) < (wanted == k).sum(axis=0) for k in range(5)]
            )
        if meta.get("split"):
            result["mixed"] = int((bad.any(axis=2).sum(axis=0) > 1).sum())
        else:
            result["mixed"] = int(bad.any(axis=0).sum())
    return result


if __name__ == "__main__":
    print(check(json.loads(Path("program.json").read_bytes())))
