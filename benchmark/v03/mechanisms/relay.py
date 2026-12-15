TITLE = "Museum floor · Relay propagation"
SPEC = "Maintain charge [0,0,0,0] and four ready times initially 0. Each tick add x componentwise capped at 63. In simultaneous rounds, all lanes ready at t with charge >= 2*gain that have not fired this tick fire together. Subtract 2*gain from each firing lane, add gap to its next lane (j+1) mod 4 and 2 to its opposite. Cap at 63 after each full round. Set fired lanes ready again at t+1+x[j]%gap. Repeat to quiescence. Choose the smallest lane in the last nonempty round, or the highest final charge with lowest-index tie if no firing. Emit [lane,1+final_charge%15,1+number_of_nonempty_rounds]."


def trace(rows, gain, gap):
    charge = [0]*4
    ready = [0]*4
    out = []
    for t,x in enumerate(rows):
        charge = [min(63,v+a) for v,a in zip(charge,x)]
        rounds = 0
        while True:
            firing = [j for j in range(4) if t>=ready[j] and charge[j]>=2*gain]
            if not firing:
                break
            last = firing[0]
            rounds += 1
            for j in firing:
                charge[j] -= 2*gain
                charge[(j+1)%4] += gap
                charge[(j+2)%4] += 2
                ready[j] = t+1+x[j]%gap
            charge = [min(63,v) for v in charge]
        j = last if rounds else charge.index(max(charge))
        out.append([j,1+charge[j]%15,1+rounds])
    return out
