"""An independent behavioral track for controller synthesis under noisy evidence."""
from hashlib import sha256
from itertools import product
from random import Random
import numpy as np

from .catalog import DOMAINS, PRIVATE
from benchmark.v03.build import encode, jsonl

CHIPS = {
    "gain": ("Bilinear gain control", 7, 6, 0,
             "a+b*v+c*w+d*s+e*v*w+f*w*s"),
    "relay": ("Binary coincidence detector", 2, 10, 1,
              "a+b*x+c*y+d*z+e*q+f*s+g*x*z+h*y*q+j*x*s+k*z*s"),
    "curve": ("Nonlinear feedback", 7, 5, 1,
              "(v+a*w+b*s+c)*(v+a*w+b*s+c)+d*s+e"),
}
AXES = ["base","camera","microphone","both","silent","contrast","lag","restart"]
CHECKS = ["sweep","response","trajectory"]
TEMPLATE = """# Commission a streaming feedback controller for {title}

The fixed sensor front end has already quantized {vision} into v and
{sound} into w. Feedback register s is the previous output. Synthesize
the device update law from recorded one-tick resets (v,w,s,output).
{ranges}
The reference law belongs to this family, reducing its result modulo {m}:
    {formula}
Every unknown coefficient is an integer from 0 through {end}.
{noise}
These records determine a unique behavior in the given family.
{records}

Write /app/main.py as a Python 3.11 hardware description. The entire file
must consist of one function def tick(v,w,s): with a single return expression.
The chip reduces the returned integer modulo {m} automatically. Any equivalent
implementation is fine. Available syntax is v,w,s, decimal integer constants
0..255, parentheses, unary minus and binary + - * % // & | ^ with Python
precedence. No other syntax, assignments, calls, comparisons, imports or
lookups. At most 96 arithmetic or bitwise operations. Each intermediate
must fit a signed 63-bit integer. This is a combinational controller, so
there is no interpreter running on the device. The compiler parses source
without importing it.

From /app run python smoke.py to simulate a short public recording.
The evaluator checks the full finite input space and unseen synchronized
recordings with sensor edits. It tests independent one-step responses and
the entire recurrent trace, updating s after each sample. Every output must
match. There are no style points and no particular coefficient spelling is required."""


def points(role):
    return list(product(range(4),range(4),range(2))) if role=="relay" else list(product(range(7),repeat=3))


def evaluate(role,coeff,point):
    v,w,s = point
    if role=="gain":
        a,b,c,d,e,f = coeff
        return (a+b*v+c*w+d*s+e*v*w+f*w*s)%7
    if role=="relay":
        x,y,z,q = v%2,v//2,w%2,w//2
        return sum(c*t for c,t in zip(coeff,(1,x,y,z,q,s,x*z,y*q,x*s,z*s)))%2
    a,b,c,d,e = coeff
    return ((v+a*w+b*s+c)**2+d*s+e)%7


def truth(role,coeff):
    return [evaluate(role,coeff,p) for p in points(role)]


def samples(role,rng,coeff):
    _,m,n,errors,_ = CHIPS[role]
    if role=="gain":
        tests = [(0,0,0),(1,0,0),(0,1,0),(0,0,1),(1,1,0),(0,1,1)]
        return [list(p)+[evaluate(role,coeff,p)] for p in tests]
    choices = np.array(list(product(range(m),repeat=n)),dtype=np.int64).T
    while True:
        tests = rng.sample(points(role),17 if role=="relay" else 12)
        bad = rng.randrange(len(tests))
        distances = np.zeros(choices.shape[1],dtype=np.int64)
        rows = []
        for i,p in enumerate(tests):
            out = (evaluate(role,coeff,p)+(rng.randrange(1,m) if i==bad else 0))%m
            distances += evaluate(role,choices,p)!=out
            rows.append(list(p)+[out])
        if np.count_nonzero(distances==errors)==1:
            return rows


def source(role,coeff):
    names = "abcdefghjk"
    import re
    formula = re.sub(r"\b[abcdefghjk]\b",lambda hit:str(coeff[names.index(hit[0])]),CHIPS[role][-1])
    if role=="relay":
        bit = dict(x="(v%2)",y="(v//2)",z="(w%2)",q="(w//2)")
        formula = re.sub(r"\b[xyzq]\b",lambda hit:bit[hit[0]],formula)
    return "def tick(v,w,s):\n    return ("+formula+")\n"


def chips(private=False):
    salt = (PRIVATE/"firmware-salt").read_text().strip() if private else "mix-v04-commission"
    for domain,(title,state,vision,sound,action) in DOMAINS.items():
        for j in range(1 if private else 3):
            seed = sha256(f"{salt}/{domain}/{j}".encode()).hexdigest()
            for role,(label,m,n,errors,formula) in CHIPS.items():
                rng = Random(seed+"/"+role)
                while True:
                    coeff = [rng.randrange(m) for _ in range(n)]
                    if role=="gain" and all(coeff[-2:]):
                        break
                    if role=="relay" and sum(coeff[6:])>=2 and 4<=sum(coeff)<=7:
                        break
                    if role=="curve" and all(coeff[:2]):
                        break
                rows = samples(role,rng,coeff)
                key = "cf-"+domain+"-"+seed[:8]+"-"+role
                ranges = ("v and w are in 0..3 and s is 0 or 1. Define x=v%2, y=v//2, z=w%2 and q=w//2."
                          if role=="relay" else "v,w,s are all independently in 0..6.")
                prompt = TEMPLATE.format(title=title,vision=vision,sound=sound,ranges=ranges,m=m,end=m-1,
                    formula=formula,noise=("Exactly one recorded output is wrong. Its position is unknown."
                                            if errors else "All six readings are accurate."),
                    records="\n".join("    "+" ".join(map(str,r)) for r in rows))
                q = dict(id=key,family=domain,seed=seed,role=role,tier="noisy" if errors else "clean",
                         instruction=prompt)
                yield q,coeff,rows


def catalog(private=False):
    rows = list(chips(private))
    return {"queries.jsonl":jsonl(q for q,_,_ in rows),
            "seeds.jsonl":jsonl(dict(id=q["id"],seed=q["seed"],recordings=obs,
                                      source="Original controller calibration") for q,_,obs in rows),
            "rubrics.jsonl":jsonl(dict(id=q["id"],checks=CHECKS,axes=AXES,
                partial="Mean of 24 behavioral checks.",resolved="All checks on all inputs.") for q,_,_ in rows),
            "taxonomy.json":encode(dict(version="0.4.0",track="firmware",
                domains=list(DOMAINS),objectives={k:dict(name=v[0],modulus=v[1],errors=v[3],law=v[4])
                                                 for k,v in CHIPS.items()},checks=CHECKS,axes=AXES))}
