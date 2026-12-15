"""Evaluate trusted controls only. This is NOT a runner for arbitrary Python."""
import os,json,itertools,tempfile,csv
from pathlib import Path
from c2e import verify
from c2e.tasks import PARAMS, TASKS, records
from c2e.world import World
from baselines import reference as ref

def build(c):
    t=c['task'].split('.')[0]
    if t=='control':
        w=World(c)
        for _ in range(w.optimal+2):
            if w.step(ref.decide(dict(c,obs=w.obs()))):break
        return w.history
    if t=='voxel':
        ref.shape(c)
    else:
        ev,pos=ref.perform(c)
        if t!='audio': ref.pictures(c,ev,pos)
        if t in ('joint','audio'):ref.sound(ev)

def grid():
    origin=Path.cwd()
    rows=[]
    for task in TASKS:
        domain=PARAMS[task.split('.')[1]]
        items=[dict(task=task,params=dict(zip(domain,p))) for p in itertools.product(*domain.values())]
        for cond in ['base_replay','reference']:
            with tempfile.TemporaryDirectory() as tmp:
                os.chdir(tmp)
                try:
                    if cond=='base_replay': actions=build(items[0])
                    for i,c in enumerate(items):
                        if cond=='reference':
                            import shutil
                            if Path("frames").is_dir(): shutil.rmtree("frames")
                            actions=build(c)
                        result=verify.grade(c,'.',actions)
                        rows.append(dict(task=task,condition=cond,i=i,params=json.dumps(c['params']),ok=int(result['resolved']),reason=result['reason']))
                finally:os.chdir(origin)
        print(task,len(items),flush=True)
    with open('grid.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    Path('prompts.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in records()))
    for task in TASKS:
        subset=[r for r in rows if r['task']==task and r['condition']=='reference']
        for r in subset:
            if not r['ok']:print('failed reference',r)
if __name__=='__main__':grid()
