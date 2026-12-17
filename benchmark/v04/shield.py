"""Exact threshold counts on histories with persistent hidden modes."""
from functools import cache
from math import prod

MOD = 1000000007


def plan(data, events):
    initial = tuple((h,row[0],0) for h,row in enumerate(data["rows"]))

    @cache
    def branch(t,belief,fuel,prev,u):
        parts = [[],[]]
        debit = data["switch"]*(prev!=-1 and prev!=u)
        for h,x,reward in belief:
            z,o,r = events[t%8][h][x][u]
            parts[o].append((h,z,reward+r-debit))
        result = []
        for group in parts:
            if group:
                base = min(v for h,x,v in group)
                relative = tuple((h,x,v-base) for h,x,v in group)
                result.append((base, (t+1,relative,min(4,fuel-u+(u==0)),u)))
        return tuple(result)

    @cache
    def value(end,t,belief,fuel,prev):
        if t==end:
            return 0
        return max(min(base+value(end,*child) for base,child in branch(t,belief,fuel,prev,u))
                   for u in range(min(2,fuel)+1))

    @cache
    def ways(threshold,end,t,belief,fuel,prev):
        if threshold>value(end,t,belief,fuel,prev):
            return 0
        if t==end:
            return 1
        return sum(prod(ways(threshold-base,end,*child)
                        for base,child in branch(t,belief,fuel,prev,u))
                   for u in range(min(2,fuel)+1)) % MOD

    cert = []
    for end in range(data["depth"],data["depth"]+8):
        row = []
        for u in range(3):
            if u>data["fuel"]:
                row.append([None,0])
                continue
            children = branch(0,initial,data["fuel"],-1,u)
            optimum = min(base+value(end,*s) for base,s in children)
            count = prod(ways(optimum-base,end,*s) for base,s in children) % MOD
            row.append([optimum,count])
        cert.append(row)
    best = max(v for v,n in row if v is not None)
    return [best,sum(1<<u for u,(v,n) in enumerate(row) if v==best),
            sum(n for v,n in row if v==best) % MOD],cert
