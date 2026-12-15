TITLE = "Stage rig · Motor handoffs"
SPEC = "There is one motor at lane 0, initially free. Each lane has a zero demand counter. First add x to demand capped at 127 per lane. If the motor is free at tick t, dispatch it to j maximizing demand[j] - gain*abs(j-position), breaking ties by lower j. Record distance d before instantly changing position. The next dispatch may occur at t+1+d+x[j]%gap. Each tick, including dispatch ticks, remove v=min(gain,demand[position]) there. Emit [position,1+v,1+next_dispatch-t-1]. A dispatch cannot be interrupted."


def trace(rows, gain, gap):
    free = pos = 0
    demand = [0]*4
    out = []
    for t,x in enumerate(rows):
        demand = [min(127,b+a) for b,a in zip(demand,x)]
        if t>=free:
            j = max(range(4),key=lambda i:demand[i]-gain*abs(i-pos))
            free = t+1+abs(j-pos)+x[j]%gap
            pos = j
        v = min(gain,demand[pos])
        demand[pos] -= v
        out.append([pos,1+v,free-t])
    return out
