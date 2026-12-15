TITLE = "Ambient capture · Adaptive noise floor"
SPEC = "At each tick, for each lane j take the previous 3*gap raw samples in that lane (use all available). The floor is their lower median, zero for empty. Let delta[j]=max(0,x[j]-floor). Each lane maintains a latch initially off. Turn it on for delta >= gain and off for delta <= gain//2, otherwise leave it unchanged. Its age counts consecutive on ticks including now, reset to zero when off. Pick maximal (age,delta) lexicographically, breaking ties by lowest lane. Emit [lane,1+min(14,delta),1+age%8]."


def trace(rows, gain, gap):
    age = [0]*4
    out = []
    for t,x in enumerate(rows):
        delta = []
        for j,v in enumerate(x):
            prev = sorted(a[j] for a in rows[max(0,t-3*gap):t])
            floor = prev[(len(prev)-1)//2] if prev else 0
            delta.append(max(0,v-floor))
            if delta[j]>=gain or (age[j] and delta[j]>gain//2):
                age[j] += 1
            else:
                age[j] = 0
        j = max(range(4),key=lambda i:(age[i],delta[i]))
        out.append([j,1+min(14,delta[j]),1+age[j]%8])
    return out
