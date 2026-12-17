"""Build the firmware track. Test behavior over every input, with no coefficient check."""
import argparse
import json
import os
from random import Random

from benchmark.v03 import build as harbor
from benchmark.v03.verifier import canonical, digest
from .catalog import HERE, ROOT, DATA, PRIVATE, VERSION
from .chip import compile_chip, simulate
from .firmware import AXES, CHIPS, chips, catalog, points, source, evaluate
from . import channels
from .scenes import capture

ARCHIVE = "code2everything-firmware-v0.4.zip"


def location(private,matched=False):
    track = "channels" if matched else "firmware"
    return PRIVATE/track/"harbor" if private else ROOT/("output/harbor-v04-"+track)


def recording(q,axis):
    role = q["role"]
    m = CHIPS[role][1]
    domain = points(role)
    Random(q["seed"]+role).shuffle(domain)
    if axis=="sample":
        sweep = domain[:2]
    else:
        sweep = domain[AXES.index(axis)::len(AXES)]
    seed = "base" if axis in AXES[:4] else axis
    rng = Random(q["seed"]+seed+role)
    data = dict(modulus=m,sweep=sweep,reset=rng.randrange(m),camera=int(axis in ("camera","both")),
                microphone=int(axis in ("microphone","both")),
                **capture(rng,{"silent":"ties","contrast":"boundary","lag":"shift"}.get(axis,axis)))
    return data


def expected(data,role,coeff):
    results = simulate(data,lambda *p:evaluate(role,coeff,p))
    return {k:digest(canonical(v)) for k,v in results.items()}


def engine():
    code = (harbor.HERE/"verifier.py").read_text()
    intro = code.split("def unique(")[0]
    logic = (HERE/"chip.py").read_text()
    inspect = """
def execute(source,case):
    values=simulate(case["input"],compile_chip(source))
    return {k:digest(canonical(v)) for k,v in values.items()}
"""
    pre = intro+logic+inspect
    return pre,pre+"\n\ndef main():"+code.split("def main():",1)[1]


def task(q,coeff,spec):
    script = source(q["role"],coeff)
    tick = compile_chip(script)
    for v,w,s in points(q["role"]):
        if tick(v,w,s)%CHIPS[q["role"]][1]!=evaluate(q["role"],coeff,(v,w,s)):
            raise ValueError("Compiler and reference disagree")
    cases = []
    for axis in AXES:
        data = recording(q,axis)
        cases.append(dict(axis=axis,input=data,expected=expected(data,q["role"],coeff)))
    example = recording(q,"sample")
    sample = expected(example,q["role"],coeff)
    cfg = harbor.config(q).replace('version = "0.3.0"',f'version = "{VERSION}"')
    _,files = harbor.package_task(q,spec,cases,example,sample,script,cfg)
    prefix,code = engine()
    smoke = prefix+f"""
expected = {sample!r}
actual = execute(Path('main.py').read_bytes(),dict(input=json.loads(Path('example.json').read_bytes())))
print({{k:actual[k]==v for k,v in expected.items()}})
sys.exit(0 if actual==expected else 1)
"""
    files["environment/smoke.py"] = smoke.encode()
    files["tests/verifier.py"] = code.encode()
    return files


def build(private,check,matched=False):
    if private:
        os.umask(0o077)
    track = "channels" if matched else "firmware"
    catalog_dir = (PRIVATE/"catalog" if private else DATA)/track
    files = {}
    dataset = channels.catalog(private) if matched else catalog(private)
    for name,blob in dataset.items():
        if not private and not check:
            catalog_dir.mkdir(parents=True,exist_ok=True)
            (catalog_dir/name).write_bytes(blob)
        if blob!=(catalog_dir/name).read_bytes():
            raise ValueError("Changed firmware catalog")
        files["catalog/"+name]=blob
    rows = list(channels.channels(private) if matched else chips(private))
    specs = list(map(json.loads,files["catalog/rubrics.jsonl"].splitlines()))
    for (q,coeff,obs),spec in zip(rows,specs,strict=True):
        # The three views use exactly the same coefficient family and recordings.
        if matched:
            payload = task(dict(q,role="gain"),coeff,spec)
            payload["task.toml"] = harbor.config(q).replace('version = "0.3.0"',f'version = "{VERSION}"').encode()
        else:
            payload = task(q,coeff,spec)
        files.update({"tasks/"+q["id"]+"/"+k:v for k,v in payload.items()})
    files["INDEX.md"]=("# Controller synthesis\n\nRun `harbor run -p tasks -a oracle -n 2` with Docker. "
                       "Expose only the instruction and environment for each task to the solver.\n").encode()
    files["manifest.json"]=harbor.encode(dict(count=len(rows),files={k:digest(v) for k,v in files.items()}))
    dest = location(private,matched)
    harbor.materialize(files,dest,check,ARCHIVE.replace("firmware",track))
    if not check:
        for folder in (dest/"tasks").glob("*/solution"):
            folder.chmod(0o755)
            (folder/"reference.py").chmod(0o644)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",action="store_true")
    p.add_argument("--check",action="store_true")
    p.add_argument("--channels",action="store_true")
    args=p.parse_args()
    build(args.private,args.check,args.channels)
