"""Recover all one-bit indicator rows without searching over triples of programs."""

from itertools import permutations

import numpy as np

from .lab import LEVELS, PORTS, TICKS


def masks(values):
    # Each mask records equality to one level on 64 unanimous observations.
    return np.stack([np.packbits(values == v, axis=-1).view("<u8")[..., 0] for v in range(LEVELS)])


def decode(data, burst=False):
    x = data["input"]
    tables = np.array(list(permutations(range(LEVELS))))
    i, a, b = np.indices((PORTS, TICKS - 1, TICKS)).reshape(3, -1)
    a = a + 1
    choices = []
    for j in range(PORTS):
        actual = data["agree"][:, j]
        n = 3 + int(data["extra"][0, j, 0])
        # One faulty trial cannot affect both halves. Every true row must
        # be in the union of the two sets of signature collisions.
        pairs = set()
        blocks = [(0, actual[:50]), (50, actual[50:])] if burst else [(0, actual)]
        for offset, block in blocks:
            trial, tick = np.nonzero(block)
            trial += offset
            if len(trial) < 64:
                raise ValueError("Too few consensus events")
            trial, tick = trial[:64], tick[:64]
            voted = masks(data["band0"][trial, j, tick]) | masks(data["band1"][trial, j, tick])
            inputs = masks(x[trial, i[:, None], (a[:, None] * tick + b[:, None]) % TICKS])
            signature = np.zeros((len(tables), len(i)), dtype=np.uint64)
            for u in range(LEVELS):
                signature |= inputs[u] & voted[tables[:, u], None]
            # Every feasible group of n rows has an identical signature. Reject
            # the rig if these necessary constraints leave more than one group.
            ordered = np.sort(signature.ravel())
            repeated = np.unique(ordered[n - 1 :][ordered[n - 1 :] == ordered[: 1 - n]])
            for s in repeated:
                h, w = np.nonzero(signature == s)
                if len(set(i[w])) >= n:
                    pairs.update(zip(h.tolist(), w.tolist()))
        if len(pairs) != n:
            raise ValueError("Multiple or missing groups of return rows")
        votes = []
        rows = {}
        for h, w in pairs:
            k, p, q = int(i[w]), int(a[w]), int(b[w])
            row = tables[h][x[:, k, (p * np.arange(TICKS) + q) % TICKS]]
            votes.append((row == data["band0"][:, j]) | (row == data["band1"][:, j]))
            rows[k] = [k, p, q, *tables[h].tolist()]
        diff = actual != (np.all(votes, axis=0) | ~np.any(votes, axis=0))
        if int(diff.any(axis=1).sum()) != int(burst) or (burst and not diff.all(axis=1).any()):
            raise ValueError("Indicator disagrees with decoded returns")
        choices.append(rows)
    return choices
