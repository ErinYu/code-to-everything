def cycle_table(events, cost, light, voice, seam):
    """Reserve a single wrap cue, then optimize the remaining intervals on a line."""
    import numpy as np

    n = len(events)
    charge = (0,0)
    bonus = 0
    if seam is not None:
        s,sv,sd = events[seam]
        head = seam+sd-n
        charge = sv,sd
        light -= sv
        voice -= sd
        bonus = 2*(sv//3)+sd
    layers = []
    reachable = {()}
    for t,(l,v,d) in enumerate(events):
        end = t+d
        reward = 2*(v//3)+d
        eligible = end<=n and v<=light and d<=voice
        if eligible and seam is not None:
            overlap = max(0,min(end,head)-t) + max(0,end-max(seam,t))
            if overlap and s==l:
                eligible = False
            reward -= overlap*(cost[l][s] if t<seam else cost[s][l])
        following = set()
        layer = {}
        for active in reachable:
            stay = tuple((j,e) for j,e in active if e>t+1)
            following.add(stay)
            take = None
            delta = reward
            valid = eligible and len(active)<3 and all(j!=l for j,e in active)
            if valid and seam is not None and len(active)==2:
                # A triple might still be sounding when the wrap cue starts.
                common_end = min(end, *(e for j,e in active))
                valid = t>=head and common_end<=seam
            if valid:
                take = stay + (((l,end),) if d>1 else ())
                following.add(take)
                delta -= sum(cost[j][l]*(min(e,end)-t) for j,e in active)
            layer[active] = (stay,take,delta)
        layers.append(layer)
        reachable = following

    shape = (light+1,voice+1)
    values = {(): (np.zeros(shape,np.int16),np.ones(shape,np.uint16))}
    decisions = [{} for _ in events]
    for t in reversed(range(n)):
        _,v,d = events[t]
        here = {}
        for active,(stay,take,delta) in layers[t].items():
            if take is None:
                here[active] = values[stay]
                continue
            best,ways = values[stay]
            next_score,next_count = values[take]
            candidate = next_score[:-v,:-d]+delta
            skip = best[v:,d:]
            keep = (candidate>=skip)*next_count[:-v,:-d]
            decisions[t][active] = keep
            score,count = best.copy(),ways.copy()
            np.maximum(candidate,skip,out=score[v:,d:])
            count[v:,d:] = np.minimum(32767, keep+(candidate<=skip)*ways[v:,d:])
            here[active] = score,count
        values = here
    return seam,charge,bonus,values[()],layers,decisions


def cycle_select(events,cost,light,voice,profiles):
    """Rank across the union of disjoint seam cases, retaining only equal prefixes."""
    n = len(events)
    seams = [None]+[i for i,(_,v,d) in enumerate(events)
                    if i+d>n and v<=light and d<=voice]
    tables = [cycle_table(events,cost,light,voice,s) for s in seams]

    def report(x,y,k):
        optimum = -1
        paths = []
        for seam,(u,w),bonus,(scores,counts),layers,actions in tables:
            if x<u or y<w:
                continue
            a,b = x-u,y-w
            val = int(scores[a,b])
            if val+bonus>optimum:
                paths.clear()
                optimum = val+bonus
            if val+bonus==optimum:
                paths.append((seam,layers,actions,(),a,b,val,int(counts[a,b])))
        total = min(32767,sum(row[-1] for row in paths))
        if k>total:
            return [optimum,total,None]
        starts = []
        for t,(_,v,d) in enumerate(events):
            # The exact current prefix, if optimal, precedes every extension.
            empty = False
            include,exclude = [],[]
            for seam,layers,actions,active,a,b,val,count in paths:
                stay,take,delta = layers[t][active]
                if seam==t:
                    include.append((seam,layers,actions,stay,a,b,val,count))
                    continue
                if (seam is None or seam<t) and val==0:
                    empty = True
                size = 0
                if take is not None and a>=v and b>=d:
                    size = int(actions[t][active][a-v,b-d])
                if size:
                    include.append((seam,layers,actions,take,a-v,b-d,val-delta,size))
                # For saturated counts this lower bound still covers all queried ranks.
                if count>size:
                    exclude.append((seam,layers,actions,stay,a,b,val,count-size))
            if empty and k==1:
                break
            size = sum(row[-1] for row in include)
            if k<=size+int(empty):
                starts.append(t)
                k -= int(empty)
                paths = include
            else:
                k -= size
                paths = exclude
        return [optimum,total,starts]
    value,_,starts = report(light,voice,1)
    return value,starts,[report(*args) for args in profiles]
