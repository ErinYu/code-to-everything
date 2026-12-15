"""Authored positive control. Self-contained. Receives the same I/O as a candidate."""
import sys, json, math, wave
from pathlib import Path

def perform(c):
    scene=c['task'].split('.')[1]
    p=c['params']
    if scene=='bounce':
        d,e=p['drop_s'],p['restitution']
        g=182/d**2
        notes=[(d,2)]
        for i in (1,2): notes.append((notes[-1][0]+2*d*e**i,2-i))
        def point(t):
            y=27+g*t*t/2
            for i,(time,_) in enumerate(notes):
                if t>=time:
                    a=t-time
                    y=118 if i==2 else 118-g*d*e**(i+1)*a+g*a*a/2
            return 22+60*t,y
    elif scene=='rotor':
        f=p['first_s']
        period=p['period_s']
        notes=[]
        while f<=2.3000001:
            notes.append((f,(1+2*len(notes))%3))
            f+=period
        def point(t):
            a=math.tau*(t-p['first_s'])/period
            return 96+51*math.cos(a),72+51*math.sin(a)
    else:
        notes=[]
        for j in range(8):
            k=(j-p['rotation'])%8
            if k*p['hits']%8 < p['hits']:
                notes.append(((3+6*j)/20,(2*k+k//3)%3))
        def point(t):
            left=max((e for e in notes if e[0]<=t),default=notes[0])
            right=min((e for e in notes if e[0]>t),default=notes[-1])
            u=0 if left==right else (t-left[0])/(right[0]-left[0])
            w=(1-math.cos(math.pi*u))/2
            return 44+52*((1-w)*left[1]+w*right[1]),111-78*math.sin(math.pi*u)
    return notes,point

def pictures(c,notes,point):
    from PIL import Image,ImageDraw
    track,s=c['task'].split('.')
    ink='#101b2c'
    rule='#2a3c50'
    mint='#41edc2'
    if track in ('image','joint'):
        im=Image.new('RGB',(480,144),ink)
        d=ImageDraw.Draw(im)
        for x in range(0,480,20):
            d.line((x,10,x,134),fill=rule if x%100==0 else '#172738')
        for y in [32,72,112]: d.line((0,y,480,y),fill='#3c5064')
        for t,l in notes:
            x,y=round(t*200),112-40*l
            d.ellipse((x-11,y-11,x+11,y+11),outline='#25645e')
            d.ellipse((x-7,y-7,x+7,y+7),fill=mint)
        im.save('score.png')
    if track not in ('video','joint'): return
    Path('frames').mkdir()
    for i in range(72):
        im=Image.new('RGB',(192,144),ink)
        d=ImageDraw.Draw(im)
        for x in range(6,192,12):
            for y in range(6,128,12): d.point((x,y),fill='#38465f')
        x,y=map(round,point(i/30))
        if s=='bounce':
            d.line((8,126,184,126),fill='#697992',width=1)
            d.ellipse((x-10,123,x+10,125),fill='#315364')
            for t,l in notes:
                a=round(22+60*t)
                d.line((a,121,a,126),fill='#b9caeb')
        elif s=='rotor':
            d.ellipse((45,21,147,123),outline='#46677a',width=2)
            d.ellipse((55,31,137,113),outline=rule)
            d.line((96,72,x,y),fill='#586e89',width=2)
            d.ellipse((93,69,99,75),fill='#90a6b8')
            d.line((157,72,178,72),fill='#eee5d4',width=2)
        else:
            for a in (44,96,148):
                d.rounded_rectangle((a-19,119,a+19,125),radius=2,fill='#8696b5')
                d.line((a,114,a,31),fill=rule)
        for j in range(10,0,-1):
            xx,yy=map(round,point(max(0,(i-j)/30)))
            r=1+(10-j)//3
            d.ellipse((xx-r,yy-r,xx+r,yy+r),fill=(28,118-j*7,129-j*6))
        d.ellipse((x-8,y-8,x+8,y+8),fill=mint)
        for a in [44,96,148]:
            d.rectangle((a-6,132,a+6,138),fill=rule)
        for t,l in notes:
            if i==min(71,int(t*30+.50000001)):
                a=44+52*l
                d.rectangle((a-6,132,a+6,138),fill='#ffbc52')
        im.save(f'frames/{i:03d}.png')

def sound(notes):
    import numpy as np
    samples=np.zeros(38400)
    t=np.arange(1280)/16000
    for a,b in notes:
        start=round(a*16000)
        f=(440,660,880)[b]
        env=np.minimum(1,t/.001)*np.minimum(1,(.08-t)/.020)
        samples[start:start+1280]=.55*env*np.sin(math.tau*f*t)
    with wave.open('sound.wav','wb') as w:
        w.setparams((1,2,16000,0,'NONE','not compressed'))
        w.writeframes((samples*32767).astype('<i2').tobytes())

def shape(c):
    import numpy as np
    v=np.zeros((32,)*3,dtype='uint8')
    p=c['params']
    if c['task'].endswith('stairs'):
        for i in range(p['steps']):
            v[:(i+1)*p['rise'],6:26,2+i*4:6+i*4]=1
    elif c['task'].endswith('arch'):
        v[:27,8:24,3:29]=1
        h=p['opening']//2
        v[:p['lintel_z'],:,16-h:16+h]=0
    else:
        for x in range(32):
            for y in range(32):
                if p['bore']<=math.hypot(x-15.5,y-15.5)<p['outer']: v[4:28,y,x]=1
    np.save('solid.npy',v)

def decide(c):
    from collections import deque
    g=c['obs']['rows']
    root=(*c['obs']['pos'],c['obs']['key'])
    queue=deque([(root,'')])
    seen={root}
    while queue:
        (x,y,key),path=queue.popleft()
        if g[y][x]=='G': return path[0]
        for a,dx,dy in [('R',1,0),('L',-1,0),('U',0,-1),('D',0,1)]:
            i,j=x,y
            while g[j+dy][i+dx] not in ('#' if key else '#D'):
                i+=dx
                j+=dy
                if c['task']!='control.slider': break
            node=(i,j,key or g[j][i]=='K')
            if node not in seen:
                seen.add(node)
                queue.append((node,path+a))

def main():
    for line in sys.stdin:
        c=json.loads(line)
        track=c['task'].split('.')[0]
        if track=='control':
            print(decide(c),flush=True)
            continue
        if track=='voxel': shape(c)
        else:
            notes,point=perform(c)
            pictures(c,notes,point)
            if track in ('audio','joint'): sound(notes)
        break

if __name__=='__main__': main()
