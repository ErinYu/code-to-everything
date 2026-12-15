def solve(data):
    x = [row[:] for row in data["rows"]]
    prev = original = trace(x, data["gain"], data["gap"])
    audit = []
    for t, j, v in data["edits"]:
        x[t][j] = v
        nxt = trace(x, data["gain"], data["gap"])
        changed = [i for i, pair in enumerate(zip(prev, nxt)) if pair[0] != pair[1]]
        delta = sum(nxt[i][1]*nxt[i][2]-prev[i][1]*prev[i][2] for i in changed)
        audit.append([changed[0], changed[-1], len(changed), delta] if changed else [-1, -1, 0, 0])
        prev = nxt
    return {"original": original, "audit": audit, "final": prev}
