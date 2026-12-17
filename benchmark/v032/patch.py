"""Factory observations determine exactly one eight-port permutation."""
import ast
from functools import lru_cache
from itertools import permutations
from random import Random
from .contracts import COUNTS

PHASE = """Commissioning lit a set I of logical ports on the projection screen
and monitored a set J of physical feeds with a stereo phase detector.
Port i connects to feed PATCH[i]. Each active connection between I and J
inverts the phase once. The ideal bit is the number of i in I with
PATCH[i] in J, reduced modulo two. There are three sweeps of ten
independent readings. In EACH sweep exactly ONE recorded bit is flipped
by a transient. Glitch positions are unknown and can differ across sweeps.
The same unique patch explains all sweeps. Each row shows I, J and
the recorded bit. Within a set the digits are individual port numbers.
For example 037 means the set of ports 0,3,7."""


def read_patch(source):
    """Inspect constants without importing or evaluating submitted Python."""
    try:
        tree = ast.parse(source)
        seen = []
        for stmt in tree.body:
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                if any(isinstance(t, ast.Name) and t.id == "PATCH" for t in targets):
                    value = ast.literal_eval(stmt.value)
                    if type(value) not in (tuple, list) or any(type(k) is not int for k in value):
                        return None
                    seen.append(list(value))
        if len(seen) == 1 and sorted(seen[0]) == list(range(8)):
            return seen[0]
    except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
        pass
    return None


PORTS = tuple(range(8))


def overlap(p, lit, live):
    return sum(p[i] in live for i in lit)


@lru_cache(maxsize=1)
def candidates():
    return tuple(permutations(PORTS))


def narrow(options, row):
    lit, live, number = row
    return [p for p in options if overlap(p, lit, live) == number]


def compatible(p, rows):
    for i in (0, 10, 20):
        errors = 0
        for lit, live, observed in rows[i:i+10]:
            errors += overlap(p, lit, live) % 2 != observed
            if errors > 1:
                return False
        if errors != 1:
            return False
    return True


def phase_capture(seed, answer):
    rng = Random(seed+"/phase")
    while True:
        rows = []
        for _ in range(3):
            flip = rng.randrange(10)
            for t in range(10):
                lit, live = [sorted(rng.sample(PORTS, rng.choice((3, 4, 5)))) for _ in range(2)]
                recorded = (overlap(answer, lit, live) % 2) ^ int(t == flip)
                rows.append((lit, live, recorded))
        matches = [p for p in candidates() if compatible(p, rows)]
        if matches == [tuple(answer)]:
            return rows


@lru_cache
def board(seed, tier):
    rng = Random(seed+"/matrix")
    answer = rng.sample(PORTS, 8)
    if tier == "phase":
        return answer, phase_capture(seed, answer)
    rows = []
    options = candidates()
    for j in rng.sample(PORTS, {"direct": 7, "partial": 4, "group": 0}[tier]):
        row = ([j], [answer[j]], 1)
        options = narrow(options, row)
        rows.append(row)
    while len(options) > 1:
        left = sorted(rng.sample(PORTS, 4))
        right = sorted(rng.sample(PORTS, 4))
        row = (left, right, overlap(answer, left, right))
        if not 0 < row[2] < 4:
            continue
        other = narrow(options, row)
        if len(other) < len(options):
            rows.append(row)
            options = other
    if options != [tuple(answer)]:
        raise ValueError("Inconsistent factory capture")
    return answer, rows


def sheet(rows, tier):
    if tier != "phase":
        return COUNTS+"\n\n"+"\n".join(f"    {l}  {r}  {n}" for l, r, n in rows)
    lines = []
    for i, (left, right, b) in enumerate(rows):
        if i % 10 == 0:
            lines.append("Sweep "+str(i//10+1))
        lines.append("    "+"".join(map(str, left))+"  "+"".join(map(str, right))+"  "+str(b))
    return PHASE+"\n\n"+"\n".join(lines)
