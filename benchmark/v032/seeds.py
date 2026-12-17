"""Device laws, split boundaries and query generation."""
from pathlib import Path
import json
from .contracts import JOBS, PROMPT
from .patch import board, sheet

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT/"output/harbor-v032"
PRIVATE = ROOT/"runs/v032-private"
DATA = ROOT/"data/v0.3.2"
ARCHIVE = "code2everything-v0.3.2.zip"

# Each row specifies a cross-channel mixer and five gate choices. Gates act
# sequentially on the five detector wires. Their triangular updates are bijective.
DEV = [
    ("iris", "Iris projection room", [0,3,1,4,2,5], [0,2,0,3,1], 1),
    ("reed", "Reed ensemble", [4,2,3,1,5,0], [1,3,2,0,2], 2),
    ("folio", "Folio light table", [1,5,2,3,0,4], [3,1,2,3,0], 3),
    ("tide", "Tidal chorus", [5,0,4,2,3,1], [2,2,3,1,1], -1),
    ("arch", "Echo arch", [2,4,0,5,1,3], [1,0,3,2,2], -2),
    ("orbit", "Orbit stage", [3,1,5,0,4,2], [2,3,1,0,3], -3),
]


def devices(private=False):
    rows = json.loads((PRIVATE/"sources/devices.json").read_text()) if private else DEV
    if len(rows) != 6 or len({d[0] for d in rows}) != 6:
        raise ValueError("Expected six machines")
    for key, title, wires, gates, step in rows:
        if sorted(wires) != list(range(6)) or len(gates) != 5 or not step:
            raise ValueError("Bad mixer")
        if private and any(key == d[0] or wires == d[2] or gates == d[3] for d in DEV):
            raise ValueError("Development device overlap")
        yield dict(key=key, title=title, wires=wires, gates=gates, step=step)


def rule(device):
    lines = ["Use Python integer arithmetic. ^ is XOR, & is AND. Set",
             "(V,A,C,x,y,h) = (" + ", ".join("b"+str(w) for w in device["wires"]) + ")",
             "then apply the following updates in order, using the latest values."]
    for i, gate in enumerate(device["gates"]):
        name, a, b = ("VACxy"*2)[i:i+3]
        expr = [a, f"({a} & {b})", f"({a} ^ h)", f"({a} | {b})",
                f"({a} & (h ^ {b}))", f"(({a} ^ h) | {b})"][gate]
        lines.append(f"    {name} = {name} ^ {expr}")
    lines += ["    V = V ^ (gain & (x ^ u))",
              "    A = A ^ (gap & (y ^ (s % 2)))",
              "    C = C ^ (gain & A) ^ (gap & V)",
              "    x = x ^ (gap & A)",
              "    y = y ^ (gain & V)",
              f"    z = (d + ({device['step']}) * (h ^ V ^ A) + (C & u)) % n"]
    return "\n".join(lines)


def catalog(private=False, *, comparison=False):
    for i, device in enumerate(devices(private)):
        for j, (role, objective) in enumerate(JOBS.items()):
            key = device["key"]
            seed = f"tour-32-{key}-{role}"
            tier = ("direct", "partial", "phase", "phase", "phase")[(i+j) % 5]
            if comparison and tier == "phase":
                tier = "group"
            _, observations = board(seed, tier)
            yield device, dict(id=f"c32-{key}-{role}", role=role, family=key, tier=tier,
                               seed=seed, instruction=PROMPT.format(
                                   title=device["title"], role=role, objective=objective,
                                   captures=sheet(observations, tier), rule=rule(device)))


if __name__ == "__main__":
    import sys
    from benchmark.v03.build import jsonl
    from benchmark.v03.verifier import digest

    # Recover the original development prompts without modifying the scored split.
    data = jsonl(q for _, q in catalog(comparison=True))
    if digest(data) != "2da5732abef115246ad5d3646c692d6332af1d3e8f9aadd9b2b8c9267ab64ac7":
        raise ValueError("Group-count comparison drift")
    sys.stdout.buffer.write(data)
