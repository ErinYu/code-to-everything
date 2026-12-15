"""Independent small-instance enumerations, split and package audits."""
from itertools import combinations, islice
from math import comb
from tempfile import TemporaryDirectory
from contextlib import chdir
import wave
import gzip
import json
from pathlib import Path
import random
import sys
import tomllib

from .build import PUBLIC, PRIVATE, ROOT, AXES, families, JOBS
from .cut import schedule, ranges
from .studio import select, render
from .panel import register
from .seeds import digest
from .grade import verify


def powerset(n):
    return [list(s) for k in range(n+1) for s in combinations(range(n), k)]


def exhaustive(events, data):
    n = len(events)
    single, multi = [], []
    for chosen in powerset(n):
        if any(i+events[i][2] > n for i in chosen):
            continue
        active = [[events[i][0] for i in chosen if i <= t < i+events[i][2]] for t in range(n)]
        if all(len(a) < 2 for a in active):
            score = sum(events[i][1]*5+events[i][2] for i in chosen)
            fees = sum(data["cost"][events[i][0]][events[j][0]] for i, j in zip(chosen, chosen[1:]))
            single.append((fees-score, chosen))
        if all(len(a) <= 3 and len(set(a)) == len(a) for a in active):
            score = sum((events[i][1]//3)*2+events[i][2] for i in chosen)
            fees = sum(data["cost"][i][j] for a in active for i,j in combinations(a, 2))
            multi.append((fees-score, chosen))

    def report(options):
        if not options:
            return None
        value = min(options)[0]
        times = [sum(events[i][2] for i in s) for v,s in options if v==value]
        return [-value, len(times)%1000003, sum(times)%1000003, sum(t*t for t in times)%1000003]

    forced, outages = [], []
    for t in range(n):
        forced.append(report([(v,s) for v,s in single if t in s]))
        window = set(range(t, t+data["gap"]+data["rows"][t][0]))
        outages.append(report([(v,s) for v,s in single if not window.intersection(s)]))
    assert schedule(events, data) == dict(value=report(single), starts=min(single)[1],
                                          force=forced, outage=outages)
    windows = [[a,b] for a in range(n) for b in range(a+1,n+1)]
    want = [report([(v,s) for v,s in single if all(i >= a and i+events[i][2] <= b for i in s)])
            for a,b in windows]
    assert ranges(events, dict(data, windows=windows)) == want
    light, voice = data["light"], data["voice"]

    def best(x, y, k):
        feasible = sorted((v,s) for v,s in multi if sum(events[i][1] for i in s)<=x
                          and sum(events[i][2] for i in s)<=y)
        value = feasible[0][0]
        paths = [s for v,s in feasible if v==value]
        return [-value, min(len(paths), 32767), paths[k-1] if k<=len(paths) else None]

    value, _, starts = best(light, voice, 1)
    caps = [(0,0,1), (0,0,2), (light//2, voice//2, 1)] + [(light,voice,k) for k in range(1, 8)]
    assert select(events, data["cost"], light, voice, caps) == (
        value, starts, [best(*cap) for cap in caps])


def edge_checks():
    cost = [[0]*4 for _ in range(4)]
    # Fifty adjacent two-tick cues with one tick of slack.
    tied = [[0,1,2]]*101
    data = dict(cost=cost, gap=2, rows=[[0]*4]*len(tied), windows=[[0,len(tied)]])
    count = comb(51,50)
    assert ranges(tied, data) == [[350, count, 100*count, 10000*count]]
    assert schedule(tied, data)["value"] == ranges(tied, data)[0]
    # Two equal alternatives per three-tick slot. The number of plans wraps MOD.
    events = ([[0,15,2], [1,15,2], [0,1,8]])*32
    data.update(rows=[[0]*4]*len(events), windows=[[0,len(events)]])
    ways = 2**32
    report = [32*77, ways%1000003, 64*ways%1000003, 4096*ways%1000003]
    assert schedule(events, data)["value"] == report
    assert ranges(events, data) == [report]
    ranked = select([[0,3,1]]*40, cost, 60, 20, [(60,20,32767)])[2][0]
    assert ranked[:2] == [60, 32767]
    assert ranked[2] == list(next(islice(combinations(range(40),20), 32766, None)))


def media_check():
    # Independent scalar renderer with simultaneous overlapping voices and a wrapped disk.
    from PIL import Image
    import numpy as np
    events = [[0,15,7], [1,14,7], [2,13,5]]+[[3,1,1]]*5
    with TemporaryDirectory() as wd, chdir(wd):
        render(events, [0,1,2])
        with Image.open("atlas.png") as image:
            got = np.array(image)
        with wave.open("mix.wav") as f:
            audio = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").reshape(-1,2)
    q = lambda t: (8000*t+15)//30
    dry = [[0,0] for _ in range(q(8))]
    previous = {}
    for t in range(8):
        for y in range(48):
            for x in range(64):
                rgb = [8,12,20]
                for i,(lane,v,d) in enumerate(events[:3]):
                    a = t-i
                    if 0 <= a < d:
                        dx = (x-13*lane-3*i-(v+1)*a+32)%64-32
                        dy = y-7-10*lane-(a*a+v)%7
                        if dx*dx+dy*dy <= (2+v%5)**2:
                            w = 1+(v+d-a)%7
                            color = [32+13*v,40+55*lane,210-12*a]
                            rgb = [(u*(8-w)+c*w+4)//8 for u,c in zip(rgb,color)]
                prev = previous.get((x,y),[8,12,20])
                assert got[y,t*64+x].tolist() == [(3*u+c+2)//4 for u,c in zip(rgb,prev)]
                previous[x,y] = rgb
    for s in range(q(8)):
        for i,(lane,v,d) in enumerate(events[:3]):
            if q(i) <= s < q(i+d):
                h, p = s-q(i), 16+4*lane
                u = (p-4*abs((h+v)%p-p//2))*v*min(32,h+1,q(i+d)-s)
                for c,pan in enumerate((4-lane,lane+1)):
                    dry[s][c] += u*pan//2
        for c in range(2):
            echo = 0 if s<137 else dry[s-137][c]//3
            assert audio[s,c] == max(-32768,min(32767,dry[s][c]+echo))


def audit(dest, private):
    queries = verify(dest)
    groups = families(private)
    assert len(groups) == (4 if private else 8)
    prior = set(json.loads((ROOT/"data/v0.2/splits.json").read_text())["public_dev"])
    assert not prior.intersection(f.key for f in groups)
    assert {(f.key, r) for f in groups for r in JOBS} == {(q["family"], q["role"]) for q in queries}
    assert len(queries) == len(groups)*3 == len({q["instruction"] for q in queries})
    assert len({(dest/"tasks"/q["id"]/"solution/reference.py").read_bytes() for q in queries}) == len(queries)
    for q in queries:
        root = dest/"tasks"/q["id"]
        assert set(p.name for p in (root/"environment").iterdir()) == {
            "requirements.txt", "smoke.py", "example.json", "Dockerfile", "docker-compose.yaml"}
        assert (root/"instruction.md").read_text() == q["instruction"]
        config = tomllib.loads((root/"task.toml").read_text())
        assert config["verifier"]["environment_mode"] == "separate"
        assert config["agent"]["user"] == "agent" and config["artifacts"][0]["source"] == "/app/main.py"
        cases = json.loads(gzip.decompress((root/"tests/cases.json.gz").read_bytes()))
        assert [c["axis"] for c in cases] == list(AXES)
        assert len({json.dumps(c["expected"]) for c in cases}) == len(cases)
        control, a, b, ab = [c["input"] for c in cases[:4]]
        assert a["gain"] != control["gain"] and b["gap"] != control["gap"]
        assert a == dict(control, gain=a["gain"]) and b == dict(control, gap=b["gap"])
        assert ab == dict(a, gap=b["gap"])
        if q["role"] != "replay":
            assert cases[5]["input"]["panel"] is None
            for idx in (0,4):
                panel = cases[idx]["input"]["panel"]
                assert panel["errors"] == (1 if q["tier"]=="dense" else 6)*int(idx==4)
                wiring = register(panel)
                p = panel["radix"]
                powers = [p**k for k in range(panel["width"])]
                def apply(x):
                    return sum(place*((wiring[0]//place + sum(
                        ((x//a)%p)*(v//place-wiring[0]//place)
                        for a,v in zip(powers,wiring[1:])))%p) for place in powers)
                projected = set(map(apply, panel["markers"]))
                assert len(projected) == len(panel["markers"])
                assert len(projected.symmetric_difference(panel["readings"])) == 2*panel["errors"]
    print("Verified", len(queries), "tasks and", len(queries)*len(AXES), "independent runs")


def main():
    if not __debug__:
        raise SystemExit("Use assertions")
    rng = random.Random(1303)
    edge_checks()
    media_check()
    for _ in range(240):
        n = rng.randrange(2, 11)
        x = dict(light=rng.randint(0,18), voice=rng.randint(0,16),
                 rows=[[rng.randrange(5)]*4 for _ in range(n)], gap=rng.randrange(2, 6),
                 cost=[[rng.randrange(16) for _ in range(4)] for _ in range(4)])
        exhaustive([(rng.randrange(4), rng.randrange(1, 5), rng.randrange(1, 6)) for _ in range(n)], x)
    audit(PUBLIC, False)
    if "--private" in sys.argv:
        sealed = (ROOT/"data/v0.3/holdout.sha256").read_text().split()[0]
        assert digest((PRIVATE/"harbor/manifest.json").read_bytes()) == sealed
        audit(PRIVATE/"harbor", True)
        dev, test = families(), families(True)
        for attr in ("key", "code", "spec"):
            assert not {getattr(f, attr) for f in dev}.intersection(getattr(f, attr) for f in test)
        public = b"\n".join(p.read_bytes() for p in PUBLIC.rglob("*") if p.is_file())
        for f in test:
            assert f.title.encode() not in public and f.code.encode() not in public
    print("240 exhaustive optimization checks passed")


if __name__ == "__main__":
    main()
