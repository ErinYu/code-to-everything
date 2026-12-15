"""Calibration on known programs only. No model endpoints or generated submissions."""
from pathlib import Path
import itertools, tempfile, os, json, csv, wave
import numpy as np
from c2e import verify
from c2e.tasks import PARAMS,MEDIA
from baselines import reference as ref

def metrics(c,kind):
    r=verify.grade(c,'.')
    obs=r['measurements']['observed']
    # For this independent ablation the score image anchors cardinality.
    # Do not let the expected event count leak into internal consistency.
    link,info=verify.sync(obs,obs['image'])
    out={}
    for mod in ('image','video','audio'):
        out[mod]=int(all(v for k,v in r['checks'].items() if k.startswith(mod+'.')))
    out['local']=int(all(out.values()))
    out['aligned']=int(all(link.values()))
    out['both']=int(out['local'] and out['aligned'])
    assert out['both']==int(r['resolved'])
    delta=max(info['spread_ms'])
    # Lower bound on timing spread consistent with rounding to each clock.
    clocks=(2.5,1000/60,0.5)
    envelope=[]
    for event in zip(obs['image'],obs['video'],obs['audio']):
        ticks=[1000*t for t,_ in event]
        envelope.append(max(0,max(t-h for t,h in zip(ticks,clocks))-
                              min(t+h for t,h in zip(ticks,clocks))))
    bound=max(envelope)
    interval=int(link['cardinality'] and link['binding'] and bound<=40.00001)
    return dict(minspread_ms=round(bound,4),interval=interval,interval_both=out['local']*interval,scene=c['task'].split('.')[1],params=json.dumps(c['params'],sort_keys=True),
                condition=kind,**out,spread_ms=delta,reason=r['reason'])

def run():
    origin=Path.cwd()
    rows=[]
    for scene in MEDIA:
        domain=PARAMS[scene]
        settings=[dict(zip(domain,p)) for p in itertools.product(*domain.values())]
        for case,params in enumerate(settings):
            config={'task':'joint.'+scene,'params':params}
            for mode in ('frozen','correct'):
                use={**config,'params':settings[0]} if mode=='frozen' else config
                with tempfile.TemporaryDirectory() as tmp:
                    os.chdir(tmp)
                    try:
                        notes,pos=ref.perform(use)
                        ref.pictures(use,notes,pos)
                        ref.sound(notes)
                        rows.append(metrics(config,mode))
                        if mode=='correct':
                            for ms in [20,30,40,50,60]:
                                ref.sound([(t-ms/1000,l) for t,l in notes])
                                rows.append(metrics(config,'early'+str(ms)))
                    finally: os.chdir(origin)
        print(scene,len(settings),flush=True)
    with open('results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    summary={}
    for c in ('correct','frozen','early20','early30','early40','early50','early60'):
        rs=[r for r in rows if r['condition']==c]
        summary[c]={k:sum(r[k] for r in rs) for k in ('image','video','audio','local','aligned','both','interval','interval_both')}
        summary[c]['n']=len(rs)
        summary[c]['range_ms']=[f(r['spread_ms'] for r in rs) for f in (min,max)]
    print(summary,flush=True)
    Path('summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__': run()
