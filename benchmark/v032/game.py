"""Solve sure control on actual paths. Masks of hidden states are one-based in the tables."""
from collections import deque
from itertools import product

# A violating run eventually avoids the forbidden flags, while hitting each
# requested flag infinitely often. The adjacent phases cycle through a request list.
# A clause with an empty forbidden mask starts tracking immediately.
BAD = {
    "beacon": [(1, (8,)), (2, (8,))],
    "fade": [(0, (4,))],
    "duet": [(2, (1,))],
    "mirror": [(2, (1,)), (1, (2,))],
    "canon": [(4, (1, 2))],
}


def monitor(n, role):
    phases = []
    initial = []
    for forbidden, needs in BAD[role]:
        start = len(phases)
        initial.append(start)
        for j, wanted in enumerate(needs):
            last = j+1 == len(needs)
            phases.append((forbidden, wanted, start if last else start+j+1, last))
    resets = [sum(1 << (p*n+s) for p in initial) for s in range(n)]
    return phases, resets


def letters(edges, n, role, mode):
    """For each command and observation, bit-set images of paths and accepting edges."""
    phases, resets = monitor(n, role)
    size = n*len(phases)
    groups = [{}, {}]
    for s, u, z, v, a, c, x, y in edges:
        o = (0, x, y, 2*x+y)[mode]
        if o not in groups[u]:
            groups[u][o] = ([0]*n, [0]*size, [0]*size)
        raw, step, hit = groups[u][o]
        raw[s] |= 1 << z
        flags = v + 2*a + 4*c + 8
        for p, (forbidden, wanted, nxt, last) in enumerate(phases):
            if flags & forbidden:
                continue
            advance = flags & wanted
            dest = 1 << ((nxt if advance else p)*n+z)
            step[p*n+s] |= dest
            if advance and last:
                hit[p*n+s] |= dest
    return groups, resets, size


def image(bits, rows):
    out = 0
    while bits:
        bit = bits & -bits
        out |= rows[bit.bit_length()-1]
        bits -= bit
    return out


def progress(forest, step, hit, fresh, size):
    """Compact Safra forest for accepting paths with a guessed last forbidden edge.

    The implicit root carries the uncommitted belief and never turns green.
    Every tick it contributes a youngest cohort starting at the new belief.
    Older siblings keep shared states. A node turns green when all its surviving
    paths have an accepting representative since its last reset.
    """
    # Array positions are birth order. Earlier names have smaller parity priorities.
    length = len(forest)
    kids = [[] for _ in range(length+1)]
    labels = [0] + [image(mask, step) for _, mask in forest]
    for name, (parent, _) in enumerate(forest, 1):
        kids[parent].append(name)
    for name, (_, mask) in enumerate(forest, 1):
        accepted = image(mask, hit)
        if accepted:
            kids[name].append(len(labels))
            labels.append(accepted)
    kids[0].append(len(labels))
    labels.append(fresh)
    saved, green = {}, []

    def visit(parent, allowed):
        covered = 0
        selected = []
        for child in kids[parent]:
            take = labels[child] & allowed & ~covered
            if take:
                covered |= take
                selected.append((child, take))
        if parent and covered == allowed:
            green.append(parent)
            return
        for child, take in selected:
            saved[child] = (parent, take)
            if child <= length:
                visit(child, take)

    visit(0, (1 << size)-1)
    death = next((j for j in range(1, length+1) if j not in saved), size+1)
    low = min(2*death-1, 2*min(green, default=size+1))
    # Reverse min parity to max parity. Even wins for a violating path.
    names = {old: j for j, old in enumerate(sorted(saved), 1)}
    names[0] = 0
    result = tuple((names[saved[j][0]], saved[j][1]) for j in sorted(saved))
    return result, 2*size+2-low


def parity(owners, priorities, succ):
    """Zielonka recursion. Return the even and odd winning regions."""
    pred = [[] for _ in owners]
    for i, row in enumerate(succ):
        for j in row:
            pred[j].append(i)

    def attract(arena, side, goals):
        found = set(goals)
        todo = deque(found)
        while todo:
            for j in pred[todo.popleft()]:
                if j in arena and j not in found:
                    if owners[j] == side or all(k not in arena or k in found for k in succ[j]):
                        found.add(j)
                        todo.append(j)
        return found

    def partition(arena):
        if not arena:
            return [set(), set()]
        top = max(priorities[j] for j in arena)
        side = top % 2
        first = attract(arena, side, (j for j in arena if priorities[j] == top))
        parts = partition(arena-first)
        if not parts[1-side]:
            parts[side].update(first)
            return parts
        other = attract(arena, 1-side, parts[1-side])
        parts = partition(arena-other)
        parts[1-side].update(other)
        return parts

    return partition(set(range(len(owners))))


def viability(edges, n, role, mode):
    groups, resets, size = letters(edges, n, role, mode)
    owners, priorities, succ = [], [], []
    pending, ids = deque(), {}

    def node(side, priority=0):
        owners.append(side)
        priorities.append(priority)
        succ.append([])
        return len(succ)-1

    def intern(belief, forest):
        key = (belief, forest)
        if key not in ids:
            ids[key] = node(1)
            pending.append(key)
        return ids[key]

    starts = [intern(s, ((0, image(s, resets)),)) for s in range(1, 1 << n)]
    while pending:
        belief, forest = pending.popleft()
        parent = ids[belief, forest]
        for command in groups:
            branch = node(0)
            succ[parent].append(branch)
            for raw, step, hit in command.values():
                dest = image(belief, raw)
                if dest:
                    updated, priority = progress(forest, step, hit, image(dest, resets), size)
                    mark = node(0, priority)
                    succ[branch].append(mark)
                    succ[mark].append(intern(dest, updated))
    _, winning = parity(owners, priorities, succ)
    return [sum(1 << u for u, k in enumerate(succ[j]) if k in winning) for j in starts]


def closure(rows):
    out = list(rows)
    for k in range(len(out)):
        for j in range(len(out)):
            if out[j] & (1 << k):
                out[j] |= out[k]
    return out


def stationary(edges, n, role, mode):
    """Independently classify a fixed controller by recurrent SCCs in its physical graph."""
    counts = [0]*((1 << n)-1)
    for policy in product(range(2), repeat=(1, 2, 2, 4)[mode]):
        arcs = [(2*s+u, 2*z+policy[(0, x, y, 2*x+y)[mode]], 8+v+2*a+4*c)
                for s, u, z, v, a, c, x, y in edges]

        def paths(forbidden):
            rows = [1 << j for j in range(2*n)]
            for i, j, flags in arcs:
                if not flags & forbidden:
                    rows[i] |= 1 << j
            return closure(rows)

        full = paths(0)
        bad = 0
        for forbidden, needs in BAD[role]:
            allowed = paths(forbidden) if forbidden else full
            recurrent = [0]*(2*n)
            for i, j, flags in arcs:
                if not flags & forbidden and allowed[j] & (1 << i):
                    for k in range(2*n):
                        if allowed[i] & (1 << k) and allowed[k] & (1 << i):
                            recurrent[k] |= flags
            for k, flags in enumerate(recurrent):
                if all(flags & f for f in needs):
                    bad |= 1 << k
        for u in range(2):
            lost = sum(1 << s for s in range(n) if full[2*s+u] & bad)
            for i in range(1, 1 << n):
                counts[i-1] += int(not (i & lost))
    return counts
