"""Generate contracts independently of the evaluator. Keep unseen installations local."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import secrets

from .contracts import AXES, CHECKS, DOMAINS, LAWS, PROMPT, ROLES
from benchmark.v03.build import encode, jsonl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT/"data/v0.4"
PUBLIC = ROOT/"output/harbor-v04"
PRIVATE = ROOT/"runs/v04-private"
ZIP = "code2everything-v0.4.zip"
VERSION = "0.4.0"


def root(private):
    return PRIVATE/"harbor" if private else PUBLIC


def profiles(private):
    if private:
        salt = (PRIVATE/"salt").read_text().strip()
        if len(salt) != 64:
            raise ValueError("Invalid holdout salt")
    else:
        salt = "c2e-2026-04"
    for name in DOMAINS:
        for j in range(2 if private else 6):
            key = sha256(f"{salt}/{name}/{j}".encode()).hexdigest()
            rng = Random(key)
            # Previously unseen pairs of acoustic delay and image displacement.
            yield dict(domain=name, index=j, seed=key, rgb=rng.sample(range(3), 3),
                       dx=rng.randrange(1, 8), lag=(6+j if private else j),
                       flip=rng.randrange(8), weight=rng.choice([-2,-1,1,2]),
                       bias=rng.randrange(5), mask=rng.randrange(1, 8),
                       mode=rng.randrange(1, 5))


def expressions(d):
    a,b,c = d["rgb"]
    lag,dx = d["lag"],d["dx"]
    sensor = f"""    U = sum(P(t,(t+{dx})%8,{a})-P(7-t,t,{b}) for t in range(8))
    F = sum((-1)**t*P(t,7-t,{c}) for t in range(8))
    G = sum(L[t]*R[(t+{lag})%8] for t in range(8))
    H = sum((L[t]-R[t])*(-1)**t for t in range(8))
    V = int(U>0)+2*int(F>0)
    W = int(G>0)+2*int(H>0)"""
    z,o,r = LAWS[d["domain"]]
    law = f"""    m = h ^ {d['flip']}
    a,b,c = m&1,(m>>1)&1,(m>>2)&1
    z = {z}
    o = int({o}) ^ ((v+{d['mode']}*w+x+u+i+(h&{d['mask']})).bit_count()&1)
    r = {r} + ({d['weight']})*o - ((x+u+{d['bias']}+i)%5)"""
    return sensor, law


def queries(private=False):
    for d in profiles(private):
        domain = d["domain"]
        sensor,law = expressions(d)
        title,state,vision,sound,action = DOMAINS[domain]
        for role,job in ROLES.items():
            key = f"c4-{domain}-{d['seed'][:8]}-{role}"
            prompt = PROMPT.format(title=title, state=state, action=action, vision=vision,
                                   sound=sound, sensor=sensor, law=law, role=role, job=job)
            yield d,dict(id=key, family=domain, seed=d["seed"], role=role,
                         tier={"probe":"adaptive", "cycle":"constrained", "shield":"robust"}[role],
                         instruction=prompt)


def records(private=False):
    pairs = list(queries(private))
    qs = [q for d,q in pairs]
    if len({q["instruction"] for q in qs}) != (36 if private else 108):
        raise ValueError("Prompt collision")
    seeds = [dict(**d, source="Synthetic instrument and controller") for d in profiles(private)]
    rubrics = [dict(id=q["id"], axes=AXES, checks=CHECKS, partial="Mean over all 48 binary checks.",
                    resolved="All 48 checks pass with one program.") for q in qs]
    taxonomy = dict(version=VERSION, split="holdout" if private else "development",
                    domains={k:dict(zip(("scene","state","vision","audio","action"),v))
                             for k,v in DOMAINS.items()}, objectives=ROLES, checks=CHECKS,
                    axes=dict(zip(AXES, ("original","vision edit","audio edit","joint edit",
                                        "ambiguous readings","shifted timing","limits","new recording"))),
                    unit="one frozen source per device and objective")
    return {"taxonomy.json":encode(taxonomy), "seeds.jsonl":jsonl(seeds),
            "queries.jsonl":jsonl(qs), "rubrics.jsonl":jsonl(rubrics)}


def init():
    from . import channels, firmware
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(PRIVATE.iterdir()):
        raise ValueError("Use a fresh empty private directory. A split already exists.")
    import os
    os.umask(0o077)
    for name in ("salt","firmware-salt","channels-salt"):
        (PRIVATE/name).write_text(secrets.token_hex(32)+"\n")
    for part,generate in (("",records),("firmware",firmware.catalog),("channels",channels.catalog)):
        dest = PRIVATE/"catalog"/part
        dest.mkdir(parents=True,exist_ok=True)
        for name,blob in generate(True).items():
            (dest/name).write_bytes(blob)
            print(part,name,sha256(blob).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", required=True)
    parser.parse_args()
    init()
