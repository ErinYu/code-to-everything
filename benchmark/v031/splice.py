def fork(rows, log):
    branch = [r[:] for r in rows]
    for a,b,j,k,delta,reverse in log:
        before = [branch[t][k] for t in range(a,b)]
        if reverse:
            before.reverse()
        for t,v in enumerate(before,a):
            branch[t][j] = (v+delta)%16
    return branch


def route(costs, offers, quota):
    """Successive shortest exchanges on four columns, then exact prefix fixing."""
    import heapq

    lanes = range(4)
    n = len(offers)
    assigned = [-1]*n
    heaps = [[[] for _ in lanes] for _ in lanes]
    room = quota[:]

    def place(t,j):
        assigned[t] = j
        for k in offers[t]:
            if j != k:
                heapq.heappush(heaps[j][k],(costs[t][k]-costs[t][j],t))

    def graph(first):
        # Moving one row from j to k has a fixed cost until the row changes owner.
        edges = []
        for j in lanes:
            for k,h in enumerate(heaps[j]):
                while h and (h[0][1] < first or assigned[h[0][1]] != j):
                    heapq.heappop(h)
                if h:
                    delta,t = h[0]
                    edges.append((j,k,delta,t))
        return edges

    def paths(edges, targets):
        # No negative cycle exists at an optimum. A simple path uses at most 3 moves.
        dist = [None]*4
        moves = [()]*4
        for j in targets:
            dist[j] = 0
        for _ in range(3):
            changed = False
            for j,k,delta,t in edges:
                if dist[k] is None:
                    continue
                value = dist[k]+delta
                if dist[j] is None or value < dist[j]:
                    dist[j] = value
                    moves[j] = ((t,k),)+moves[k]
                    changed = True
            if not changed:
                break
        return dist,moves

    for i,options in enumerate(offers):
        dist,moves = paths(graph(0),[j for j in lanes if room[j]])
        _,j = min((costs[i][k]+dist[k],k) for k in options if dist[k] is not None)
        end = j
        for t,k in moves[j]:
            place(t,k)
            end = k
        place(i,j)
        room[end] -= 1

    optimum = sum(costs[i][j] for i,j in enumerate(assigned))
    def prices(i,j,dist):
        result = [None]*4
        for k in offers[i]:
            if dist[k] is not None:
                result[k] = optimum + costs[i][k] - costs[i][j] + dist[k]
        return result

    # To force j -> k, close the cycle with a shortest k -> j path. It never
    # leaves j, so the forced row itself cannot appear on that return path.
    edges = graph(0)
    distance = [paths(edges,[j])[0] for j in lanes]
    forced = [prices(i,j,distance[j]) for i,j in enumerate(assigned)]
    locked = []
    for i,j in enumerate(assigned):
        dist,moves = paths(graph(i+1),[j])
        row = prices(i,j,dist)
        locked.append(row)
        chosen = row.index(optimum)
        for t,k in moves[chosen]:
            place(t,k)
        assigned[i] = chosen
    return dict(cost=optimum, route=assigned, forced=forced, locked=locked)


def reconcile(data):
    gain, gap = data["gain"], data["gap"]
    left = fork(data["rows"], data["left"])
    right = fork(data["rows"], data["right"])
    a, b = trace(left,gain,gap), trace(right,gain,gap)
    costs = [[abs(left[t][j]-right[t][j])+abs(u[1]-v[1])
              + gain*(u[0]==j)+gap*(v[0]!=j)+(u[2]*v[2]+j+t)%5 for j in range(4)]
             for t,(u,v) in enumerate(zip(a,b))]
    answer = route(costs,data["offers"],data["quota"])
    for t,j in enumerate(answer["route"]):
        left[t][j] = right[t][j]
    answer["cues"] = trace(left,gain,gap)
    return answer
