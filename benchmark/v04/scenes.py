"""Synthetic recordings. No response-dependent generation."""
import base64
import io
from random import Random
import wave
import struct
from PIL import Image


def capture(rng, axis):
    pixels = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(512)]
    sounds = [(rng.randrange(-32768,32768),rng.randrange(-32768,32768)) for _ in range(64)]
    if axis == "ties":
        pixels[:256] = [(73,73,73)]*256
        sounds[16:48] = [(0,0)]*32
    if axis == "boundary":
        pixels = [(255*(j%2),0,255) for j in range(512)]
        sounds = [(-32768,32767) if j%2 else (32767,-32768) for j in range(64)]
    if axis == "shift":
        sounds = sounds[3:]+sounds[:3]
    raw = io.BytesIO()
    pic = Image.new("RGB",(8,64))
    pic.putdata(pixels)
    pic.save(raw, format="PNG")
    buf = io.BytesIO()
    with wave.open(buf,"wb") as out:
        out.setparams((2,2,8000,64,"NONE",""))
        out.writeframes(b"".join(struct.pack("<hh",*s) for s in sounds))
    return dict(png=base64.b64encode(raw.getvalue()).decode(),
                wav=base64.b64encode(buf.getvalue()).decode())


def instance(q, axis):
    base = axis in ("base","A","B","AB")
    rng = Random(q["seed"]+("/base" if base else "/"+axis))
    n = 8 if q["role"]=="cycle" else 5
    rows = [[rng.randrange(n),rng.randrange(3),rng.randrange(1,6)] for _ in range(8)]
    cycles = {"sample":1,"ties":2,"boundary":1,"transfer":4,"shift":3}.get(axis,2)
    data = dict(rows=rows, start=rng.randrange(5), switch=rng.randrange(1,4), cycles=cycles,
                quota=cycles*2, depth=2, fuel=rng.randrange(2,5),
                gain=int(axis in ("A","AB","transfer","shift")), gap=int(axis in ("B","AB","transfer")),
                **capture(rng,axis))
    if axis=="sample":
        data.update(depth=1)
    if axis=="ties":
        data.update(switch=0, quota=3)
        for row in rows:
            row[2]=1
    if axis=="boundary":
        data.update(switch=3,start=0,fuel=0,quota=5,depth=1)
    if axis=="shift":
        data.update(quota=7,depth=3,fuel=1)
    if axis=="transfer":
        data.update(depth=4,quota=9,fuel=4,switch=2)
    return data
