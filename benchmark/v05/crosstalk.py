"""Blind audio/video crosstalk. Recover candidate taps, then align a directed subgraph."""

from itertools import permutations
from random import Random

import numpy as np

from .evidence import compound
from .lab import PORTS, TICKS, apply

MIX = {
    "duet": 2,
    "crowd": 3,
    "spill": 4,
    "bleed": 5,
    "prism": 3,
    "hall": 4,
    "festival": 4,
    "arena": 4,
}
CONSENSUS = {
    "beacon": 0,
    "scope": 3,
    "monitor": 7,
    "blackout": 12,
    "encore": 0,
    "dubbing": 3,
    "delay": 7,
    "broadcast": 12,
    "reel": 0,
    "rewind": 3,
    "spliceout": 7,
    "archive": 12,
    "rushes": 0,
    "remix": 3,
    "spliceover": 7,
    "aircheck": 12,
    "sync": 0,
    "duplex": 3,
    "palindrome": 7,
    "master": 12,
    "track": 0,
    "drift": 3,
    "cutback": 7,
    "premiere": 12,
}
SPILL = {"prism": 0, "hall": 3, "festival": 7, "arena": 12, **CONSENSUS}
MIX.update({k: 3 + int(v > 0) for k, v in CONSENSUS.items()})


def record(seed, family, program, paths):
    rng = Random(seed + "/mix")
    count = MIX[family]
    routes = [compound(program, r) for r in paths[2:]]
    groups = [{a[0] for a in row} for row in zip(*routes)]
    if any(len(g) != len(routes) for g in groups):
        raise ValueError("Choose distinct true inputs")
    n = 100
    x = np.array([rng.sample(list(range(5)) * 20, n) for _ in range(PORTS * TICKS)]).T.reshape(
        n, PORTS, TICKS
    )
    streams = [apply(program, r, x) for r in paths]
    ghosts = [[] for _ in range(count - len(routes))]
    for pins in groups:
        others = [i for i in range(PORTS) if i not in pins]
        for extra, i in zip(ghosts, rng.sample(others, len(ghosts))):
            extra.append([i, rng.randrange(1, 11), rng.randrange(11), *rng.sample(range(5), 5)])
    mix = np.stack(streams[2:] + [apply([g], [0], x) for g in ghosts])
    if family in SPILL and ghosts:
        quiet = rng.sample(range(PORTS), PORTS - SPILL[family])
        mix[-1, :, quiet, :] = -1
    if family in CONSENSUS:
        from .contract import LOOSE, PAIRED, POOL

        if family in PAIRED:
            for stream in streams[:2]:
                for k in range(0, n, 2):
                    palette = np.array(rng.sample(range(5), 5))
                    clock = (rng.randrange(1, 11) * np.arange(TICKS) + rng.randrange(11)) % TICKS
                    stream[k] = palette[stream[k][:, clock]]
                    stream[k + 1] = palette.argsort()[stream[k + 1][:, clock.argsort()]]
        elif family in LOOSE:
            for index in range(2):
                y = streams[index]
                streams[index] = np.stack(
                    [y[0]]
                    + [
                        np.roll(y[k], rng.randrange(TICKS), axis=1)
                        for k in rng.sample(range(1, n), n - 1)
                    ]
                )
        if family in POOL:
            reels = np.concatenate([y[1:] for y in streams[:2]])
            mixed = [
                reels[k] if family in PAIRED else np.array(rng.sample(range(5), 5))[reels[k]]
                for k in rng.sample(range(len(reels)), len(reels))
            ]
            streams[0][1:] = mixed[: n - 1]
            streams[1][1:] = mixed[n - 1 :]
        random = np.random.default_rng(rng.getrandbits(64))
        lo = random.integers(0, 5, x.shape)
        hi = (lo + random.integers(1, 5, x.shape)) % 5
        hit = (mix == lo) | (mix == hi)
        agree = (hit | (mix < 0)).all(axis=0) | (~hit).all(axis=0)
        from .contract import SPLIT

        if family in SPLIT:
            audio = np.concatenate([r[1:, 48:] for r in streams[:2]])
            tracks = audio[rng.sample(range(len(audio)), len(audio))]
            streams[0][1:, 48:] = tracks[: n - 1]
            streams[1][1:, 48:] = tracks[n - 1 :]
            for j in range(PORTS):
                agree[rng.randrange(n), j] ^= True
        return {
            "input": x,
            paths[0]: streams[0],
            paths[1]: streams[1],
            "band0": lo,
            "band1": hi,
            "extra": (mix >= 0).sum(axis=0) - 3,
            "agree": agree.astype(int),
        }
    # The recorder sorts the active levels independently at each sample.
    mix.sort(axis=0)
    return {
        "input": x,
        paths[0]: streams[0],
        paths[1]: streams[1],
        **{f"tap{j}": m for j, m in enumerate(mix)},
    }


def possible_rows(x, taps):
    """Intersect level supports, using packed trial masks. Verify every surviving row."""
    flat = x.reshape(len(x), -1).T
    masks = [
        tuple(
            int.from_bytes(m.tobytes(), "little")
            for m in np.packbits(col[None, :] == np.arange(5)[:, None], axis=1)
        )
        for col in flat
    ]
    alphabet = list(permutations(range(5)))
    out = []
    for j in range(PORTS):
        observed = taps[:, :, j, :]
        permitted = (np.arange(5)[:, None, None, None] == observed).any(axis=1)
        allowed = [
            int.from_bytes(m.tobytes(), "little") for m in np.packbits(permitted[:, :, 0], axis=1)
        ]
        candidates = []
        for k, inputs in enumerate(masks):
            sets = [{v for v, s in enumerate(allowed) if m & ~s == 0} for m in inputs]
            if not all(sets):
                continue
            i, b = divmod(k, TICKS)
            for lut in alphabet:
                if not all(v in s for v, s in zip(lut, sets)):
                    continue
                values = np.array(lut)[x[:, i]]
                for a in range(1, TICKS):
                    predicted = values[:, (a * np.arange(TICKS) + b) % TICKS]
                    if np.all(permitted[predicted, np.arange(len(x))[:, None], np.arange(TICKS)]):
                        candidates.append([i, a, b, *lut])
        total = int((observed[:, 0, 0] >= 0).sum())
        if len(candidates) != total or len({row[0] for row in candidates}) != total:
            raise ValueError("Ambiguous source rows")
        out.append({row[0]: row for row in candidates})
    return out


def match(graphs, observed, split=False):
    """Embed two directed edges or a bipartite incidence graph by arc consistency."""
    N = len(observed)
    neighbors = [[] for _ in range(N)]
    forward = [sum(1 << j for j in row) for row in observed]
    backward = [sum(1 << i for i, row in enumerate(observed) if j in row) for j in range(N)]
    for g in graphs:
        for i, j in enumerate(g):
            neighbors[i].append((j, forward))
            neighbors[j].append((i, backward))
    answers = []
    budget = [0]

    def visit(domains, pending):
        budget[0] += 1
        if budget[0] > 8000:
            raise ValueError("Uncertified installation")
        while pending:
            i = pending.pop()
            bits = domains[i]
            if not bits:
                return
            if not bits & (bits - 1):
                for j, d in enumerate(domains):
                    if j != i and d & bits:
                        domains[j] = d ^ bits
                        if not domains[j]:
                            return
                        pending.add(j)
            for j, lookup in neighbors[i]:
                support = 0
                mask = bits
                while mask:
                    low = mask & -mask
                    support |= lookup[low.bit_length() - 1]
                    mask ^= low
                    if support & domains[j] == domains[j]:
                        break
                if domains[j] & support != domains[j]:
                    domains[j] &= support
                    if not domains[j]:
                        return
                    pending.add(j)
        pick = min(((d.bit_count(), i) for i, d in enumerate(domains) if d & (d - 1)), default=None)
        if pick is None:
            answers.append([d.bit_length() - 1 for d in domains])
            return
        i = pick[1]
        choices = domains[i]
        while choices and len(answers) < 2:
            bit = choices & -choices
            branch = domains.copy()
            branch[i] = bit
            visit(branch, {i})
            choices ^= bit

    mask = (1 << N) - 1
    if split:
        low = (1 << (N // 2)) - 1
        domains = [low] * (N // 2) + [mask ^ low] * (N // 2)
    else:
        domains = [mask] * N
    visit(domains, set(range(N)))
    if len(answers) != 1:
        raise ValueError("Nonunique embedding")
    return answers[0]


def embedding(x, y, observed):
    graphs = [[r[0] for r in z] for z in (x, y)]
    inv = match(graphs, observed)
    N = len(x)
    result = []
    for g in graphs:
        ordered = [None] * N
        for i, j in enumerate(g):
            ordered[inv[i]] = observed[inv[i]][inv[j]]
        result.append(ordered)
    return result


def assign(x, y, observed):
    """Each observed return port has three genuine sources plus possible bleed."""
    n = len(x)
    graphs = [[n + row[0] for row in z] for z in (x, y, compound([x, y], [0, 1]))]
    shared = [[n + j for j in row] for row in observed] + [[] for _ in range(n)]
    m = match(graphs, shared, True)
    result = []
    for g in graphs:
        output = [None] * n
        for i, j in enumerate(g):
            output[m[i]] = observed[m[i]][m[j] - n]
        result.append(output)
    return result
