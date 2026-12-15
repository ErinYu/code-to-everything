TITLE = "Festival broadcast · Fair mixer"
SPEC = "Each of four feeds has an initially empty FIFO and zero credit. The tie pointer starts at lane 0. At tick t first discard items born before t-2*gap from all queues. For each lane j append (t,x[j]) if x[j]>=gain, then add 1+(x[j] mod 3) credits up to 24 (even if no arrival). A head of value v costs 1+v//3 credits. Among lanes able to pay for their head, prefer oldest head, then highest credit, then smallest cyclic distance (j-pointer) mod 4. Remove it and deduct cost. Emit [j,v,1+min(7,t-birth)] and set pointer to (j+1) mod 4. If none can pay, emit [pointer,1,1] and rotate pointer by one without spending."


def trace(rows, gain, gap):
    from collections import deque
    queues = [deque() for _ in range(4)]
    credit = [0]*4
    pointer = 0
    result = []
    for t, x in enumerate(rows):
        candidates = []
        for j, q in enumerate(queues):
            while q and q[0][0] < t-2*gap:
                q.popleft()
            if x[j] >= gain:
                q.append((t, x[j]))
            credit[j] = min(24, credit[j]+1+x[j]%3)
            if q and credit[j] >= 1+q[0][1]//3:
                candidates.append((q[0][0], -credit[j], (j-pointer)%4, j))
        if candidates:
            j = min(candidates)[-1]
            born, value = queues[j].popleft()
            credit[j] -= 1+value//3
            result.append([j, value, 1+min(7, t-born)])
            pointer = (j+1)%4
        else:
            result.append([pointer, 1, 1])
            pointer = (pointer+1)%4
    return result
