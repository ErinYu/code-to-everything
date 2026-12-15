TITLE = "Live looping · Quantized overdubs"
SPEC = "A four-lane tape of length L=2*gap+3 starts at zero. Tick t reads column t mod L. Before reading, apply every overdub due now, in creation order. An overdub (lane,value) updates that lane in the current column to (old+value) mod 16. Let j maximize read[j]+x[j], ties by lower lane. Let z=read[j]. Schedule (j,x[j]) for t+L and ((j+1) mod 4,z+gain) for t+1+x[j]%gap, in that order. Finally replace the current column by the four read values each reduced by 1 down to zero. Emit [j,1+(z+x[j])%15,1+z%8]."


def trace(rows, gain, gap):
    from collections import defaultdict
    length = gap*2+3
    tape = [[0]*4 for _ in range(length)]
    due = defaultdict(list)
    out = []
    for t,x in enumerate(rows):
        buf = tape[t%length]
        for j,v in due.pop(t, []):
            buf[j] = (buf[j]+v)%16
        j = max(range(4),key=lambda i:buf[i]+x[i])
        z = buf[j]
        due[t+length].append((j,x[j]))
        due[t+1+x[j]%gap].append(((j+1)%4,z+gain))
        tape[t%length] = [max(0,v-1) for v in buf]
        out.append([j,1+(z+x[j])%15,1+z%8])
    return out
