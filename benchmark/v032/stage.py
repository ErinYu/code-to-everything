"""Media interfaces for the standalone program inside each task."""
import base64
import io
import struct
import wave
from PIL import Image


def read_tape(data):
    sheet = Image.open(io.BytesIO(base64.b64decode(data["png"])))
    pixels = sheet.load()
    with wave.open(io.BytesIO(base64.b64decode(data["wav"])), "rb") as f:
        samples = list(struct.iter_unpack("<hh", f.readframes(f.getnframes())))
    bits = []
    for k in range(sheet.height//8):
        block = samples[8*k:8*k+8]
        differences = [sum(pixels[t, 8*k+t][j]-pixels[7-t, 8*k+t][j]
                           for t in range(8)) for j in range(3)]
        differences += [sum(v) for v in zip(*block)]
        differences.append(sum((l-r)*(-1)**t for t, (l, r) in enumerate(block)))
        feeds = [int(value > 0) for value in differences]
        feeds.extend((pixels[1, 8*k][0] & 1, block[0][0] & 1))
        r = [feeds[i] for i in PATCH]
        r[0] ^= r[6] & r[3]
        r[1] ^= r[7] & r[4]
        bits.append(r[:6])
    return bits


def mix(device, bits, s, u, gain, gap):
    b = [bits[j] for j in device["wires"]]
    h = b[-1]
    for i, gate in enumerate(device["gates"]):
        a, t = b[(i+1) % 5], b[(i+2) % 5]
        b[i] ^= (a, a & t, a ^ h, a | t, a & (h ^ t), (a ^ h) | t)[gate]
    v, a, c, x, y, _ = b
    v ^= gain & (x ^ u)
    a ^= gap & (y ^ (s % 2))
    c ^= (gain & a) ^ (gap & v)
    return [device["step"]*(h ^ v ^ a)+(c & u), v, a, c, x ^ (gap & a), y ^ (gain & v)]


def signals(data, device):
    bits = read_tape(data)
    output = []
    for take in data["rows"]:
        current = []
        for s, u, d, k in take:
            event = mix(device, bits[k], s, u, data["gain"], data["gap"])
            event[0] = (event[0]+d) % data["n"]
            current.append(event)
        output.append(current)
    return output


def render(n, masks, counts):
    atlas = Image.new("RGB", (512, 48))
    pixels = atlas.load()
    for i in range(8):
        for q in range(48):
            m = q//12
            for p in range(64):
                s = (p+3*(q % 12)) % ((1 << n)-1)
                h, t = masks[m][i][s], counts[m][i][s]
                j, w = masks[(m+1) % 4][i-1][s], counts[m-1][(i+1) % 8][s]
                pixels[64*i+p, q] = (70*h+3*j, (11*t+7*w) % 256, (53*(h ^ j)+t+w) % 256)
    atlas.save("atlas.png")
    pcm = bytearray()
    for r in range(2133):
        a, f = divmod(30*r, 8000)
        m, s = (r//17) % 4, (r//7) % ((1 << n)-1)
        for c in range(2):
            level = []
            for i in (a, (a+1) % 8):
                j = (m+c) % 4
                blue = pixels[64*i+(r+13*c) % 64, 12*m+r % 12][2]
                level.append(1300*masks[j][i][s]-120*counts[j][i][s]+5*blue)
            pcm.extend(struct.pack("<h", ((8000-f)*level[0]+f*level[1])//8000))
    with wave.open("mix.wav", "wb") as f:
        f.setparams((2, 2, 8000, 0, "NONE", ""))
        f.writeframes(pcm)


def solve(data):
    n = data["n"]
    events = signals(data, DEVICE)
    result = {"events": events}
    masks, counts = [], []
    for mode, key in enumerate(("blind", "vision", "sound", "joint")):
        mode_masks, mode_counts = [], []
        for take, decoded in zip(data["rows"], events):
            edges = [row[:2]+event for row, event in zip(take, decoded)]
            mode_masks.append(viability(edges, n, ROLE, mode))
            mode_counts.append(stationary(edges, n, ROLE, mode))
        result[key] = mode_masks
        masks.append(mode_masks)
        counts.append(mode_counts)
    result["static"] = counts
    render(n, masks, counts)
    return result
