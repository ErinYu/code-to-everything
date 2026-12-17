"""Diagnostic solver using only published family labels and the records in the instruction."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
from time import monotonic

import numpy as np

from .catalog import DATA, PRIVATE
from .firmware import CHIPS, source


@lru_cache(maxsize=3)
def space(modulus,n):
    return np.indices((modulus,)*n,dtype=np.int32).reshape(n,-1)


def solve(role, instruction):
    family = role if role in CHIPS else "gain"
    _,mod,n,_,_ = CHIPS[family]
    coeff = space(mod,n)
    rows = [line.split() for line in instruction.splitlines()
            if re.fullmatch(r"    [0-9]+(?: [0-9]+)+",line)]

    def predict(values):
        v,w,s = map(int,values)
        if family=="curve":
            a,b,c,d,e = coeff
            return ((a*w+b*s+v+c)**2+d*s+e)%7
        if family=="relay":
            x,y,z,q = v&1,v>>1,w&1,w>>1
            features = [1,x,y,z,q,s,x*z,y*q,x*s,z*s]
        else:
            features = [1,v,w,s,v*w,w*s]
        return np.asarray(features,dtype=np.int32) @ coeff % mod

    # Keep only candidates with exactly the specified number of discrepancies.
    step = 10 if role=="threshold" else len(rows)
    errors = {"relay":1,"curve":1,"threshold":1,"integral":2}.get(role,0)
    for offset in range(0,len(rows),step):
        missed = np.zeros(coeff.shape[1],dtype=np.int32)
        for row in rows[offset:offset+step]:
            predicted = predict(row[:3])
            if role=="integral":
                predicted = (predicted+2*predict(row[3:6])+3*predict(row[6:9]))%7
            if role=="threshold":
                predicted = np.isin(predicted,list(map(int,row[3])))
            missed += predicted!=int(row[-1])
        coeff = coeff[:,missed==errors]
    if coeff.shape[1]!=1:
        raise ValueError(f"Expected one solution, found {coeff.shape[1]}")
    return source(family,coeff[:,0].tolist())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--private",action="store_true")
    p.add_argument("--channels",action="store_true")
    args=p.parse_args()
    folder = (PRIVATE/"catalog" if args.private else DATA)/("channels" if args.channels else "firmware")
    queries = list(map(json.loads,(folder/"queries.jsonl").read_text().splitlines()))
    dest = args.out/"submissions"
    dest.mkdir(parents=True,exist_ok=False)
    start = monotonic()
    for q in queries:
        code = solve(q["role"],q["instruction"])
        (dest/(q["id"]+".py")).write_text(code)
    print(len(queries),"unique programs inferred from prompt records in",round(monotonic()-start,2),"seconds")
