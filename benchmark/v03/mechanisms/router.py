TITLE = "Gallery projection · Damped error diffusion"
SPEC = "Four signed residuals start at zero. On each tick process lanes in order 0,1,2,3 on even t and reversed on odd t. For the current lane j, let y=x[j]+residual[j]. Set q[j] to floor(y/gain) clamped to 0..3. Set e=y-gain*q[j]. Replace residual[j] by e//gap. Immediately add e-e//gap to the cyclically next lane in that tick's order (including the wrap from last to first). Clamp both affected residuals separately to [-24,24] after the step. Select maximal q, tie by earliest in this tick's order. Emit [lane,1+4*q[lane],1+abs(final residual[lane])%8]."


def trace(rows, gain, gap):
    err = [0]*4
    out = []
    for t,x in enumerate(rows):
        order = [0,1,2,3] if t%2==0 else [3,2,1,0]
        q = [0]*4
        for k,j in enumerate(order):
            nxt = order[(k+1)%4]
            y = x[j]+err[j]
            q[j] = max(0,min(3,y//gain))
            e = y-gain*q[j]
            err[j] = max(-24,min(24,e//gap))
            err[nxt] = max(-24,min(24,err[nxt]+e-e//gap))
        j = max(order,key=q.__getitem__)
        out.append([j,1+4*q[j],1+abs(err[j])%8])
    return out
