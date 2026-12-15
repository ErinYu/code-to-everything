"""Simulator and shortest-path oracle. Candidates receive observations only."""
from collections import deque

DIR={'U':(0,-1),'D':(0,1),'L':(-1,0),'R':(1,0)}

class World:
    def __init__(self,cfg):
        self.scene=cfg['task'].split('.')[1]
        p=cfg['params']
        if self.scene=='slider':
            rows=['#########','#S..#...#','#.#...#.#','#...#...#','#.#...#.#',
                  '#..#....#','##...##.#','#...#..G#','#########']
            if p['mirror']: rows=[r[::-1] for r in rows]
            for _ in range(p['turns']):
                rows=[''.join(r) for r in zip(*rows[::-1])]
            self.grid=list(map(list,rows))
        else:
            g=[list('#########' if y in (0,8) else '#...#...#') for y in range(9)]
            g[1][1]='S'
            if self.scene=='keydoor':
                g[p['key_y']][3]='K'
                g[p['gap']][4]='D'
                g[7][7]='G'
            else:
                g[p['gap']][4]='.'
                g[p['goal_y']][7]='G'
            self.grid=g
        for y,r in enumerate(self.grid):
            for x,v in enumerate(r):
                if v=='S':
                    self.state=(x,y,False)
                    r[x]='.'
        self.optimal=self.shortest()
        self.history=[]

    def obs(self):
        x,y,key=self.state
        rows=[''.join(r) for r in self.grid]
        if key: rows=[s.replace('K','.') for s in rows]
        return {'rows':rows,'pos':[x,y],'key':key}

    def transition(self,state,action):
        x,y,key=state
        dx,dy=DIR[action]
        while True:
            val=self.grid[y+dy][x+dx]
            if val=='#' or (val=='D' and not key): break
            x,y=x+dx,y+dy
            key=key or val=='K'
            if self.scene!='slider': break
        return x,y,key

    def won(self,state):
        x,y,key=state
        return self.grid[y][x]=='G' and (key or self.scene!='keydoor')

    def shortest(self):
        queue=deque([(self.state,0)])
        seen={self.state}
        while queue:
            state,n=queue.popleft()
            if self.won(state): return n
            for a in DIR:
                ns=self.transition(state,a)
                if ns not in seen:
                    queue.append((ns,n+1))
                    seen.add(ns)
        raise ValueError('unreachable level')

    def step(self,a):
        if a not in DIR: raise ValueError('invalid action')
        nxt=self.transition(self.state,a)
        self.history.append(a)
        if nxt==self.state: raise ValueError('blocked action')
        self.state=nxt
        return self.won(nxt)
