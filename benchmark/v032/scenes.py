"""Small, exact games. Encode desired physical edges as audiovisual recordings."""
import base64
from functools import lru_cache
from io import BytesIO
from itertools import product
from random import Random
import struct
import wave

from PIL import Image
from .stage import mix
from .patch import board


@lru_cache(maxsize=None)
def inverse(wires, gates, step, s, u):
    device = dict(wires=wires, gates=gates, step=step)
    out = {}
    for bits in product((0, 1), repeat=6):
        shift, *event = mix(device, bits, s, u, 0, 0)
        out[(*event, bits[wires[-1]])] = (shift, bits)
    if len(out) != 64:
        raise ValueError("Mixer lost information")
    return out


def film(tiles, rng, patch):
    """Equal-energy diagonals and zero-sum blocks exercise strict comparisons."""
    pic = Image.new("RGB", (8, len(tiles)*8))
    pcm = BytesIO()
    with wave.open(pcm, "wb") as stream:
        stream.setparams((2, 2, 8000, 0, "NONE", ""))
        for k, bits in enumerate(tiles):
            logical = list(bits)+[rng.getrandbits(1), rng.getrandbits(1)]
            logical[0] ^= logical[6] & logical[3]
            logical[1] ^= logical[7] & logical[4]
            tile = [logical[patch.index(i)] for i in range(8)]
            offsets = [rng.randint(1, 45) if bit else -rng.randint(0, 4)*9 for bit in tile]
            for y in range(8):
                bg = [rng.randint(60, 190) for _ in range(3)]
                for x in range(8):
                    if x == y:
                        color = tuple(bg[j]+offsets[j] for j in range(3))
                    elif x+y == 7:
                        color = tuple(bg)
                    else:
                        color = tuple(rng.randrange(256) for _ in range(3))
                    if (x, y) == (1, 0):
                        color = (color[0] & 254 | tile[6], color[1], color[2])
                    pic.putpixel((x, 8*k+y), color)
                alt = (-1)**y*offsets[5]*100
                # Mean-zero, common-mode noise carries the eighth feed.
                if y % 4 == 0:
                    amplitude = 2*rng.randrange(10)+tile[7]
                common = (-1)**(y//2)*amplitude
                stream.writeframesraw(struct.pack("<hh", offsets[3]*40+alt+common,
                                                  offsets[4]*40-alt+common))
    png = BytesIO()
    pic.save(png, "PNG", compress_level=0)
    return tuple(base64.b64encode(s.getvalue()).decode("ascii") for s in (png, pcm))


def fixture(n, index, role):
    """Adversarial examples. Some runs can postpone a lone fault arbitrarily."""
    for s in range(n):
        for u in range(2):
            if index == 0:
                # Reaching the sink discharges the only outstanding flash.
                yield [s, u, s, 0, 0, 0, 0, 0]
                if s == 0:
                    yield [s, u, 1, 1, 0, 1, 0, 0]
            elif index == 1:
                # Alternating commands, with a constant observation.
                hit = int(u != s % 2)
                yield [s, u, u, hit, hit, 1-hit, 0, 0] if role == "beacon" else [
                    s, u, u, 1, hit if role != "canon" else 1, 1-hit if role == "fade" else hit, 0, 0]
            elif index == 2:
                # Two disjoint recurrent classes with indistinguishable histories.
                yield [s, u, s, s % 2, 1-s % 2, 0, 0, 0]
            elif index == 3:
                # Any static command can be defeated after an unobserved jump.
                for z in range(min(3, n)):
                    ok = int(u == s % 2)
                    yield [s, u, z, 1, ok if role != "canon" else 1,
                           1-ok if role == "fade" else ok, z//2, (z//2) ^ (z % 2)]


def game(rng, n, density, view):
    for s in range(n):
        for u in range(2):
            for _ in range(1+int(rng.random() < density)):
                z = rng.randrange(n)
                v, a, c, x, y = [rng.getrandbits(1) for _ in range(5)]
                if view == 0:
                    x = y = 0
                elif view == 1:
                    x, y = z % 2, z//2
                elif view == 2:
                    x = s % 2
                    y = z % 2
                yield [s, u, z, v, a, c, x, y]


def instance(device, q, axis):
    variant = "paired" if axis in ("base", "A", "B", "AB") else axis
    rng = Random(q["seed"]+"/"+variant)
    n = {"paired": 3, "alias": 4, "boundary": 2, "memory": 4, "remix": 4, "sample": 2}[variant]
    rows, tiles = [], []
    for i in range(8):
        if variant in ("boundary", "memory") and i < 4:
            edges = fixture(n, i, q["role"])
        else:
            view = 0 if variant == "alias" else (i % 5)
            edges = game(rng, n, (0, .2, .55, .9)[(i+i//4) % 4], view)
        take = []
        for s, u, z, *flags in edges:
            enc = inverse(tuple(device["wires"]), tuple(device["gates"]), device["step"], s, u)
            delta, bits = enc[(*flags, rng.getrandbits(1))]
            take.append([s, u, (z-delta) % n, len(tiles)])
            tiles.append(bits)
        rng.shuffle(take)
        rows.append(take)
    png, wav = film(tiles, rng, board(q["seed"], q["tier"])[0])
    return dict(n=n, rows=rows, png=png, wav=wav,
                gain=int(axis in ("A", "AB", "remix")), gap=int(axis in ("B", "AB", "remix")))
