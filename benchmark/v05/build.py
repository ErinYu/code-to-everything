"""Generate Harbor tasks from fresh synthetic routing boards."""

from pathlib import Path
from random import Random

from benchmark.v03.verifier import canonical, digest

from . import lab
from .contract import FAMILIES, names
from .evidence import board, captures, pack, render_prompt, routes
from .identify import recover

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data/v0.5"
PUBLIC = ROOT / "output/harbor-v05"
PRIVATE = ROOT / "runs/v05-private"
ARCHIVE = "code2everything-v0.5.zip"
VERSION = "0.5.0"


def install(seed, family):
    """Retry underdetermined synthetic rigs, never select by a model response."""
    words, edits = routes(seed, family)
    noise = FAMILIES[family][-1]
    for attempt in range(512):
        pr = {n: board(Random(f"{seed}/board/{n}/{attempt}")) for n in names(family)}
        try:
            data = captures(seed, family, pr, words)
            inferred = recover(data, seed, family, noise)
        except ValueError:
            continue
        assert inferred == pr
        if any(lab.calibrate(pr, data, metadata(family, words)).values()):
            raise AssertionError("Reference fails calibration")
        return pr, data, attempt
    raise ValueError("Could not uniquely identify installation")


def metadata(family, words):
    from .contract import LOOSE, PAIRED, POOL

    meta = dict(errors=FAMILIES[family][-1])
    from .contract import SPLIT

    if family in SPLIT:
        meta["split"] = True
    if family in LOOSE:
        meta["loose"] = True
    if family in POOL:
        meta["pool"] = True
    if family in PAIRED:
        meta["paired"] = True
    if FAMILIES[family][1] in ("crosstalk", "recorder"):
        meta["mixed"] = words[2:]
    if FAMILIES[family][1] == "recorder":
        meta["boards"] = "ABCD"
    return meta


def visible(seed, family):
    program, data, attempt = install(seed, family)
    files = pack(data)
    files["lab.py"] = (HERE / "lab.py").read_bytes()
    words, edits = routes(seed, family)
    files["mode.json"] = canonical(metadata(family, words))
    return program, render_prompt(family, words), files, attempt


def identifier(seed, family):
    return f"av5-{family}-{seed[:10]}"


def trial(family, index):
    seed = digest(f"dev-c2e-v05/{family}/{index}".encode())
    return seed, identifier(seed, family)
