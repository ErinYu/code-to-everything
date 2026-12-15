def select(events, cost, light, voice, profiles):
    """Keep rolling score/count tables and one compact rank boundary per decision."""
    import numpy as np

    layers = []
    reachable = {()}
    for t, (lane, v, d) in enumerate(events):
        transitions = {}
        following = set()
        for active in reachable:
            stay = tuple((j, e) for j, e in active if e > t+1)
            following.add(stay)
            take = None
            reward = 2*(v//3)+d
            if (t+d <= len(events) and len(active)<3 and all(j!=lane for j,e in active)
                    and v <= light and d <= voice):
                take = stay+(((lane, t+d),) if d>1 else ())
                following.add(take)
                reward -= sum(cost[j][lane]*(min(t+d,e)-t) for j,e in active)
            transitions[active] = stay, take, reward
        layers.append(transitions)
        reachable = following
    shape = (light+1, voice+1)
    values = {(): (np.zeros(shape, np.int16), np.ones(shape, np.uint16))}
    actions = [{} for _ in events]
    for t in reversed(range(len(events))):
        _, v, d = events[t]
        curr = {}
        for active,(stay,take,reward) in layers[t].items():
            if take is None:
                curr[active] = values[stay]
                continue
            skip, skip_count = values[stay]
            nxt, ways = values[take]
            candidate = nxt[:-v,:-d]+reward
            old = skip[v:,d:]
            best, counts = skip.copy(), skip_count.copy()
            np.maximum(old, candidate, out=best[v:,d:])
            selected = (candidate >= old)*ways[:-v,:-d]
            counts[v:,d:] = np.minimum(32767, selected+(candidate <= old)*skip_count[v:,d:])
            # High bit: empty continuation is optimal and precedes the take branch.
            selected[best[v:,d:] == 0] |= 32768
            actions[t][active] = selected
            curr[active] = (best, counts)
        values = curr

    def report(a, b, rank):
        best, total = (int(table[a,b]) for table in values[()])
        if rank > total:
            return [best, total, None]
        starts, active = [], ()
        for t, (_,v,d) in enumerate(events):
            stay, take, _ = layers[t][active]
            table = actions[t].get(active)
            if table is not None and a>=v and b>=d:
                code = int(table[a-v,b-d])
                empty = code >> 15
                if rank <= empty:
                    break
                size = code & 32767
                if rank <= empty+size:
                    rank -= empty
                    starts.append(t)
                    active = take
                    a, b = a-v, b-d
                    continue
                # Skip includes the empty continuation when it was optimal.
                rank -= size
            active = stay
        return [best, total, starts]

    value, _, starts = report(light, voice, 1)
    return value, starts, [report(*args) for args in profiles]


def render(events, starts):
    import numpy as np
    import wave
    from PIL import Image
    n = len(events)
    q = lambda t: (8000*t+15)//30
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
            tile = frames[i+a]
            tile[mask] = (tile[mask]*(8-w)+color*w+4)//8
        s, end = q(i), q(i+d)
        h = np.arange(end-s)
        period = 16+4*l
        tri = period-4*np.abs((h+v)%period-period//2)
        env = np.minimum(32, np.minimum(h+1, end-s-h))
        dry[s:end] += (tri*v*env)[:, None]*np.array([4-l, l+1])//2
    prev = np.roll(frames, 1, axis=0)
    prev[0] = [8, 12, 20]
    tiles = ((3*frames+prev+2)//4).astype("uint8")
    atlas = tiles.reshape(n//8, 8, 48, 64, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 512, 3)
    Image.fromarray(atlas).save("atlas.png")
    mixed = dry.copy()
    mixed[137:] += dry[:-137]//3
    with wave.open("mix.wav", "wb") as f:
        f.setparams((2, 2, 8000, 0, "NONE", "not compressed"))
        f.writeframes(mixed.clip(-32768, 32767).astype("<i2").tobytes())


def solve(data):
    wiring = correct(data)
    events = trace(data["rows"], data["gain"], data["gap"])
    value, starts, profiles = select(events, data["cost"], data["light"], data["voice"], data["profiles"])
    render(events, starts)
    return {"value": value, "starts": starts, "profiles": profiles, "wiring": wiring}
