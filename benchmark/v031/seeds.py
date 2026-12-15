"""Versioned workload mix. Each device gets all four jobs before calibration."""
import json
import random
from benchmark.v03 import seeds as baseline
from .contracts import COMMON, JOBS

ROOT, digest = baseline.ROOT, baseline.digest
PRIVATE = ROOT/"runs/v031-private"
PUBLIC = ROOT/"output/harbor-v031"
AXES = ("base", "A", "B", "AB", "stress", "boundary")
FACTORS = ("long_only", "fault_only")
LENGTH = {"splice": (512, 24000, 32), "encore": (48, 96, 24), "premiere": (48, 96, 24)}


def families(private=False):
    if not private:
        return baseline.families()
    paths = PRIVATE/"sources"
    if paths.is_symlink():
        raise ValueError("Unexpected symlink")
    return [baseline.mechanism(p) for p in sorted(paths.glob("[a-z]*.py"))]


def branch(rng, n):
    records = [[0,n,0,0,1,1], [0,n,1,0,0,0], [n-1,n,1,1,15,0]]
    for _ in range(0 if n==8 else 16 if n<128 else 88):
        a,b = sorted(rng.sample(range(n+1),2))
        records.append([a,b,rng.randrange(4),rng.randrange(4),rng.randrange(-15,16),rng.randrange(2)])
    return records


def instance(seed, role, axis):
    if role=="cut":
        return baseline.instance(seed, role, axis)
    long = axis in ("stress","long_only")
    fault = axis in ("stress","fault_only")
    variant = "long" if long else axis if axis in ("sample","boundary") else "paired"
    a,b,c = LENGTH[role]
    n = dict(paired=a, long=b, sample=8, boundary=c)[variant]
    rng = random.Random(digest(f"{seed}|{role}|{variant}".encode()))
    gain, gap = {"paired":(7 if "A" in axis else 4,5 if "B" in axis else 2),
                 "long":(6,4),"boundary":(8,3),"sample":(5,2)}[variant]
    rows = [[rng.randrange(16) for _ in range(4)] for _ in range(n)]
    if variant=="boundary":
        rows = [[0 if t%2==0 else 15]*4 for t in range(n)]
    mode = "stress" if fault else "boundary" if long else variant
    panel,_ = planted(seed,role,mode)
    if axis == "long_only":
        rows = offset(rows, seed, role, "stress", 1)
    if axis == "fault_only":
        rows = offset(offset(rows, seed, role, "paired", 1), seed, role, "stress", -1)
    data = dict(rows=rows,gain=gain,gap=gap,panel=panel)
    if role != "encore":
        left,right = branch(rng,n),branch(rng,n)
        if n==8:
            right[0][-2] = -2
        offers,quota = [],[0]*4
        for t in range(n):
            eligible = sorted(rng.sample(range(4), 1 if t%29==0 else rng.randrange(2,5)))
            offers.append(eligible)
            quota[rng.choice(eligible)] += 1
        data.update(left=left,right=right,offers=offers,quota=quota)
    if role != "splice":
        cost = [[rng.randrange(5) for _ in range(4)] for _ in range(4)]
        if variant=="boundary":
            cost = [[0]*4 for _ in range(4)]
        light,voice = dict(long=(236,78),paired=(120,38),boundary=(60,19),sample=(23,7))[variant]
        profiles = [[light,voice,k] for k in (1,2,3,9,72,32767)]+[[0,voice,1],[light,0,2]]
        if n>8:
            profiles.extend([rng.randint(0,light), rng.randint(0,voice),rng.choice([1,2,3,6,51,32767])]
                            for _ in range(56))
        data.update(cost=cost,light=light,voice=voice,profiles=profiles)
    return data


def planted(seed, role, mode):
    name = seed if role=="cut" else seed+"|"+role
    # The overlap must determine the full affine transformation from observations.
    # Never rely on inversion of the checksum to fill in an unconstrained dimension.
    for attempt in range(64):
        key = name if attempt==0 else f"{name}|spanning|{attempt}"
        panel,w = baseline.panel_input(key,"cut",mode,"sparse",include_map=True)
        if mode!="stress" or spans(panel,w):
            return panel,w
        if role=="cut":
            raise ValueError("Cannot change an anchor")
    raise ValueError("Failed to sample a spanning calibration")


def spans(panel,w):
    target = set(panel["readings"])
    basis = {}
    for x in panel["markers"]:
        image = w[0]
        for i in range(panel["width"]):
            if x & (1<<i):
                image ^= w[0]^w[i+1]
        if image not in target:
            continue
        row = (1<<panel["width"]) | x
        while row and row.bit_length() in basis:
            row ^= basis[row.bit_length()]
        if row:
            basis[row.bit_length()] = row
    return len(basis)==panel["width"]+1


def offset(rows, seed, role, mode, sign):
    """Preserve the latent recording while changing the installed panel."""
    _,w = planted(seed, role, mode)
    result = []
    for tick,row in enumerate(rows):
        address = w[0]
        while tick:
            bit = tick & -tick
            address ^= w[bit.bit_length()] ^ w[0]
            tick ^= bit
        result.append([(value+sign*((address>>(j*4))&15))%16 for j,value in enumerate(row)])
    return result


def catalog(private=False):
    for f in families(private):
        for role,contract in JOBS.items():
            ns = "c2e-v03" if role=="cut" else "c2e-v031"
            seed = digest((ns+"|"+f.key).encode())[:16]
            sample = instance(seed,role,"sample")
            events = f.trace(sample["rows"],sample["gain"],sample["gap"])
            title = ("Original cues before selection or corrections for this example"
                     if role=="cut" else "Unedited cues from the original rows before branch edits or selection")
            instruction = (f"# {f.title} / {role}\n\n{COMMON}\n{f.spec}\n\n{contract}\n\n"
                           "Small input (also in /app/example.json)\n\n    " + json.dumps(sample)
                           + "\n\n"+title+"\n\n    "+json.dumps(events)
                           + "\n\nIn the task container, try "
                           "`python -I /app/main.py < /app/example.json && python -I /app/smoke.py`.\n")
            yield f, dict(id=f"c31-{f.key}-{role}",family=f.key,seed=seed,role=role,
                          tier="anchor" if role=="cut" else "advanced",instruction=instruction)
