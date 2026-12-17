"""Case construction and independent composition of the expected signal paths."""

from random import Random

import numpy as np

from .contract import AXES
from .evidence import columns, compound
from .judge import digest, playback


def run(rack, word, tape):
    # Evaluate the composed connection directly, independently of lab.apply.
    out = np.empty_like(tape)
    for j, (i, a, b, *levels) in enumerate(compound(rack, word)):
        table = np.array(levels)
        for tick in range(11):
            out[:, j, tick] = table[tape[:, i, (a * tick + b) % 11]]
    return out


def cases(rack, key):
    rng = Random(key)
    base = np.array(rng.choices(range(5), k=64 * 11 * 4)).reshape(4, 64, 11)
    for n, axis in enumerate(AXES):
        if n < 3:
            tape = columns(key + axis)
            route = "ABC"[n]
        elif axis == "extension":
            tape = columns(key + axis)
            route = "D" if "D" in rack else "CBA"
        elif n < 6:
            tape = base.copy()
            if axis in ("camera", "both"):
                tape[:, :48, :] = (tape[:, :48, :] + 2) % 5
            if axis in ("stereo", "both"):
                tape[:, 48:, :] = (tape[:, 48:, :] + 3) % 5
            route = "ACBBCAB" if "D" not in rack else "ACDBBCADB"
        else:
            route = "".join(rng.choices(sorted(rack), k=8 + n))
            tape = np.array(rng.choices(range(5), k=64 * 11 * 6)).reshape(6, 64, 11)
            if axis == "echo":
                tape[1:] = 0
        ret = "".join(rng.choices(sorted(rack), k=7))
        out = run(rack, route, tape)
        state = (
            tape + out[np.arange(len(out)) - 1][:, np.arange(64) - 17][:, :, np.arange(11) - 2]
        ) % 5
        expected = dict(
            pixels=digest((out[:, :48].swapaxes(1, 2) * 40 + 40).astype("u1").tobytes()),
            pcm=digest((out[:, 48:].swapaxes(1, 2) * 4000 - 8000).astype("<i2").tobytes()),
            feedback=digest(run(rack, ret, state).astype("u1").tobytes()),
        )
        case = {
            "axis": axis,
            "input": tape.tolist(),
            "route": route,
            "return": ret,
            "expected": expected,
        }
        if expected != playback(rack, case):
            raise ValueError("Independent renderer disagrees")
        yield case
