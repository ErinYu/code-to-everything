def render(events, starts):
    import numpy as np
    import wave
    from PIL import Image
    n = len(events)
    q = lambda t: (t//n)*((8000*n+15)//30)+(8000*(t%n)+15)//30
    dry = np.zeros((q(n), 2), dtype=np.int64)
    frames = np.empty((n, 48, 64, 3), dtype=np.int32)
    frames[:] = [8, 12, 20]
    y, x = np.ogrid[:48, :64]
    for i in starts:
        l, v, d = events[i]
        for a in range(d):
            X = (13*l+3*i+(v+1)*a)%64
            Y = 7+10*l+(a*a+v)%7
            dx = np.abs(x-X)
            mask = np.minimum(dx, 64-dx)**2+(y-Y)**2 <= (2+v%5)**2
            color = np.array([32+13*v, 40+55*l, 210-12*a])
            w = 1+(v+d-a)%7
            tile = frames[(i+a)%n]
            tile[mask] = (tile[mask]*(8-w)+color*w+4)//8
        s, end = q(i), q(i+d)
        h = np.arange(end-s)
        period = 16+4*l
        tri = period-4*np.abs((h+v)%period-period//2)
        env = np.minimum(32, np.minimum(h+1, end-s-h))
        dry[(s+h)%q(n)] += (tri*v*env)[:, None]*np.array([4-l, l+1])//2
    prev = np.roll(frames, 1, axis=0)
    tiles = ((3*frames+prev+2)//4).astype("uint8")
    atlas = tiles.reshape(n//8, 8, 48, 64, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 512, 3)
    Image.fromarray(atlas).save("atlas.png")
    mixed = dry.copy()
    mixed += np.roll(dry,137,axis=0)//3
    with wave.open("mix.wav", "wb") as f:
        f.setparams((2, 2, 8000, 0, "NONE", "not compressed"))
        f.writeframes(mixed.clip(-32768, 32767).astype("<i2").tobytes())
