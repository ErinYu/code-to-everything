TITLE = "Garden installation · Coupled basins"
SPEC = "Four basins in a ring start with water [1,3,5,7], all spill gates closed. On each tick add x componentwise. Open every gate at water >= 3*gain; close at <= gap; otherwise retain gate state. Each open gate sends min(gap+1, water//3) to its clockwise neighbour (j+1) mod 4. Transfers are simultaneous. Then each basin loses 7 to evaporation, clamped into 0..63. Select highest final water, tie by smallest lane. Emit [lane,1+water%15,1+outgoing_from_this_lane]. Gate decisions occur just once per tick."


def trace(rows, gain, gap):
    water = [1,3,5,7]
    gates = [False]*4
    out = []
    for x in rows:
        water = [a+b for a,b in zip(water,x)]
        for j,w in enumerate(water):
            if w >= 3*gain:
                gates[j] = True
            elif w <= gap:
                gates[j] = False
        flow = [min(gap+1,w//3) if gates[j] else 0 for j,w in enumerate(water)]
        water = [min(63,max(0,w-flow[j]+flow[j-1]-7)) for j,w in enumerate(water)]
        j = water.index(max(water))
        out.append([j,1+water[j]%15,1+flow[j]])
    return out
