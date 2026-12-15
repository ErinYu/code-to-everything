"""Read only the submitted artifacts or replayed actions. No candidate-side self-reports."""
from pathlib import Path
import math
import wave
import numpy as np
from PIL import Image
from .oracle import events_and_path, volume
from .world import World

MINT=(65,237,194)
AMBER=(255,188,82)

def pixels(path,wh):
    with Image.open(path) as im:
        if im.size!=wh or im.mode!='RGB' or im.format!='PNG' or getattr(im,'n_frames',1)!=1:
            raise ValueError(f'{path.name}: expected one RGB PNG of size {wh}')
        return np.array(im,dtype=np.int16)

def mask(im,color):
    return (np.abs(im[:,:,0]-color[0])<=12)&(np.abs(im[:,:,1]-color[1])<=12)&(np.abs(im[:,:,2]-color[2])<=12)

def disk(xx,yy,r):
    if not len(xx): return False
    radius=np.hypot(xx-xx.mean(),yy-yy.mean())
    return bool(.85*math.pi*r*r<=len(xx)<=1.24*math.pi*r*r and
                np.max(radius)<=r+1.3 and np.sum(radius<=r-1)>=.90*math.pi*(r-1)**2)

def image(root,events):
    im=pixels(root/'score.png',(480,144))
    y,x=np.where(mask(im,MINT))
    order=np.argsort(x)
    pieces=np.split(order,np.where(np.diff(x[order])>5)[0]+1) if len(order) else []
    if len(pieces)>20: raise ValueError('excess marks')
    centers=[(float(x[g].mean()),float(y[g].mean())) for g in pieces]
    found=[(a/200,round((112-b)/40)) for a,b in centers]
    equal=len(found)==len(events)
    checks={'disk_count':equal,'disk_shape':bool(pieces) and all(disk(x[g],y[g],7) for g in pieces),
            'time':equal and all(abs(a-200*t)<=3.0001 for (a,b),(t,l) in zip(centers,events)),
            'lane':equal and all(abs(b-(112-40*l))<=3 for (a,b),(t,l) in zip(centers,events))}
    return checks,found,{'centers_px':centers}

def video(root,events,xy):
    folder=root/'frames'
    if len(list(folder.glob('*.png')))!=72: raise ValueError('expected 72 frames')
    found=[]
    shape=light=True
    errors=[]
    for i,(ex,ey) in enumerate(xy):
        im=pixels(folder/f'{i:03d}.png',(192,144))
        y,x=np.where(mask(im,MINT))
        shape=shape and disk(x,y,8)
        errors.append(math.hypot(x.mean()-ex,y.mean()-ey) if len(x) else 999.)
        y,x=np.where(mask(im,AMBER))
        if len(x):
            lane=round((float(x.mean())-44)/52)
            found.append((i/30,lane))
            cx=44+52*lane
            light=light and (len(x)==91 and np.max(abs(x-cx))<=6 and np.max(abs(y-135))<=3)
    equal=len(found)==len(events)
    checks={'disk_shape':shape,'trajectory':max(errors)<=3.0001,
            'flash_shape':light and bool(found),'flash_count':equal,
            'flash_frame':equal and all(round(a*30)==min(71,math.floor(t*30+.50000001))
                                         for (a,b),(t,l) in zip(found,events)),
            'lane':equal and all(b==l for (a,b),(t,l) in zip(found,events))}
    return checks,found,{'max_error_px':round(max(errors),4),'worst_frame':int(np.argmax(errors))}

def audio(root,events):
    with wave.open(str(root/'sound.wav'),'rb') as w:
        if w.getparams()[:4]!=(1,2,16000,38400) or w.getcomptype()!='NONE':
            raise ValueError('expected mono PCM16, 16000 Hz, 38400 samples')
        y=np.frombuffer(w.readframes(38400),'<i2').astype(float)/32768
    if len(y)!=38400: raise ValueError('short audio data')
    # Group above-threshold samples across zero crossings but not across notes.
    idx=np.flatnonzero(abs(y)>.025)
    notes=np.split(idx,np.flatnonzero(np.diff(idx)>80)+1) if len(idx) else []
    if len(notes)>20: raise ValueError('excess bursts')
    measured=[]
    found=[]
    for indices in notes:
        start,end=int(indices[0]),int(indices[-1])+1
        a=y[start:end]
        spec=abs(np.fft.rfft(a*np.hanning(len(a)),n=16000))
        f=int(np.argmax(spec))
        ratio=float((spec[max(f-35,0):f+36]**2).sum()/max((spec**2).sum(),1e-10))
        measured.append({'hz':f,'ms':round(len(a)/16,3),'peak':round(float(np.max(abs(a))),5),
                         'tone_power_fraction':round(ratio,4)})
        found.append((start/16000,round((f-440)/220)))
    equal=len(found)==len(events)
    checks={'note_count':equal,
            'onset':equal and all(abs(a-t)<=.0705 for (a,b),(t,l) in zip(found,events)),
            'pitch':equal and all(abs(m['hz']-(440+220*l))<=15 for m,(_,l) in zip(measured,events)),
            'duration':bool(notes) and all(72<=m['ms']<=84 for m in measured),
            'level':bool(notes) and all(.34<=m['peak']<=.86 for m in measured),
            'tone':bool(notes) and all(m['tone_power_fraction']>=.90 for m in measured)}
    return checks,found,{'tones':measured}

def sync(observed,events):
    valid=all(len(observed.get(k,[]))==len(events) for k in ('image','video','audio'))
    if not valid: return {'cardinality':False,'binding':False,'spread':False},{}
    aligned=list(zip(*(observed[k] for k in ('image','video','audio'))))
    spread=[1000*(max(t for t,l in group)-min(t for t,l in group)) for group in aligned]
    return {'cardinality':True,'binding':all(len(set(l for t,l in g))==1 for g in aligned),
            'spread':max(spread)<=40.00001},{'spread_ms':[round(v,3) for v in spread]}

def voxel(root,c):
    # Check header before NumPy allocation. Only a 32^3 C- or Fortran-order uint8 array.
    with open(root/'solid.npy','rb') as f:
        v=np.lib.format.read_magic(f)
        if v not in ((1,0),(2,0)): raise ValueError('unsupported .npy version')
        header=np.lib.format.read_array_header_1_0 if v==(1,0) else np.lib.format.read_array_header_2_0
        shape,order,dtype=header(f)
        if shape!=(32,32,32) or dtype!=np.uint8: raise ValueError('expected uint8[32,32,32]')
        a=np.frombuffer(f.read(),dtype=np.uint8).reshape(shape,order='F' if order else 'C')
    goal=volume(c)
    occ=a>0
    return {'binary':int(a.max())<=1,'no_extra':not np.any(occ&~goal),'no_missing':not np.any(goal&~occ)},{
      'iou':round(float((occ&goal).sum()/(occ|goal).sum()),6),'extra':int((occ&~goal).sum()),'missing':int((goal&~occ).sum())}

def control(c,actions):
    w=World(c)
    legal=True
    won=False
    path=[w.obs()['pos']]
    for a in actions:
        if won: legal=False; break
        try: won=w.step(a)
        except ValueError: legal=False; break
        path.append(w.obs()['pos'])
    return {'legal':legal and bool(actions),'goal':won,'budget':won and len(actions)<=w.optimal+2},{
      'actions':actions,'path':path,'optimal':w.optimal,'steps':len(actions),'key':w.state[2]}

def failed(msg):
    return {'score':0.,'resolved':False,'checks':{'execution':False},'reason':str(msg)[:400],'measurements':{}}

def grade(c,root,actions=None):
    root=Path(root)
    track=c['task'].split('.')[0]
    groups={}
    info={}
    observed={}
    if track=='control':
        groups[track],info[track]=control(c,actions or [])
    elif track=='voxel':
        groups[track],info[track]=voxel(root,c)
    else:
        ev,xy=events_and_path(c)
        info['target']=ev
        for k,fn in [('image',image),('video',video),('audio',audio)]:
            if track in (k,'joint'):
                try:
                    args=[root,ev,xy] if k=='video' else [root,ev]
                    groups[k],observed[k],info[k]=fn(*args)
                except (ValueError,OSError,EOFError,wave.Error,Image.DecompressionBombError) as e:
                    groups[k]={'format':False}
                    info[k]={'error':str(e).replace(str(root)+'/','')[:160]}
        if track=='joint':
            groups['sync'],info['sync']=sync(observed,ev)
        info['observed']=observed
    flat={k+'.'+name:bool(v) for k,group in groups.items() for name,v in group.items()}
    wrong=[k for k,v in flat.items() if not v]
    score=sum(sum(map(bool,g.values()))/len(g) for g in groups.values())/len(groups)
    return {'score':round(score,6),'resolved':not wrong,'checks':flat,
            'reason':', '.join(wrong) if wrong else 'ok','measurements':info}
