"""Join prefix and suffix optima on each arc of a circular dispatch plan."""
from itertools import product

MOD = 1000000007


def legal(a,b,c):
    return (a+b+c>0 and (a,b,c).count(2)<=1
            and (a,b)!=(1,1) and (b,c)!=(1,1))


def combine(table,key,value,count,path):
    old = table.get(key)
    if old is None or value>old[0]:
        table[key] = value,count % MOD,path
    elif value==old[0]:
        table[key] = value,(count+old[1]) % MOD,min(old[2],path)


def plan(data, events):
    length,start,quota,cost = (8*data["cycles"],data["start"],data["quota"],data["switch"])
    ticks = [events[i][row[0]] for i,row in enumerate(data["rows"])]*data["cycles"]
    forced,overall = {},{}
    # Enumerate the last two commands. Requiring the same final pair closes both seams.
    for left,right in product(range(3),repeat=2):
        if left==right!=0:
            continue
        root = (start,0,left,right)
        layers = [{root:(0,1,())}]
        arcs = []
        for t,tick in enumerate(ticks):
            target = {}
            layer = []
            for node,(best,ways,prefix) in layers[-1].items():
                x,q,a,b = node
                for u in range(3):
                    total = q + (u==1)
                    if not legal(a,b,u) or not total<=quota<=total+length-t-1:
                        continue
                    z,_,r = tick[x][u]
                    new = (z,total,b,u)
                    reward = r-cost*(b!=u)
                    combine(target,new,best+reward,ways,prefix+(u,))
                    layer.append((node,new,u,reward))
            layers.append(target)
            arcs.append(layer)
        goal = (start,quota,left,right)
        if goal not in layers[-1]:
            continue
        combine(overall,0,*layers[-1][goal])
        tail = {goal:(0,1,())}
        for t in reversed(range(length)):
            newtail = {}
            for node,new,u,r in arcs[t]:
                if new not in tail:
                    continue
                prefix,n,_ = layers[t][node]
                suffix,m,_ = tail[new]
                combine(newtail,node,r+suffix,m,())
                combine(forced,(t,u),prefix+r+suffix,n*m,())
            tail = newtail
    cert = [[[list(forced.get((t,u),(None,0))[:2]) for u in range(3)]
             for t in range(i,length,8)] for i in range(8)]
    best,n,commands = overall.get(0,(None,0,()))
    return [best,n,list(commands)],cert
