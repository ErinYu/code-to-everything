"""Reference registration for two unlabeled marker geometries."""


def sparse_pairs(x, y, p, powers):
    """Locate the shared subset by hashing the weight spectrum of its dependencies."""
    from itertools import combinations, permutations, product
    from collections import defaultdict
    from math import comb
    import numpy as np

    n = len(x)
    drops = np.fromiter(combinations(range(n), 6), dtype=np.dtype((np.int8, 6)),
                        count=comb(n, 6))
    keys = np.random.default_rng(313).integers(1, 2**38, n+1)

    def features(points):
        # Every binary affine relation is a vector in the nullspace of these columns.
        h = np.vstack((np.ones(n, dtype=int), (points[:,None]//powers % p).T))
        pivot = []
        for col in range(n):
            row = len(pivot)
            nz = np.flatnonzero(h[row:,col])
            if not nz.size:
                continue
            h[[row,row+nz[0]]] = h[[row+nz[0],row]]
            v = h[row].copy()
            h ^= h[:,col,None]*v
            h[row] = v
            pivot.append(col)
        free = sorted(set(range(n))-set(pivot))
        width = len(free)
        basis = np.zeros((width,n), np.int32)
        basis[:,free] = np.eye(width,dtype=np.int32)
        basis[:,pivot] = h[:len(pivot),free].T
        columns = (1 << np.arange(width,dtype=np.int32)) @ basis
        which = np.arange(1<<width, dtype=np.int32)
        words = np.bitwise_count(which[:,None] & columns) & 1
        weights = words.sum(axis=1).astype(np.int32)
        # A Walsh transform converts each zero-coordinate constraint into two lookups.
        # Summing over 64 combinations is 64 times the hash on surviving dependencies.
        table = keys[weights]
        for k in range(width):
            a,b = np.moveaxis(table.reshape(-1,2,1<<k),1,0)
            a[:], b[:] = a+b, a-b
        codes = np.empty(len(drops), np.int64)
        for start in range(0, len(drops), 32768):
            batch = drops[start:start+32768]
            ids = np.zeros((64,len(batch)),np.int32)
            for j in range(6):
                ids[1<<j:2<<j] = ids[:1<<j] ^ columns[batch[:,j]]
            codes[start:start+len(batch)] = table[ids].sum(axis=0)
        return codes, words, weights

    a, wa, ma = features(x)
    b, wb, mb = features(y)
    def refine(codes, words, weights, index, weight):
        # Low-weight relations induce a hypergraph on the retained vertices.
        # Match its degree histogram as a second isomorphism invariant.
        subset = words[weights == weight]
        bits = np.packbits(np.pad(subset, ((0,(-len(subset)) % 64),(0,0))).T.copy(),
                           axis=1).view(np.uint64).copy()
        seed = np.random.default_rng(503+weight)
        lookup = seed.integers(1, 2**63, len(subset)+1, dtype=np.uint64)
        hashes = codes[index].view(np.uint64).copy()
        for start in range(0,len(index),16384):
            chosen = drops[index[start:start+16384]]
            keep = bits[chosen[:,0]].T.copy()
            for col in range(1,6):
                keep |= bits[chosen[:,col]].T
            keep = ~keep
            target = hashes[start:start+len(chosen)]
            for row in bits:
                degrees = np.bitwise_count(keep & row[:,None]).sum(axis=0, dtype=np.uint16)
                target += lookup[degrees]
        return hashes

    def shared(a,b):
        ix = np.flatnonzero(np.isin(a,b))
        iy = np.flatnonzero(np.isin(b,a))
        return ix, iy

    ix, iy = shared(a,b)
    for weight in (10,8):
        if len(ix)+len(iy) < 200:
            break
        left = refine(a,wa,ma,ix,weight)
        right = refine(b,wb,mb,iy,weight)
        a[ix], b[iy] = left.view(np.int64), right.view(np.int64)
        u,v = shared(left,right)
        ix,iy = ix[u],iy[v]

    def profiles(pair, words, weights):
        mask = (words[:,pair]==0).all(axis=1)
        result = defaultdict(list)
        for k in range(n):
            if k not in pair:
                counts = np.bincount(weights[mask & (words[:,k]!=0)], minlength=n+1)
                result[tuple(counts)].append(k)
        return result

    other = defaultdict(list)
    for j in iy:
        other[b[j]].append(j)
    for i in ix:
        source = profiles(drops[i],wa,ma)
        for j in other[a[i]]:
            target = profiles(drops[j],wb,mb)
            if {k:len(l) for k,l in source.items()} == {k:len(l) for k,l in target.items()}:
                singles = [(l[0],target[k][0]) for k,l in source.items() if len(l)==1]
                tied = [k for k in source if len(source[k])>1]
                for choices in product(*(permutations(target[k]) for k in tied)):
                    yield singles + [(i,j) for k,group in zip(tied,choices)
                                     for i,j in zip(source[k],group)]


def register(panel):
    import hashlib
    import numpy as np
    from collections import defaultdict

    if panel is None:
        return []
    p, d = panel["radix"], panel["width"]
    powers = p**np.arange(d, dtype=np.int64)
    n = len(panel["markers"])
    i, j = np.triu_indices(n, 1)

    def fingerprints(points):
        # Binary parallelograms and ternary lines survive affine transformations.
        if p == 2:
            keys = points[i] ^ points[j]
            order = np.argsort(keys)
            first = np.flatnonzero(np.r_[True, np.diff(keys[order]) != 0, True])
            pair = first[:-1][np.diff(first) == 2]
            a, b = order[pair], order[pair+1]
            edges = np.sort(np.stack([i[a],j[a],i[b],j[b]], axis=1), axis=1)
            edges = np.unique(edges, axis=0)
        else:
            index = np.full(p**d, -1, np.int32)
            index[points] = np.arange(n)
            other = np.zeros(len(i), np.int32)
            for power in powers:
                digits = points//power % p
                other += (-(digits[i]+digits[j]) % p)*power
            k = index[other]
            mask = j < k
            edges = np.stack([i[mask],j[mask],k[mask]], axis=1)
        degree = np.bincount(edges.ravel(), minlength=n)
        # Incidence multisets give partial matching evidence even with a missing marker.
        colors = np.sort(degree[edges], axis=1)
        codes = colors @ (np.int64(4096)**np.arange(edges.shape[1]))
        signatures = defaultdict(list)
        for u, v in zip(edges.ravel().tolist(), np.repeat(codes, edges.shape[1]).tolist()):
            signatures[(v, int(degree[u]))].append(u)
        return signatures

    x, y = np.asarray(panel["markers"]), np.asarray(panel["readings"])
    if panel["errors"] == 6:
        candidates = sparse_pairs(x, y, p, powers)
    else:
        left, right = fingerprints(x), fingerprints(y)
        votes = np.zeros((n,n), dtype=np.int32)
        row, col = [], []
        for code, a in left.items():
            b = right.get(code, ())
            if len(a)*len(b) <= 100:
                row.extend(a*len(b))
                col.extend(j for j in b for _ in a)
        np.add.at(votes, (row, col), 1)
        top = np.argpartition(votes.ravel(), -256)[-256:]
        candidates = [[divmod(int(k),n) for k in top[np.argsort(-votes.ravel()[top])]]]

    # Fit an affine basis. The digest is independent of the matching heuristic.
    source = np.column_stack((np.ones(n, np.int64), x[:,None]//powers % p))
    target = y[:,None]//powers % p
    for matches in candidates:
        basis = {}
        for u,v in matches:
            a = np.r_[source[u],target[v]]
            for k in sorted(basis):
                a = (a-a[k]*basis[k]) % p
            nz = np.flatnonzero(a[:d+1])
            if nz.size:
                k = int(nz[0])
                a = a*a[k] % p
                for h in basis:
                    basis[h] = (basis[h]-basis[h][k]*a) % p
                basis[k] = a
            if len(basis) == d+1:
                break
        if len(basis) != d+1:
            continue
        matrix = np.array([basis[k][d+1:] for k in range(d+1)])
        matrix[1:] = (matrix[1:]+matrix[0]) % p
        wiring = (matrix @ powers).tolist()
        if hashlib.sha256(",".join(map(str,wiring)).encode()).hexdigest() == panel["check"]:
            return wiring
    raise ValueError("No consistent calibration")


def correct(data):
    import numpy as np
    panel = data["panel"]
    wiring = register(panel)
    if wiring:
        p, d = panel["radix"], panel["width"]
        powers = p**np.arange(d, dtype=np.int64)
        vectors = np.array(wiring)[:,None]//powers % p
        t = np.arange(len(data["rows"]))[:,None]//powers % p
        addresses = ((t @ (vectors[1:]-vectors[0])+vectors[0]) % p) @ powers
        delta = (addresses[:,None] >> (4*np.arange(4))) & 15
        data["rows"] = ((np.array(data["rows"])+delta) % 16).tolist()
    return wiring
