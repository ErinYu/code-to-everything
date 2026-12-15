TITLE = "Broadcast desk · Camera arbitration"
SPEC = "Start with live lane 0, hold-until tick 0 and no challenger. Each tick j is the lowest index achieving max(x). If j differs from live and x[j]-x[live] >= gain, count consecutive such wins by this same challenger including this tick (restart at one if challenger changed); otherwise clear the streak. Streaks accrue even during a hold. If the count reaches or exceeds gap and t is at least hold-until, switch live to j, clear the challenger and streak, and set hold-until to t+2*gap. Emit [live,1+min(14,x[live]),1+min(7,streak)] after any change."


def trace(rows, gain, gap):
    live = until = count = 0
    last = None
    out = []
    for t,x in enumerate(rows):
        j = x.index(max(x))
        if j!=live and x[j]-x[live]>=gain:
            count = count+1 if last==j else 1
            last = j
        else:
            count,last = 0,None
        if count>=gap and t>=until:
            live,until,count,last = j,t+2*gap,0,None
        out.append([live,1+min(14,x[live]),1+min(7,count)])
    return out
