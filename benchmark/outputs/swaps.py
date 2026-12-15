"""Exhaustive directed substitution audit for the trusted six-track outputs.
Cache only pure per-file decoding during a source sweep. All comparisons use verify.grade.
"""
import os,csv,json,itertools,tempfile,shutil
from functools import lru_cache
from pathlib import Path
from check_grid import build
from c2e.tasks import PARAMS,TASKS
from c2e import verify
from c2e.world import World

def audit():
    home=Path.cwd()
    overview=[];passes=[]
    old_pixels=verify.pixels
    old_mask=verify.mask
    try:
        for task in TASKS:
            d=PARAMS[task.split('.')[1]]
            cfg=[dict(task=task,params=dict(zip(d,z))) for z in itertools.product(*d.values())]
            counts={k:[0,0] for k in ('A','B','AB')}
            for i,c in enumerate(cfg):
                with tempfile.TemporaryDirectory() as tmp:
                    os.chdir(tmp)
                    try:
                        actions=build(c)
                        verify.pixels=lru_cache(maxsize=None)(old_pixels)
                        cache={}
                        def cached(im,color):
                            key=(id(im),color)
                            if key not in cache:cache[key]=old_mask(im,color)
                            return cache[key]
                        verify.mask=cached
                        assert verify.grade(c,'.',actions)['resolved']
                        for j,t in enumerate(cfg):
                            if i==j:continue
                            axes=''.join(ax for ax,k in zip('AB',d) if c['params'][k]!=t['params'][k])
                            res=verify.grade(t,'.',actions)
                            counts[axes][0]+=1
                            if res['resolved']:
                                counts[axes][1]+=1
                                passes.append(dict(task=task,axes=axes,source=i,target=j,from_params=json.dumps(c['params']),to_params=json.dumps(t['params']),steps=len(actions) if actions else '',optimal=World(t).optimal if actions else ''))
                    finally:
                        verify.pixels=old_pixels
                        verify.mask=old_mask
                        os.chdir(home)
            for ax,(n,m) in counts.items():overview.append(dict(task=task,axes=ax,trials=n,accepted=m))
            print(task,counts,flush=True)
    finally:
        verify.pixels=old_pixels
        verify.mask=old_mask
        os.chdir(home)
    for name,rows in [('swaps.csv',overview),('accepted_swaps.csv',passes)]:
        with open(name,'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':audit()
