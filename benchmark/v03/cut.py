MOD = 1000003
ZERO = [0, 1, 0, 0]
DEAD = [-10000000, 0, 0, 0]


def merge(*items):
    top = max(x[0] for x in items)
    ties = [x for x in items if x[0] == top]
    if len(ties) == 1:
        return ties[0]
    return [top] + [sum(x[j] for x in ties) % MOD for j in (1, 2, 3)]


def join(left, right):
    a, c, d, s = left
    b, e, f, g = right
    return [a+b, c*e % MOD, (d*e+c*f) % MOD, (s*e+2*d*f+c*g) % MOD]


def schedule(events, data):
    n = len(events)
    cost = data["cost"]+[[0]*4]
    suffix = [[ZERO]*5 for _ in range(n+1)]
    for t in reversed(range(n)):
        lane, level, d = events[t]
        e = t+d
        if e > n:
            suffix[t] = suffix[t+1]
            continue
        suffix[t] = [merge(v, join([5*level+d-cost[p][lane], 1, d, d*d], suffix[e][lane]))
                     for p, v in enumerate(suffix[t+1])]
    t, p = 0, 4
    starts = []
    while t < n and suffix[t][p][0] > 0:
        j, v, d = events[t]
        if t+d <= n and suffix[t][p][0] == 5*v+d-cost[p][j]+suffix[t+d][j][0]:
            starts.append(t)
            t, p = t+d, j
        else:
            t += 1
    # The last prefix cue either ended by t or ends at exactly one later tick.
    release = [[DEAD]*4 for _ in range(n+1)]
    free = [DEAD]*4 + [ZERO]
    outage, force = [], []
    for t, (lane, level, d) in enumerate(events):
        u = min(n, t+data["gap"]+data["rows"][t][0])
        for j, value in enumerate(release[t]):
            free[j] = merge(value, free[j])
        options = [join(v, w) for v, w in zip(free, suffix[u])]
        for s in range(t+1, min(n, t+7)+1):
            options.extend(join(v, w) for v, w in zip(release[s], suffix[max(s, u)]) if v != DEAD)
        outage.append(merge(*options))
        if t+d > n:
            force.append(None)
        else:
            take = merge(*(join(v, [5*level+d-cost[j][lane], 1, d, d*d]) for j,v in enumerate(free)))
            force.append(join(take, suffix[t+d][lane]))
            release[t+d][lane] = merge(take, release[t+d][lane])
    return {"value": suffix[0][4], "starts": starts, "force": force, "outage": outage}


def ranges(events, data):
    """Split at a boundary. Each list has a unique incoming lane or straddling cue."""
    import numpy as np

    cost = np.array(data["cost"]+[[0]*4], dtype=np.int64)
    windows = data["windows"]
    n = len(events)
    jobs = [(j, i+d, 5*v+d) for i, (j,v,d) in enumerate(events)]
    answer = [None]*len(windows)

    # Layout [score, count, sum D, sum D^2, ...] with the four statistics on axis 0.
    def extend(src, d):
        value, count, air, square = src
        return np.stack((value, count, (air+d*count) % MOD,
                         (square+2*d*air+d*d*count) % MOD))

    def combine(dest, value, stats):
        prev = dest[0]
        dest[1:] = ((prev >= value)*dest[1:] + (prev <= value)*stats) % MOD
        np.maximum(prev, value, out=prev)

    def reduce_best(scores, stats):
        best = scores.max(axis=0)
        totals = ((best == scores)*stats).sum(axis=1) % MOD
        return best, totals

    def split(lo, hi, ids):
        if not ids:
            return
        mid = (lo+hi)//2
        left, right, across = [], [], []
        for k in ids:
            a, b = windows[k]
            if hi-lo == 1:
                answer[k] = [jobs[a][2], 1, 1, 1] if jobs[a][1] == b else ZERO
            elif b <= mid:
                left.append(k)
            elif a >= mid:
                right.append(k)
            else:
                across.append(k)
        if across:
            a0 = min(windows[k][0] for k in across)
            b1 = max(windows[k][1] for k in across)
            cross = {i: 5+r for r,i in enumerate(
                t for t in range(max(mid-7, a0), mid) if mid < jobs[t][1] <= b1)}
            width = 5+len(cross)
            # Left suffix by starting lane and crossing state. Lane 4 means empty.
            p = np.zeros((mid-a0+1, 4, 5, width), dtype=np.int64)
            p[:, 0] = DEAD[0]
            for j in range(5):
                p[-1, :, j, j] = ZERO
            for t in range(mid-1, a0-1, -1):
                j, e, value = jobs[t]
                cell = p[t-a0]
                cell[:] = p[t-a0+1]
                if e <= mid:
                    take = extend(p[e-a0, :, j], e-t)
                    combine(cell, take[0]+value-cost[:, j, None], take[1:, None, :])
                elif t in cross:
                    d = e-t
                    cell[0, :, cross[t]] = value-cost[:, j]
                    cell[1:, :, cross[t]] = np.array([1, d, d*d])[:, None]
            # Right prefix by last lane and crossing state. Charge a crossing cue only on left.
            r = np.zeros((b1-mid+1, 4, 5, width), dtype=np.int64)
            r[:, 0] = DEAD[0]
            for j in range(5):
                r[0, :, j, j] = ZERO
            for t, col in cross.items():
                j, e, _ = jobs[t]
                r[e-mid, :, j, col] = ZERO
            for t in range(mid, b1):
                j, e, value = jobs[t]
                now = r[t-mid]
                combine(r[t-mid+1], now[0], now[1:])
                if e <= b1:
                    best, stats = reduce_best(now[0]-cost[:, j, None], now[1:])
                    take = extend((best, *stats), e-t)
                    combine(r[e-mid, :, j], best+value, take[1:])
            scores, stats = reduce_best(r[:, 0].transpose(1,0,2), r[:, 1:].transpose(1,2,0,3))
            for k in across:
                a, b = windows[k]
                row = p[a-a0, :, 4]
                cols = row[0]+scores[b-mid]
                optimum = cols.max()
                answer[k] = merge(*(join(row[:, j].tolist(), [int(scores[b-mid, j]),
                                     *stats[:, b-mid, j].tolist()])
                                    for j in np.flatnonzero(cols == optimum)))
            del p, r
        split(lo, mid, left)
        split(mid, hi, right)

    split(0, n, list(range(len(windows))))
    return answer


def solve(data):
    wiring = correct(data)
    events = trace(data["rows"], data["gain"], data["gap"])
    return dict(schedule(events, data), excerpts=ranges(events, data), wiring=wiring)
