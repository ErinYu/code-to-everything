"""Adaptive identification with one lie. A state holds two disjoint mode masks."""
from functools import cache
from math import prod

MOD = 1000000007


def plan(data, events):
    rows = data["rows"]
    tests = [sum(events[i][h][x][u][1] << h for h in range(8))
             for i,(x,u,_) in enumerate(rows)]

    @cache
    def terminal(clean,spent):
        modes = clean | spent
        return all(modes & mask in (0,modes) for mask in tests)

    @cache
    def split(clean,spent,i):
        out = []
        for match in (tests[i],255 ^ tests[i]):
            child = (clean & match, (spent & match) | (clean & ~match))
            if child == (clean,spent):
                return ()
            if any(child):
                out.append((*child,i%3))
        return tuple(out)

    def moves(clean,spent,bank):
        for i,row in enumerate(rows):
            children = split(clean,spent,i)
            if children:
                yield i,row[2]+data["switch"]*int(bank not in (-1,i%3)),children

    @cache
    def value(a,b,bank):
        if terminal(a,b):
            return 0
        return min(fee+max(value(*s) for s in kids) for _,fee,kids in moves(a,b,bank))

    @cache
    def count(a,b,bank,budget):
        if budget < value(a,b,bank):
            return 0
        if terminal(a,b):
            return 1
        return sum(prod(count(*s,budget-fee) for s in kids)
                   for _,fee,kids in moves(a,b,bank)) % MOD

    state = (255,0,-1)
    budget = value(*state)
    cert = [[-1,0] for i in range(8)]
    if budget:
        for i,fee,kids in moves(*state):
            cert[i] = [fee+max(value(*s) for s in kids),
                       prod(count(*s,budget-fee) for s in kids) % MOD]
    return [budget,count(*state,budget)],cert
