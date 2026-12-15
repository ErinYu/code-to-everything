"""Cross-check routing, cycle ranks, periodic samples, isolation and case matching."""
import argparse
from collections import Counter
from contextlib import chdir
from itertools import combinations, islice, product
import gzip
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import tomllib
import wave
from zipfile import ZipFile

from benchmark.v03.grade import verify
from benchmark.v03.seeds import families as old_families
from .build import ARCHIVE, DATA
from .contracts import JOBS, CHECKS
from .encore import cycle_select
from .media import render
from .seeds import ROOT, PUBLIC, PRIVATE, AXES, FACTORS, digest, families
from .splice import route


def check_route(rng):
    n = rng.randint(1,8)
    offers = [rng.sample(range(4),rng.randint(1,4)) for _ in range(n)]
    fees = [[rng.randrange(4) for _ in range(4)] for _ in range(n)]
    witness = [rng.choice(o) for o in offers]
    quota = [witness.count(j) for j in range(4)]
    actual = route(fees,offers,quota)
    options = [(sum(fees[t][j] for t,j in enumerate(path)),path)
               for path in product(*offers) if [path.count(j) for j in range(4)]==quota]
    best,canonical = min(options)
    assert actual["cost"]==best and actual["route"]==list(canonical)
    for k in ("forced","locked"):
        for i in range(n):
            for j in range(4):
                want = min((v for v,u in options if u[i]==j and
                            (k=="forced" or u[:i]==canonical[:i])),default=None)
                assert actual[k][i][j]==want


def check_cycle(rng):
    n = rng.randint(8,10)
    events = [(rng.randrange(4),rng.randint(1,7),rng.randint(1,8)) for _ in range(n)]
    cost = [[rng.randrange(4) for _ in range(4)] for _ in range(4)]
    light,voice = rng.randrange(1,30),rng.randrange(1,26)
    options = []
    for mask in range(1<<n):
        starts = [i for i in range(n) if (mask>>i)&1]
        if sum(i+events[i][2]>n for i in starts)>1:
            continue
        active = [[events[i][0] for i in starts if (t-i)%n<events[i][2]] for t in range(n)]
        if any(len(r)>3 or len(set(r))!=len(r) for r in active):
            continue
        value = sum(2*(events[i][1]//3)+events[i][2] for i in starts)
        fees = sum(cost[i][j] for r in active for i,j in combinations(r,2))
        options.append((fees-value,starts,sum(events[i][1] for i in starts),
                        sum(events[i][2] for i in starts)))

    def best(x,y,k):
        feasible = sorted((v,s) for v,s,u,w in options if u<=x and w<=y)
        paths = [s for v,s in feasible if v==feasible[0][0]]
        return [-feasible[0][0],len(paths),paths[k-1] if len(paths)>=k else None]

    profiles = [(light,voice,k) for k in range(1,14)]+[(0,0,1),(light//2,voice//2,2)]
    expected = list(map(lambda query:best(*query),profiles))
    got = cycle_select(events,cost,light,voice,profiles)
    assert got==(expected[0][0],expected[0][2],expected),(events,cost,got,expected)


def check_media():
    from PIL import Image
    import numpy as np
    events = [[0,15,4],[1,14,5]]+[[2,4,1]]*5+[[2,13,5]]
    starts = [0,1,7]
    with TemporaryDirectory() as tmp, chdir(tmp):
        render(events,starts)
        with Image.open("atlas.png") as image:
            atlas = np.asarray(image)
        with wave.open("mix.wav") as stream:
            pcm = np.frombuffer(stream.readframes(stream.getnframes()),"<i2").reshape(-1,2)
    q = [(8000*t+15)//30 for t in range(9)]
    dry = [[0,0] for _ in range(q[-1])]
    tiles = np.zeros((8,48,64,3),dtype=np.int32)
    tiles[:] = (8,12,20)
    for i in starts:
        lane,v,d = events[i]
        end = q[i+d] if i+d<=8 else q[-1]+q[i+d-8]
        for s in range(q[i],end):
            h,p = s-q[i],16+4*lane
            amp = (p-4*abs((h+v)%p-p//2))*v*min(32,h+1,end-s)
            for channel,pan in enumerate((4-lane,lane+1)):
                dry[s%q[-1]][channel] += amp*pan//2
        for t in range(8):
            a = (t-i)%8
            if a>=d:
                continue
            for x,y in product(range(64),range(48)):
                dx = (x-13*lane-3*i-(v+1)*a+32)%64-32
                dy = y-7-10*lane-(a*a+v)%7
                if dx*dx+dy*dy<=(2+v%5)**2:
                    w = 1+(v+d-a)%7
                    for j,c in enumerate((32+13*v,40+55*lane,210-12*a)):
                        tiles[t,y,x,j] = (tiles[t,y,x,j]*(8-w)+c*w+4)//8
    for s in range(q[-1]):
        for j in range(2):
            val = dry[s][j]+dry[s-137][j]//3
            assert pcm[s,j]==min(32767,max(-32768,val))
    for t in range(8):
        assert np.array_equal(atlas[:,t*64:t*64+64],(3*tiles[t]+tiles[t-1]+2)//4)


def small_checks():
    rng = random.Random(443)
    for _ in range(1100):
        check_route(rng)
    for _ in range(300):
        check_cycle(rng)
    cost = [[0]*4 for _ in range(4)]
    result = cycle_select([[0,3,1]]*40,cost,60,20,[(60,20,32767)])
    assert result[2][0]==[60,32767,list(next(islice(combinations(range(40),20),32766,None)))]
    check_media()
    print("1100 routing and 300 cyclic enumeration checks, saturation and media passed")


def audit(private):
    root = PRIVATE/"harbor" if private else PUBLIC
    queries = verify(root)
    devices = families(private)
    assert len(devices)==(4 if private else 8)
    assert len(queries)==len(devices)*4
    assert Counter(q["role"] for q in queries)=={role:len(devices) for role in JOBS}
    assert len({q["instruction"] for q in queries})==len(queries)
    assert {q["seed"] for q in queries}=={
        json.loads(r)["id"] for r in (root/"catalog/seeds.jsonl").read_text().splitlines()}
    if private:
        assert digest((root/"manifest.json").read_bytes())==(DATA/"holdout.sha256").read_text().split()[0]
        previous = families()+old_families(True)
        for attr in ("key","spec","code"):
            assert not {getattr(f,attr) for f in devices}.intersection(getattr(f,attr) for f in previous)
        public_files = [p for base in (PUBLIC,DATA) for p in base.rglob("*") if p.is_file()]
        published = b"\n".join(p.read_bytes() for p in public_files)
        for f in devices:
            assert f.code.encode() not in published and f.spec.encode() not in published
        for q in queries:
            assert q["id"].encode() not in published and q["seed"].encode() not in published
    with ZipFile(root/ARCHIVE) as z:
        manifest = json.loads((root/"manifest.json").read_bytes())
        assert set(z.namelist())==set(manifest["files"])|{"manifest.json"}
        assert all(z.read(key)==(root/key).read_bytes() for key in z.namelist())
    total = 0
    anchors = ROOT/"output/harbor-v03/code2everything-v0.3.zip"
    for q in queries:
        job = root/"tasks"/q["id"]
        assert (job/"instruction.md").read_text()==q["instruction"]
        config = tomllib.loads((job/"task.toml").read_text())
        assert config["task"]["version"]=="0.3.1"
        assert config["agent"]["user"]=="agent" and config["verifier"]["environment_mode"]=="separate"
        assert {f.name for f in (job/"environment").iterdir()}=={
            "Dockerfile","requirements.txt","docker-compose.yaml","smoke.py","example.json"}
        assert (job/"environment/docker-compose.yaml").read_text().strip().endswith("network_mode: none")
        cases = json.loads(gzip.decompress((job/"tests/cases.json.gz").read_bytes()))
        expected_axes = AXES if q["role"]=="cut" else AXES+FACTORS
        assert tuple(c["axis"] for c in cases)==expected_axes
        assert all(set(c["expected"])==set(CHECKS[q["role"]]) for c in cases)
        total += len(cases)
        base,a,b,ab,stress,boundary = [c["input"] for c in cases[:6]]
        assert a==dict(base,gain=7) and b==dict(base,gap=5) and ab==dict(a,gap=5)
        assert base["gain"]==4 and base["gap"]==2
        assert stress["panel"]["errors"]==6 and boundary["panel"] is None
        if q["role"]=="cut":
            if not private and anchors.exists():
                with ZipFile(anchors) as prior:
                    for part in ("instruction.md","tests/cases.json.gz","solution/reference.py"):
                        assert (job/part).read_bytes()==prior.read(f"tasks/c3-{q['family']}-cut/{part}")
            continue
        assert q["tier"]=="advanced"
        for i,j in [(4,6),(0,7)]:
            first,second = cases[i],cases[j]
            assert first["expected"]["wiring"]!=second["expected"]["wiring"]
            for key in first["expected"].keys()-{"wiring"}:
                assert first["expected"][key]==second["expected"][key], (q["id"],i,j,key)
            assert second["input"]==dict(first["input"],rows=second["input"]["rows"],
                                         panel=second["input"]["panel"])
    assert total==len(devices)*30
    print(len(queries),"tasks,",total,"executions,",len(devices),"devices verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private",action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Checks require assertions")
    small_checks()
    audit(False)
    if args.private:
        audit(True)


if __name__=="__main__":
    main()
