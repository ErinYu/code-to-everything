"""Matched firmware experiment. Three different observation channels per new device."""
from functools import lru_cache
from hashlib import sha256
from itertools import product
from random import Random

import numpy as np

from benchmark.v03.build import encode, jsonl
from .catalog import DOMAINS, PRIVATE
from .firmware import TEMPLATE, CHECKS, AXES, evaluate, points

VIEWS = {
    "direct":"Each row is v w s output. Every reading is exact.",
    "integral":"""Each row gives three triples followed by a meter reading.
The triples are independent (v,w,s) resets. For outputs A,B,C at these
three points in order, the meter reports (A+2*B+3*C)%7.
Exactly TWO rows have a wrong meter reading. The other rows are exact.""",
    "threshold":"""Each row is v w s set bit. The three digits of set are separate
values. The ideal bit is 1 exactly when the output belongs to this set.
There are three consecutive sweeps, ten rows each. In EACH sweep exactly
one bit is wrong. Locations are unknown. All input triples and sets are exact.""",
}


@lru_cache(maxsize=1)
def candidates():
    return np.indices((7,)*6,dtype=np.int32).reshape(6,-1)


def evidence(seed,c,role):
    rng = Random(seed+"/"+role)
    full = points("gain")
    choices = candidates()
    while True:
        records = []
        if role=="direct":
            for v,w,s in rng.sample(full,6):
                records.append([v,w,s,evaluate("gain",c,(v,w,s))])
        if role=="integral":
            errors = rng.sample(range(12),2)
            for i in range(12):
                ps = rng.sample(full,3)
                total = sum(j*evaluate("gain",c,p) for j,p in enumerate(ps,1))
                noise = rng.randrange(1,7) if i in errors else 0
                records.append([v for p in ps for v in p]+[(total+noise)%7])
        if role=="threshold":
            for _ in range(3):
                flip = rng.randrange(10)
                for j,p in enumerate(rng.sample(full,10)):
                    subset = sorted(rng.sample(range(7),3))
                    recorded = int(evaluate("gain",c,p) in subset) ^ int(j==flip)
                    records.append([*p,"".join(map(str,subset)),recorded])
        remaining = narrow(choices,role,records)
        if remaining.shape[1]==1:
            if remaining[:,0].tolist()!=c:
                raise RuntimeError("Calibration mismatch")
            return records


def narrow(coeff,role,records):
    if role=="threshold":
        for start in range(0,len(records),10):
            diff = np.zeros(coeff.shape[1],dtype=np.int32)
            for v,w,s,subset,bit in records[start:start+10]:
                predictions = evaluate("gain",coeff,(v,w,s))
                a,b,c = map(int,subset)
                diff += ((predictions==a)|(predictions==b)|(predictions==c))!=bit
            coeff = coeff[:,diff==1]
        return coeff
    diff = np.zeros(coeff.shape[1],dtype=np.int32)
    for row in records:
        value = sum(j*evaluate("gain",coeff,row[i:i+3])
                    for j,i in enumerate(range(0,len(row)-1,3),1))
        diff += value%7!=row[-1]
    return coeff[:,diff==(2 if role=="integral" else 0)]


def channels(private=False):
    salt = (PRIVATE/"channels-salt").read_text().strip() if private else "c2e-dense-2026"
    for domain,(title,_,vision,sound,_) in DOMAINS.items():
        for j in range(1 if private else 3):
            seed = sha256(f"{salt}/{domain}/{j}".encode()).hexdigest()
            rng = Random(seed)
            c = [rng.randrange(7) for _ in range(4)]+[rng.randrange(1,7),rng.randrange(1,7)]
            for role,description in VIEWS.items():
                obs = evidence(seed,c,role)
                instruction = TEMPLATE.replace("(v,w,s,output).","below.").format(
                    title=title,vision=vision,sound=sound,ranges="v,w,s are independently in 0..6.",
                    formula="a+b*v+c*w+d*s+e*v*w+f*w*s",m=7,end=6,noise=description,
                    records="\n".join("    "+" ".join(map(str,row)) for row in obs))
                yield dict(id="cx-"+domain+"-"+seed[:8]+"-"+role,family=domain,role=role,
                           seed=seed,tier="exact" if role=="direct" else "noisy",instruction=instruction),c,obs


def catalog(private=False):
    rows = list(channels(private))
    return {"queries.jsonl":jsonl(q for q,c,r in rows),
            "seeds.jsonl":jsonl(dict(id=q["id"],seed=q["seed"],recordings=r,
                                      source="Original matched instrument measurements") for q,c,r in rows),
            "rubrics.jsonl":jsonl(dict(id=q["id"],checks=CHECKS,axes=AXES,
                                      partial="Mean of 24 behavioral checks.",resolved="All checks on all inputs.")
                                   for q,c,r in rows),
            "taxonomy.json":encode(dict(version="0.4.0",track="channels",domains=list(DOMAINS),
                                         objectives=VIEWS,checks=CHECKS,axes=AXES))}
