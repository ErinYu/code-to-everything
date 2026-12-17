"""Decode original sensor tapes, run the controller and render its audit trace."""
import base64
from hashlib import sha256
from io import BytesIO
import json
import struct
import wave
from PIL import Image


def decode_tape(data):
    image = Image.open(BytesIO(base64.b64decode(data["png"])))
    with wave.open(BytesIO(base64.b64decode(data["wav"])), "rb") as f:
        frames = list(struct.iter_unpack("<hh",f.readframes(64)))
    readings = []
    for i in range(8):
        left,right = zip(*frames[8*i:8*i+8])
        def pixel(j,k,d):
            return image.getpixel((j,8*i+k))[d]
        v,w = sensors(pixel,left,right)
        readings.append([v ^ (2*data["gain"]),w ^ data["gap"]])
    return readings


def render(readings, certificate):
    codes = [sha256(json.dumps(row,separators=(",",":")).encode()).digest()
             for row in certificate]
    pic = Image.new("RGB",(512,48))
    pixels = pic.load()
    for i,(v,w) in enumerate(readings):
        for q in range(48):
            for p in range(64):
                j = p//4+16*(q//24)
                red = codes[i][j]
                pixels[i*64+p,q] = red,codes[i-1][(j+1)%32],(red+17*v+29*w+q)%256
    pic.save("atlas.png")
    raw = bytearray()
    for s in range(2133):
        k,f = divmod(30*s,8000)
        for c in (0,1):
            levels = [100*(pixels[i*64+(s+7*c)%64,(s//11)%48][2]-128)+codes[i][(s+c)%32]
                      for i in (k,(k+1)%8)]
            raw.extend(struct.pack("<h",levels[0]+(levels[1]-levels[0])*f//8000))
    with wave.open("mix.wav","wb") as out:
        out.setparams((2,2,8000,2133,"NONE",""))
        out.writeframes(raw)


def solve(data):
    evidence = decode_tape(data)
    events = [[[[step(i,h,x,u,v,w) for u in range(3)] for x in range(5)] for h in range(8)]
              for i,(v,w) in enumerate(evidence)]
    decision,certificate = plan(data,events)
    render(evidence,certificate)
    return dict(evidence=evidence, events=events, decision=decision, certificate=certificate)
