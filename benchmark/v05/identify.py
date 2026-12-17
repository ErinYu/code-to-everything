"""Recover the boards using only public recordings and the generator's word factorization.

Not shipped in the agent workspace. Routes can also be factored by searching for
shorter words and comparing the composition order. The factorization is used
here to certify identifiability, independently of any agent strategy.
"""

from collections import deque
from itertools import permutations

import numpy as np

from .contract import names
from .evidence import compound, repatch, routes
from .lab import PORTS, TICKS


def infer(data, errors):
    """Decode a partial board from timing and level correspondences."""
    x = data["input"].reshape(len(data["input"]), -1)

    # For each measured column, delete each possible bad trial. Group labels
    # are arbitrary, so index columns by their equality partitions.
    def partition(values):
        return np.packbits(values[:, :, None] == values[:, None, :], axis=-1).tobytes()

    indices = {}
    omissions = range(len(x)) if errors else [-1]
    for e in omissions:
        keep = np.arange(len(x)) != e
        cols = x[keep].T
        sig = np.packbits(cols[:, :, None] == cols[:, None, :], axis=-1).reshape(len(cols), -1)
        idx = {row.tobytes(): k for k, row in enumerate(sig)}
        assert len(idx) == len(cols)
        indices[e] = (keep, idx)
    found = {}
    for name, y in data.items():
        if name == "input":
            continue
        board = []
        for port in range(PORTS):
            if (y[:, port, :] < 0).all():
                board.append(None)
                continue
            ids = []
            tables = set()
            for t in range(TICKS):
                obs = y[:, port, t]
                for keep, idx in indices.values():
                    k = idx.get(partition(obs[keep][None, :]))
                    if k is None:
                        continue
                    tab = dict(zip(x[keep, k].tolist(), obs[keep].tolist()))
                    assert sorted(tab) == sorted(tab.values()) == list(range(5))
                    ids.append(k)
                    tables.add(tuple(tab[i] for i in range(5)))
                    break
                else:
                    raise ValueError("Unmatched media column")
            i, b = divmod(ids[0], TICKS)
            a = (ids[1] - ids[0]) % TICKS
            assert a and ids == [i * TICKS + (a * t + b) % TICKS for t in range(TICKS)]
            assert len(tables) == 1
            board.append([i, a, b, *tables.pop()])
        found[name] = board
    return found


def inv(p):
    out = [0] * len(p)
    for i, j in enumerate(p):
        out[j] = i
    return tuple(out)


def invert(rows):
    out = [None] * len(rows)
    for j, (i, a, b, *tab) in enumerate(rows):
        c = pow(a, -1, TICKS)
        out[i] = [j, c, (-c * b) % TICKS, *inv(tab)]
    return out


def sequence(*boards):
    return compound(boards, range(len(boards)))


def mapping(row, kind):
    i, a, b, *tab = row
    if kind == "clock":
        return tuple((a * t + b) % TICKS for t in range(TICKS))
    return inv(tab)


def align(x, y, p, q):
    """Transport a seed along all surviving equations A P = X A, A Q = Y A."""
    edges = [[] for _ in range(PORTS)]
    for forward, reverse in [(x, p), (y, q)]:
        back = invert(forward)
        for i, row in enumerate(reverse):
            if row is None:
                continue
            j = row[0]
            edges[i].append((j, row, forward))
            a = pow(row[1], -1, TICKS)
            opposite = [i, a, -a * row[2] % TICKS, *inv(row[3:])]
            edges[j].append((i, opposite, back))

    def walk(seed, rule):
        discovered = {0: seed}
        todo = deque([0])
        while todo:
            i = todo.popleft()
            for j, row, full in edges[i]:
                candidate = rule(i, discovered[i], row, full)
                if j in discovered and discovered[j] != candidate:
                    return None
                if j not in discovered:
                    discovered[j] = candidate
                    todo.append(j)
        return [discovered[k] for k in range(PORTS)] if len(discovered) == PORTS else None

    def unique(seeds, rule):
        valid = [r for seed in seeds if (r := walk(seed, rule)) is not None]
        if len(valid) != 1:
            raise ValueError("Insufficient independent constraints")
        return valid[0]

    pins = unique(range(PORTS), lambda i, k, row, full: full[k][0])
    assert sorted(pins) == list(range(PORTS))

    def propagate(kind, seeds):
        def step(i, g, row, full):
            left = inv(mapping(row, kind))
            r = mapping(full[pins[i]], kind)
            return tuple(r[g[k]] for k in left)

        return unique(seeds, step)

    time = propagate(
        "clock",
        (
            tuple((a * t + b) % TICKS for t in range(TICKS))
            for a in range(1, TICKS)
            for b in range(TICKS)
        ),
    )
    levels = propagate("level", permutations(range(5)))
    return [[v, (t[1] - t[0]) % TICKS, t[0], *inv(tab)] for v, t, tab in zip(pins, time, levels)]


def recover(data, seed, family, errors):
    paths, edits = routes(seed, family)
    direct = {k: v for k, v in data.items() if k == "input" or k.isupper()}
    from .contract import LOOSE, PAIRED, POOL, SPLIT

    if family in SPLIT:
        from .slates import paired

        a, b = paths[:2]
        video, audio = [
            paired(direct["input"], direct[a][:, s], direct[b][:, s])
            for s in (slice(48), slice(48, None))
        ]
        direct[a], direct[b] = [np.concatenate(chunks, axis=1) for chunks in zip(video, audio)]
    elif family in PAIRED:
        from .slates import paired

        a, b = paths[:2]
        direct[a], direct[b] = paired(direct["input"], direct[a], direct[b])
    elif family in POOL:
        from .slates import separate

        a, b = paths[:2]
        direct[a], direct[b] = separate(direct["input"], direct[a], direct[b])
    elif family in LOOSE:
        from .slates import synchronize

        for route in paths[:2]:
            direct[route] = synchronize(direct["input"], direct[route])
    known = infer(direct, errors)
    swaps, prefix = repatch(seed, family)
    for i, left in reversed(swaps):
        other = invert(known[paths[1 - i]])
        before = known[paths[i]]
        known[paths[i]] = sequence(other, before) if left else sequence(before, other)
    recorder = None
    if len(direct) != len(data):
        from .crosstalk import embedding, possible_rows

        if "agree" in data:
            from .consensus import decode

            choices = decode(data, family in SPLIT)
        else:
            taps = np.stack([v for k, v in data.items() if k.startswith("tap")])
            choices = possible_rows(data["input"], taps)
        if len(paths) == 5:
            from .crosstalk import assign

            m, n, o = assign(known[paths[0]], known[paths[1]], choices)
            p = sequence(o, invert(n))
            recorder = sequence(invert(p), m)
            q = sequence(n, invert(recorder))
            if prefix:
                # The recovered pair is L P L^-1, L Q L^-1. Evaluating the
                # lead-in word on it gives L L L^-1, hence L itself.
                lead = compound([p, q], prefix)
                back = invert(lead)
                p, q = sequence(back, p, lead), sequence(back, q, lead)
                recorder = sequence(back, recorder)
            known[paths[2]], known[paths[3]] = p, q
        else:
            known[paths[2]], known[paths[3]] = embedding(known[paths[0]], known[paths[1]], choices)
    if len(paths) == 3:
        ab, bc, abc = [known[r] for r in paths]
        a = sequence(abc, invert(bc))
        b = sequence(invert(a), ab)
        c = sequence(invert(b), bc)
    else:
        x, y, p, q = [known[r] for r in paths[:4]]
        a = align(x, y, p, q)
        b = sequence(invert(a), x)
        c = sequence(invert(a), y)
    values = [a, b, c] + ([recorder] if recorder else [])
    for i, j, left in reversed(edits):
        other = invert(values[j])
        values[i] = sequence(other, values[i]) if left else sequence(values[i], other)
    from random import Random

    keys = names(family)
    return dict(zip(Random(seed + "/schedule").sample(list(keys), len(keys)), values))
