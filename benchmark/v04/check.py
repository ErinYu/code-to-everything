"""Cross-check the dynamic programs against exhaustive small instances."""
import argparse
from collections import Counter
from functools import cache
import gzip
from itertools import product
import json
from random import Random

from benchmark.v03.grade import verify
from . import cycle, probe, shield
from .catalog import root, queries
from .contracts import AXES, CHECKS
from .scenes import instance


def cyclic(data,events):
    entries = []
    for commands in product(range(3),repeat=8):
        if commands.count(1)!=data["quota"]:
            continue
        if any(commands[i]==commands[i-1]==1 or
               sum(commands[i-j]==2 for j in range(3))>1 or
               sum(commands[i-j] for j in range(3))==0 for i in range(8)):
            continue
        cost = 0
        x = data["start"]
        for i,u in enumerate(commands):
            x,_,r = events[i][data["rows"][i][0]][x][u]
            cost += r-data["switch"]*(commands[i-1]!=u)
        if x==data["start"]:
            entries.append((cost,commands))

    def report(group):
        if not group:
            return [None,0,[]]
        top = max(v for v,c in group)
        choices = [c for v,c in group if v==top]
        return [top,len(choices),list(min(choices))]

    forced = [[[report([(v,c) for v,c in entries if c[i]==u])[:2]
                for u in range(3)]] for i in range(8)]
    assert cycle.plan(data,events)==(report(entries),forced)


def cross(groups,reduce):
    out = Counter()
    for pair in product(*(list(g.items()) for g in groups)):
        scores,counts = zip(*pair)
        out[reduce(scores)] += counts[0]*counts[-1] if len(pair)==2 else counts[0]
    return out


def feedback(data,events):
    # Count all reachable policies by the distribution of their worst total.
    @cache
    def outcomes(t,remaining,fuel,last,scenarios,first):
        if not remaining:
            return Counter({min(r for h,x,r in scenarios):1})
        total = Counter()
        for u in range(3):
            if u>fuel or (first>=0 and u!=first):
                continue
            groups = {0:[],1:[]}
            for h,x,acc in scenarios:
                z,o,r = events[t][h][x][u]
                penalty = data["switch"] if t and u!=last else 0
                groups[o].append((h,z,acc+r-penalty))
            children = [outcomes(t+1,remaining-1,min(4,fuel-u+(not u)),u,tuple(g),-1)
                        for g in groups.values() if g]
            total.update(cross(children,min))
        return total
    _,cert = shield.plan(data,events)
    for length in range(1,5):
        for first in range(3):
            dist = outcomes(0,length,data["fuel"],-1,
                            tuple((h,r[0],0) for h,r in enumerate(data["rows"])),first)
            best = max(dist,default=None)
            assert cert[length-1][first]==[best,dist[best] % shield.MOD]


def diagnosis(data,events):
    # Alternate representation. Enumerate complete policy fee histograms, no pruning.
    signatures = tuple(tuple(events[i][h][r[0]][r[1]][1] for i,r in enumerate(data["rows"]))
                       for h in range(8))

    @cache
    def hist(used,bank,forced):
        if len({s for s,k in zip(signatures,used) if k<=1})==1:
            return Counter({0:1}) if forced<0 else Counter()
        total = Counter()
        for i,r in enumerate(data["rows"]):
            if forced>=0 and i!=forced:
                continue
            children = [tuple(min(2,k+int(sig[i]!=bit)) for sig,k in zip(signatures,used))
                        for bit in [0,1]]
            if used in children:
                continue
            cost = r[2]+int(bank>=0 and bank!=i%3)*data["switch"]
            groups = [hist(child,i%3,-1) for child in children if min(child)<2]
            for worst,n in cross(groups,max).items():
                total[worst+cost]+=n
        return total
    start = (0,)*8
    total = hist(start,-1,-1)
    fee = min(total)
    cert = []
    for i in range(8):
        group = hist(start,-1,i)
        cert.append([min(group,default=-1),group[fee] % probe.MOD])
    assert probe.plan(data,events)==([fee,total[fee] % probe.MOD],cert)


def small():
    rng = Random(102)
    for n in range(36):
        data = dict(start=n%5,cycles=1,depth=1,quota=n%5,switch=n%4,fuel=n%5,
                    rows=[[rng.randrange(5),rng.randrange(3),rng.randrange(1,6)] for _ in range(8)])
        events = [[[[[rng.randrange(5),rng.randrange(2),rng.randint(-3,3)]
                     for u in range(3)] for x in range(5)] for h in range(8)] for i in range(8)]
        cyclic(data,events)
        feedback(data,events)
        for i,r in enumerate(data["rows"]):
            for h in range(8):
                events[i][h][r[0]][r[1]][1] = events[i][h%(1+n%3)][r[0]][r[1]][1]
        diagnosis(data,events)
    print("36 exhaustive cycles, 144 feedback horizons and 36 diagnostic fee distributions passed")


def audit(private):
    dest = root(private)
    tasks = verify(dest)
    assert tasks == [q for d,q in queries(private)]
    for q in tasks:
        task = dest/"tasks"/q["id"]
        cases = json.loads(gzip.decompress((task/"tests/cases.json.gz").read_bytes()))
        assert [c["axis"] for c in cases]==AXES
        for case in cases:
            assert set(case["expected"])==set(CHECKS)
            assert case["input"]==instance(q,case["axis"])
        for i,c in enumerate(cases[:4]):
            assert c["input"]==dict(cases[0]["input"],gain=i%2,gap=i//2)
        sample = json.loads((task/"environment/example.json").read_text())
        assert not any(sample==case["input"] for case in cases)
        assert {p.name for p in (task/"environment").iterdir()}=={
            "Dockerfile","requirements.txt","docker-compose.yaml","example.json","smoke.py"}
    print(len(tasks),"tasks and",8*len(tasks),"input slots verified")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true")
    args=p.parse_args()
    small()
    audit(args.private)
