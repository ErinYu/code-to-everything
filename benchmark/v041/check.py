"""Check calibration uniqueness and the effect of wiring on real audio blocks."""
import argparse
import base64
import gzip
from io import BytesIO
from itertools import permutations
import json
import wave

import numpy as np
from benchmark.v03.grade import verify
from benchmark.v03.verifier import canonical, digest
from benchmark.v032.patch import read_patch
from benchmark.v04.build import reference
from .build import AXES, DOMAINS, ROLES, root, tasks


def infer(readings, tier, candidates):
    """Use an independent 40320-way search over vectorized incidence matrices."""
    errors = np.zeros(len(candidates),dtype=np.uint8)
    for k,(lit,live,value) in enumerate(readings,1):
        allowed = np.zeros(8,dtype=np.uint8)
        allowed[live] = 1
        count = allowed[candidates[:,lit]].sum(axis=1)
        if tier=="partial":
            candidates = candidates[count==value]
        else:
            errors += count%2!=value
            if k%10==0:
                candidates = candidates[errors==1]
                errors = np.zeros(len(candidates),dtype=np.uint8)
    if len(candidates)!=1:
        raise ValueError("Calibration is ambiguous or impossible")
    return candidates[0].tolist()


def reorder(data,patch):
    """Physically reorder the recording so that v0.4 needs no lookup table."""
    with wave.open(BytesIO(base64.b64decode(data["wav"])),"rb") as f:
        params=f.getparams()
        blocks=[f.readframes(8) for _ in range(8)]
    buf = BytesIO()
    with wave.open(buf,"wb") as f:
        f.setparams(params)
        f.writeframes(b"".join(blocks[j] for j in patch))
    return dict(data,wav=base64.b64encode(buf.getvalue()).decode())


def check(private=False):
    dest = root(private)
    queries = verify(dest)
    assert len(queries)==len(set(q["id"] for q in queries))==(18 if private else 54)
    assert len({q["instruction"] for q in queries})==len(queries)
    for domain in DOMAINS:
        for role in ROLES:
            group = [q for q in queries if q["family"]==domain and q["role"]==role]
            assert len(group)==(1 if private else 3)
            if not private:
                assert sum(q["tier"]=="phase" for q in group)==2
    for role in ROLES:
        assert sum(q["tier"]=="phase" and q["role"]==role for q in queries)==(4 if private else 12)
    mappings = set()
    candidates = np.array(list(permutations(range(8))),dtype=np.uint8)
    for q,(device,expected,spec,rows) in zip(queries,tasks(private),strict=True):
        assert q==expected
        task = dest/"tasks"/q["id"]
        patch = infer(rows,q["tier"],candidates)
        assert patch==read_patch((task/"solution/reference.py").read_bytes())
        assert tuple(patch) not in mappings
        mappings.add(tuple(patch))
        cases = json.loads(gzip.decompress((task/"tests/cases.json.gz").read_bytes()))
        assert [c["axis"] for c in cases]==AXES
        assert spec==json.loads((task/"tests/rubric.json").read_bytes())
        env = {"__name__":"independent_alignment"}
        exec(compile(reference(device,q["role"]),"v04.py","exec"),env)
        affected = 0
        for c in cases:
            data = c["input"]
            decoded = env["decode_tape"](reorder(data,patch))
            assert digest(canonical(decoded))==c["expected"]["evidence"]
            assert digest(canonical(patch))==c["expected"]["patch"]
            affected += decoded!=env["decode_tape"](data)
        if not affected:
            raise ValueError("Identity wiring makes no difference")
    print(len(queries),"unique calibration records,",8*len(queries),"alignment checks")
    return mappings


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true",help="Also check held-out tasks and split separation")
    args=p.parse_args()
    dev=check()
    if args.private:
        assert dev.isdisjoint(check(True))
