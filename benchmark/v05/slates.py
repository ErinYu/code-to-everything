"""Undo both permutation and rotation of complete takes using level counts."""

import numpy as np

from .lab import LEVELS, TICKS


def counts(z):
    return np.stack([(z == v).sum(axis=2) for v in range(LEVELS)], axis=2)


def keys(hist):
    # Sort within ports to remove the table, then across ports to remove wiring.
    return [tuple(sorted(map(tuple, trial))) for trial in np.sort(hist, axis=2)]


def synchronize(x, y):
    source = counts(x)
    target = counts(y)
    order = {k: i for i, k in enumerate(keys(target))}
    if len(order) != len(x):
        raise ValueError("Uncertain trial order")
    idx = [order[k] for k in keys(source)]
    if idx[0] != 0 or len(set(idx)) != len(x):
        raise ValueError("Wrong pilot take")
    y = y[idx]
    target = target[idx]
    # The vector of occurrence counts across matched takes links a port and
    # a single input level to a unique output level. One informative port
    # suffices to synchronize every channel of every take.
    links = {
        col.tobytes(): (j, v)
        for j, h in enumerate(target.transpose(1, 2, 0))
        for v, col in enumerate(h)
    }
    if len(links) != target.shape[1] * LEVELS:
        raise ValueError("Ambiguous level correspondence")
    ticks = np.arange(TICKS)
    for i, h in enumerate(source.transpose(1, 2, 0)):
        mapped = [links[c.tobytes()] for c in h]
        j = mapped[0][0]
        levels = np.array([v for _, v in mapped])
        z = levels[x[:, i, :]]
        clocks = [
            (a * ticks + b) % TICKS
            for a in range(1, TICKS)
            for b in range(TICKS)
            if np.array_equal(z[0, (a * ticks + b) % TICKS], y[0, j])
        ]
        if len(clocks) != 1:
            continue
        candidates = np.stack(
            [(np.roll(y[:, j], k, axis=1) == z[:, clocks[0]]).all(axis=1) for k in range(TICKS)]
        )
        if (candidates.sum(axis=0) == 1).all():
            return np.stack(
                [np.roll(row, k, axis=1) for row, k in zip(y, candidates.argmax(axis=0))]
            )
    raise ValueError("Could not certify the phase of each take")


def anchors(x, y):
    """Keep only pilot rows with a unique source, clock and fully seen table."""
    i, a, b = np.indices((x.shape[1], TICKS - 1, TICKS)).reshape(3, -1)
    ticks = ((a[:, None] + 1) * np.arange(TICKS) + b[:, None]) % TICKS
    source = x[0, i[:, None], ticks]
    relation = source[:, :, None] == source[:, None, :]
    ports = []
    predictions = []
    for j, target in enumerate(y[0]):
        if len(set(target)) != LEVELS:
            continue
        match = np.flatnonzero((relation == (target[:, None] == target)).all(axis=(1, 2)))
        if len(match) == 1:
            k = match[0]
            table = target[(source[k] == np.arange(LEVELS)[:, None]).argmax(axis=1)]
            ports.append(j)
            predictions.append(table[x[:, i[k], ticks[k]]])
    if not ports:
        raise ValueError("No anchors")
    return ports, np.stack(predictions, axis=1)


def separate(x, u, v):
    """Label each take by the unique route, trial, phase and palette it supports."""
    from collections import defaultdict

    buckets = defaultdict(list)
    reels = np.concatenate([u[1:], v[1:]])
    for k, row in zip(keys(counts(reels)), reels):
        buckets[k].append(row)
    trials = keys(counts(x))
    if len(set(trials)) != len(x):
        raise ValueError("Non-unique source trials")
    result = []
    used = set()
    for y in (u, v):
        ports, expected = anchors(x, y)
        rows = [y[0]]
        for k, name in enumerate(trials[1:], 1):
            good = []
            want = expected[k].ravel()
            for t, reel in enumerate(buckets[name]):
                for phase in range(TICKS):
                    sample = np.roll(reel[ports], phase, axis=1).ravel()
                    indices = sample == np.arange(LEVELS)[:, None]
                    if not indices.any(axis=1).all():
                        continue
                    tab = want[indices.argmax(axis=1)]
                    if len(set(tab)) == LEVELS and np.array_equal(tab[sample], want):
                        good.append((t, tab[np.roll(reel, phase, axis=1)]))
            if len(good) != 1 or (k, good[0][0]) in used:
                raise ValueError("Ambiguous pooled take")
            t, row = good[0]
            used.add((k, t))
            rows.append(row)
        result.append(np.stack(rows))
    return result


def paired(x, u, v):
    """Use the transformed first take as a relative coordinate system."""
    from collections import defaultdict
    from itertools import permutations

    from .lab import compare_takes

    reels = np.concatenate([u[1:], v[1:]])
    used = set()
    result = []
    for y in (u, v):
        ports, expected = anchors(x, y)

        def port_keys(z):
            return [h.tobytes() for h in np.sort(counts(z), axis=2)]

        trials = port_keys(expected)
        buckets = defaultdict(list)
        for i, name in enumerate(port_keys(reels[:, ports])):
            buckets[name].append(i)
        rows = [y[0]]
        clocks = [np.arange(TICKS)]
        tables = [np.arange(LEVELS)]
        for k, name in enumerate(trials[1:], 1):
            # Every map is relative to the unknown map on take zero.
            matches = [
                (i, t, palette)
                for i in buckets[name]
                for t, palette in compare_takes(expected[k], reels[i, ports])
            ]
            if len(matches) != 1 or matches[0][0] in used:
                raise ValueError("Ambiguous take")
            i, t, palette = matches[0]
            used.add(i)
            rows.append(reels[i])
            clocks.append(t)
            tables.append(palette)

        def absolute(relative, options, clock):
            answers = []
            for guess in options:
                maps = [guess[r] if clock else r[guess] for r in relative]
                if all(np.array_equal(a.argsort(), b) for a, b in zip(maps[::2], maps[1::2])):
                    answers.append(maps)
            if len(answers) != 1:
                raise ValueError("Unidentified reference frame")
            return answers[0]

        times = absolute(
            clocks,
            ((a * np.arange(TICKS) + b) % TICKS for a in range(1, TICKS) for b in range(TICKS)),
            True,
        )
        levels = absolute(tables, map(np.array, permutations(range(LEVELS))), False)
        result.append(
            np.stack(
                [
                    palette.argsort()[row[:, t.argsort()]]
                    for row, t, palette in zip(rows, times, levels)
                ]
            )
        )
    return result
