"""Synthetic independent rack boards and binary-media calibration sessions."""

import io
import json
import wave
from itertools import combinations
from random import Random

import numpy as np
from PIL import Image

from .contract import FAMILIES, PROMPT, REPATCH, names
from .lab import LEVELS, PORTS, TICKS, apply


def board(rng):
    return [
        [i, rng.randrange(1, TICKS), rng.randrange(TICKS), *rng.sample(range(5), 5)]
        for i in rng.sample(range(PORTS), PORTS)
    ]


def repatch(seed, family):
    rng = Random(seed + "/reference")
    n, m = REPATCH.get(family, (0, 0))
    swaps = [(rng.randrange(2), rng.choice([True, False])) for _ in range(n)]
    return swaps, rng.choices([0, 1], k=m)


def routes(seed, family):
    """Every substitution can be undone by composing with an inverse on the same side."""
    rng = Random(seed + "/schedule")
    _, kind, depth, _ = FAMILIES[family]
    keys = names(family)
    macros = rng.sample(list(keys), len(keys))
    edits = []
    for _ in range(depth):
        pairs = [
            (i, j)
            for i in range(len(keys))
            for j in range(len(keys))
            if i != j and len(macros[i]) + len(macros[j]) <= 24
        ]
        if not pairs:
            break
        i, j = rng.choice(pairs)
        left = rng.choice([True, False])
        macros[i] = macros[j] + macros[i] if left else macros[i] + macros[j]
        edits.append([i, j, left])
    a, b, c = macros[:3]
    if kind == "anchor":
        paths = [a + b, b + c, a + b + c]
    elif kind == "recorder":
        d = macros[3]
        refs = [a + b, a + c]
        swaps, prefix = repatch(seed, family)
        for i, left in swaps:
            refs[i] = refs[1 - i] + refs[i] if left else refs[i] + refs[1 - i]
        p, q = b + a, c + a
        lead = "".join([p, q][i] for i in prefix)
        paths = [*refs, lead + p + d, lead + q + d, lead + p + q + d]
    else:
        paths = [a + b, a + c, b + a, c + a]
    return paths, edits


def compound(program, route):
    """Compute pullback rows by composing lookup tables and clocks."""
    total = [[i, 1, 0, *range(5)] for i in range(PORTS)]
    for letter in route:
        result = []
        for j, a, b, *table in program[letter]:
            i, c, d, *before = total[j]
            result.append([i, a * c % TICKS, (c * b + d) % TICKS, *[table[k] for k in before]])
        total = result
    return total


def pack(arrays):
    data = np.stack(list(arrays.values())).transpose(0, 1, 3, 2)
    img = io.BytesIO()
    rgb = ((data[:, :, :, :48] + 1) * 40).astype("uint8").reshape(-1, 4, 3)
    Image.fromarray(rgb).save(img, "PNG")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((2, 2, 8000, 0, "NONE", ""))
        w.writeframes(((data[:, :, :, 48:] - 2) * 4000).astype("<i2").tobytes())
    return {
        "camera.png": img.getvalue(),
        "sound.wav": buf.getvalue(),
        "labels.json": json.dumps(list(arrays)).encode(),
    }


def columns(seed):
    # A re-labelling preserves the equality relation between trials. Changing one
    # symbol of a balanced column can change at most seven pairwise equalities.
    # Two different columns whose relations differ in >14 places cannot explain
    # the same observation, even allowing one corrupted symbol for each.
    rng = Random(seed + "/slates")
    sigs = []
    result = []
    while len(result) < PORTS * TICKS:
        seq = rng.sample(list(range(LEVELS)) * 4, 20)
        bits = sum(1 << k for k, (a, b) in enumerate(combinations(seq, 2)) if a == b)
        if all((bits ^ s).bit_count() > 14 for s in sigs):
            result.append(seq)
            sigs.append(bits)
    return np.array(result).T.reshape(20, PORTS, TICKS)


def captures(seed, family, program, paths):
    if FAMILIES[family][1] in ("crosstalk", "recorder"):
        from .crosstalk import record

        return record(seed, family, program, paths)
    rng = Random(seed + "/damage")
    _, _, _, errors = FAMILIES[family]
    data = {"input": columns(seed)}
    for k, route in enumerate(paths):
        y = apply(program, route, data["input"])
        if errors:
            i, j = np.indices((PORTS, TICKS))
            trial = np.array(rng.choices(range(20), k=i.size)).reshape(i.shape)
            offset = np.array(rng.choices(range(1, 5), k=i.size)).reshape(i.shape)
            y[trial, i, j] = (y[trial, i, j] + offset) % 5
        if family in ("mesh", "vault") and k >= 2:
            lost = 6 if family == "mesh" else 11
            y[:, rng.sample(range(PORTS), lost), :] = -1
        data[route] = y
    return data


def render_prompt(family, paths):
    title, _, _, noise = FAMILIES[family]
    if FAMILIES[family][1] in ("crosstalk", "recorder"):
        from .crosstalk import CONSENSUS, MIX, SPILL

        k = MIX[family]
        info = f"""The two named keys are clean reference routes. Two more routes, {paths[2]}
and {paths[3]}, were recorded together on a shared return bus. Each observed
trial, port and tick has {k} simultaneous levels stored as tap0 through tap{k - 1}
in ascending order. This is an unordered multiset at EACH individual sample.
The two desired levels are always present, counting duplicates. The other
{k - 2} levels are interference. Labels do not persist between samples. There
is no level corruption, arithmetic mixing or erasure.

At every output port each interfering signal also comes from a single input
port through its own fixed clock and table of the same form as one board row.
For that output, all {k} signals use distinct original input ports. This is
guaranteed for the two desired compound routes as well. There is no global
wiring constraint on interference. Do not submit interference channels.
Each original input port/tick column has 20 trials per level."""
        template = PROMPT.replace("(20,64,11)", "(100,64,11)")
        if len(paths) == 5:
            template = (
                template.replace("Three independently", "Four independently")
                .replace("A, B and C", "A, B, C and D")
                .replace("A, B, C.", "A, B, C, D.")
                .replace("All three", "All four")
            )
            info = f"""The two named keys are clean reference routes. Three more routes,
{paths[2]}, {paths[3]} and {paths[4]}, were recorded together on a shared bus.
At every trial, port and tick the recorder reports their three levels as
an unordered multiset, preserving duplicates. At {SPILL[family]} of the 64 output
ports one extra interfering signal is included. Interference is present at
the same output ports throughout. Its value at each such port is produced
by a fixed board row from the original input, with its own clock and table.
At each output port the three true compound rows and any interfering row
all read distinct original input ports. Interference need not form a board.

The keys tap0 through tap{k - 1} contain these levels sorted independently at
each sample. Ignore any -1 padding. No label persists between samples.
No arithmetic mixing or level corruption occurred. The input has 20 trials
per level at every port and tick. Recover only boards A, B, C and D."""
        if family in CONSENSUS:
            info = f"""The two named keys are clean reference routes. Three more routes,
{paths[2]}, {paths[3]} and {paths[4]}, share a one-bit indicator. At each
trial, output port and tick, band0 and band1 name two distinct levels.
Each return votes yes if its level is one of the two, no otherwise.
The array agree equals 1 if ALL votes are yes OR ALL votes are no.
It equals 0 otherwise. Neither the levels nor the vote direction were saved.

At {SPILL[family]} output ports a fourth vote comes from an interfering signal.
The extra array is 1 at those ports for all trials and ticks, 0 elsewhere.
Each interference port has one fixed board row acting on the original input.
There is no global wiring constraint on interference. For any output port,
all participating rows, including the three compound rows, read distinct
original input ports. There are no errors. Each input port and tick has
20 trials per level. Submit only A, B, C and D. At ports with a fourth
vote, lab.check checks unanimity of the three returns where agree is 1
and imposes no constraint where agree is 0."""
        from .contract import LOOSE, PAIRED, POOL

        if family in PAIRED:
            info = info.replace("clean reference routes", "reference routes with postprocessing")
            info += """\n\nAll takes of the two named references were postprocessed AFTER routing.
For a true output Y the recorded take at port j and tick t is
P[Y[j,T[t]]]. Here T[t]=(a*t+b)%11 with a in 1..10 and b in 0..10.
P permutes the five levels. One transform applies to the entire take,
all 64 ports together. On each reference separately the ORIGINAL trial
pairs (0,1), (2,3), ..., (98,99) use independent transforms. Within each
pair the odd take uses the inverse permutations of BOTH T and P of the
even take. Neither transform is supplied. Even trial 0 is transformed.

Slot 0 of each named array holds its own transformed trial 0. The other
99 takes from EACH reference went into one common pool of 198 takes.
They were shuffled together and stored in slots 1..99 of the two named
arrays. Each take occurs exactly once. Neither its slot nor the array
holding it identifies the original trial or route. The input, band0,
band1, extra and agree arrays are still synchronized. lab.check counts
any failure to match the references under these rules as one discrepancy.
Do not include postprocessing in your deployed boards."""
        elif family in POOL:
            info += """\n\nOnly trial 0 of each named reference is still in place, exactly as
recorded. The other 99 full trials of EACH reference went into ONE common
pool of 198 takes. Each take independently underwent a cyclic shift of
its 11 ticks and a permutation of the five level names. These changes
apply to all 64 ports together, after routing. Each take was used exactly
once. They were shuffled together and stored in slots 1..99 of the two
named arrays. The slot and even the containing array have no significance.
The input, band0, band1, extra and agree arrays are still synchronized.
lab.check compares the two pilot trials exactly and compares the combined
pool as a multiset up to shifts and level renaming. A mismatch of the
pool counts as one discrepancy."""
        elif family in LOOSE:
            info += """\n\nThe two named reference recordings have lost their slates. In EACH
reference, trial 0 is in place at the correct phase. Trials 1..99 were
permuted and each of them cyclically shifted by an unknown number of ticks
after the route ran. All 64 ports of a given trial share that shift.
The two references have independent orders and shifts. The input, band0,
band1, extra and agree arrays are still synchronized. The public checker
compares the first trial exactly and the other 99 as a multiset of loops
up to rotation. It counts a failed multiset match as one discrepancy."""
        from .contract import SPLIT

        if family in SPLIT:
            info = info.replace(
                "There are no errors.", "There is one indicator fault per port as described below."
            )
            info = (
                info.split("The other\n99 takes")[0]
                + """The other
99 takes from EACH reference were split into video (ports 0..47)
and audio (ports 48..63) AFTER postprocessing. All 198 video clips were
shuffled together and stored in slots 1..99 of the two arrays. All 198
audio clips were shuffled independently across those same slots. Each
clip is used exactly once. Neither slot nor containing array identifies
the true route or trial. The input, band0, band1, extra and agree arrays
are synchronized. At each output port the indicator inverted all 11 agree
bits in exactly one unknown trial. That trial may differ across ports.
No other errors occurred. lab.check checks the two pools and the inverse
pair rule. It allows discrepancies in at most one indicator trial per port.
Do not include postprocessing or recorder faults in the deployed boards."""
            )
        return template.format(title=title, routes=", ".join(paths[:2]), errors=info)
    errors = (
        "For each observed route, port and tick, at most one of the 20 trial "
        "levels is wrong. The location may vary by column."
        if noise
        else "All observed levels are exact."
    )
    return PROMPT.format(title=title, routes=", ".join(paths), errors=errors)
