"""Independent checks on controller identifiability, compilation and paired test equality."""
from argparse import ArgumentParser
import gzip
from hashlib import sha256
import json

from benchmark.v03.grade import verify
from . import channels, firmware
from .catalog import DATA, root
from .chip import compile_chip
from .hardware import location


def test_language():
    for body in ("other", "v**s", "v+w if s else w", "v[0]", "int(s)", "256", "v+"*97+"w"):
        try:
            compile_chip("def tick(v,w,s):\n    return "+body)
        except ValueError:
            continue
        raise AssertionError("Unexpectedly accepted expression")
    assert compile_chip("def tick(v,w,s): return -v//w+s")(3,2,1)==-1


def check(private):
    seen = set()
    paired = {}
    for matched in (False,True):
        dest = location(private,matched)
        qs = verify(dest)
        expected = list(channels.channels(private) if matched else firmware.chips(private))
        for q,(ref,coeff,rows) in zip(qs,expected,strict=True):
            assert q==ref
            task = dest/"tasks"/q["id"]
            role = "gain" if matched else q["role"]
            modulus = firmware.CHIPS[role][1]
            func = compile_chip((task/"solution/reference.py").read_bytes())
            points = firmware.points(role)
            actual = tuple(func(*p)%modulus for p in points)
            assert list(actual)==firmware.truth(role,coeff)
            cases = (task/"tests/cases.json.gz").read_bytes()
            raw = json.loads(gzip.decompress(cases))
            assert [c["axis"] for c in raw]==firmware.AXES
            assert sorted(tuple(p) for c in raw for p in c["input"]["sweep"])==points
            if matched:
                if q["seed"] in paired:
                    assert paired[q["seed"]]==(actual,cases)
                    continue
                paired[q["seed"]]=(actual,cases)
            else:
                assert sum(func(*row[:3])%modulus!=row[3] for row in rows)==firmware.CHIPS[role][3]
            if actual in seen:
                raise ValueError("Repeated controller outside matched comparison")
            seen.add(actual)
        print(len(qs),"tasks verified", "with matched inputs" if matched else "from calibration records")
    return seen


def fingerprints(private):
    return {label:sha256((path/"manifest.json").read_bytes()).hexdigest() for label,path in [
        ("planning",root(private)), ("firmware",location(private)), ("channels",location(private,True))]}


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true")
    args=p.parse_args()
    test_language()
    public = check(False)
    if args.private:
        assert public.isdisjoint(check(True))
        if fingerprints(True)!=json.loads((DATA/"holdout.json").read_bytes()):
            raise ValueError("Different private split")
    print(fingerprints(args.private))
