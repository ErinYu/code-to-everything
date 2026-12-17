"""Independent finite checks of the infinite-path monitor, solver and recordings."""
import argparse
from contextlib import chdir
import gzip
from itertools import product
import json
from random import Random
from tempfile import TemporaryDirectory
import wave

import numpy as np
from PIL import Image

from benchmark.v03.grade import verify
from .contracts import AXES, CHECKS, JOBS
from .game import image, letters, parity, progress, stationary, viability
from .patch import board, read_patch
from .scenes import film, fixture, game
from . import stage
from .seeds import PRIVATE, PUBLIC, catalog


def violation(role, mask):
    v, a, c = (bool(mask & (1 << i)) for i in range(3))
    return {"beacon": not (v and a), "fade": c, "duet": v and not a,
            "mirror": v != a, "canon": v and a and not c}[role]


def physical_cycle(edges, word, role, mode):
    # Start from the full belief. For an infinitely repeated word each possible
    # recurrent flag set is realized by a nonempty closed walk on phase x state.
    graph = {}
    for s, u, z, v, a, c, x, y in edges:
        letter = (u, (0, x, y, 2*x+y)[mode])
        for j, expected in enumerate(word):
            if expected == letter:
                graph.setdefault((j, s), []).append((((j+1) % len(word), z), v+2*a+4*c))
    for start in graph:
        if start[0]:
            continue
        stack = [(start, 0)]
        seen = set(stack)
        while stack:
            state, flags = stack.pop()
            for dest, extra in graph.get(state, []):
                if dest == start and violation(role, flags | extra):
                    return True
                pair = dest, flags | extra
                if pair not in seen:
                    stack.append(pair)
                    seen.add(pair)
    return False


def monitor_cycle(edges, word, role, mode, n):
    groups, resets, size = letters(edges, n, role, mode)
    belief = (1 << n)-1
    forest = ((0, image(belief, resets)),)
    seen, marks = {}, []
    while (belief, forest) not in seen:
        seen[belief, forest] = len(marks)
        for u, o in word:
            if o not in groups[u]:
                return False
            raw, step, hit = groups[u][o]
            belief = image(belief, raw)
            if not belief:
                return False
            forest, p = progress(forest, step, hit, image(belief, resets), size)
            marks.append(p)
    return max(marks[seen[belief, forest]:]) % 2 == 0


def explicit_parity(owners, priorities, succ):
    """Enumerate both players' positional policies on small perfect-information games."""
    def policies(side):
        return product(*(row if owner == side else [None] for owner, row in zip(owners, succ)))

    region = set()
    for even in policies(0):
        wins = set(range(len(succ)))
        for odd in policies(1):
            for start in list(wins):
                path = []
                j = start
                while j not in path:
                    path.append(j)
                    j = (even, odd)[owners[j]][j]
                if max(priorities[i] for i in path[path.index(j):]) % 2:
                    wins.remove(start)
        region.update(wins)
    return region


def logic():
    rng = Random(320)
    for _ in range(300):
        n = rng.randrange(2, 7)
        players = [rng.randrange(2) for _ in range(n)]
        priorities = [rng.randrange(7) for _ in range(n)]
        succ = [rng.sample(range(n), 2) for _ in range(n)]
        assert parity(players, priorities, succ)[0] == explicit_parity(players, priorities, succ)
    for role in JOBS:
        for _ in range(300):
            n = rng.randrange(2, 5)
            mode = rng.randrange(4)
            edges = list(game(rng, n, rng.random(), rng.randrange(4)))
            word = [(rng.randrange(2), rng.randrange((1, 2, 2, 4)[mode]))
                    for _ in range(rng.randint(1, 5))]
            assert physical_cycle(edges, word, role, mode) == monitor_cycle(edges, word, role, mode, n)
        alternation = list(fixture(4, 1, role))
        assert viability(alternation, 4, role, 0) == [3]*15
        assert stationary(alternation, 4, role, 0) == [0]*15
        split = list(fixture(4, 3, role))
        assert [viability(split, 4, role, m)[-1] for m in range(4)] == [0, 0, 0, 3]
        if role == "fade":
            assert viability(list(fixture(4, 0, role)), 4, role, 0) == [3]*15
    print("300 enumerated parity games and", len(JOBS)*300, "periodic observation words passed")


def media():
    """Cross-check both media directions with different implementations."""
    rng = Random(923)
    bits = list(product((0, 1), repeat=6))
    for _ in range(24):
        stage.PATCH = rng.sample(range(8), 8)
        png, wav = film(bits, rng, stage.PATCH)
        assert stage.read_tape(dict(png=png, wav=wav)) == [list(x) for x in bits]
    for n in (2, 3, 4):
        cols = 2**n-1
        gen = np.random.default_rng(n)
        h = gen.integers(0, 4, size=(4, 8, cols))
        t = gen.integers(0, 33, size=h.shape)
        with TemporaryDirectory() as work, chdir(work):
            stage.render(n, h.tolist(), t.tolist())
            y, x = np.indices((48, 512))
            m, i, s = y//12, x//64, (x % 64+3*(y % 12)) % cols
            a, b = h[m, i, s], h[(m+1) % 4, (i+7) % 8, s]
            u, v = t[m, i, s], t[(m+3) % 4, (i+1) % 8, s]
            rgb = np.stack((70*a+3*b, (11*u+7*v) % 256, (53*(a ^ b)+u+v) % 256), axis=-1)
            assert np.array_equal(rgb, np.array(Image.open("atlas.png")))
            r, channel = np.indices((2133, 2))
            frame, frac = divmod(30*r, 8000)
            mode, idx = (r//17+channel) % 4, (r//7) % cols

            def level(frame):
                tile = frame % 8
                blue = rgb[12*((r//17) % 4)+r % 12, 64*tile+((r+13*channel) % 64), 2]
                return 1300*h[mode, tile, idx]-120*t[mode, tile, idx]+5*blue

            source = level(frame)
            both = source+(level(frame+1)-source)*frac//8000
            with wave.open("mix.wav", "rb") as w:
                assert w.getparams()[:4] == (2, 2, 8000, 2133)
                assert w.readframes(2133) == both.astype("<i2").tobytes()
    print("1,536 decoded tiles, RGB atlases and stereo samples passed")


def audit(private):
    root = PRIVATE/"harbor" if private else PUBLIC
    queries = verify(root)
    assert queries == [q for _, q in catalog(private)]
    for q in queries:
        task = root/"tasks"/q["id"]
        expected, _ = board(q["seed"], q["tier"])
        assert read_patch((task/"solution/reference.py").read_bytes()) == expected
        cases = json.loads(gzip.decompress((task/"tests/cases.json.gz").read_bytes()))
        assert [c["axis"] for c in cases] == list(AXES)
        base = cases[0]["input"]
        for i, c in enumerate(cases):
            data = c["input"]
            assert set(c["expected"]) == set(CHECKS)
            assert 2 <= data["n"] <= 4 and len(data["rows"]) == 8
            if i < 4:
                assert data == dict(base, gain=i % 2, gap=i//2)
            for take in data["rows"]:
                assert 4 <= len(take) <= 24
                assert {(s, u) for s, u, _, _ in take} == set(product(range(data["n"]), range(2)))
        assert not any(b"solution/" in f.read_bytes() for f in (task/"environment").glob("*"))
    print(len(queries), "tasks and", len(queries)*len(AXES), "executions verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    logic()
    media()
    audit(args.private)
