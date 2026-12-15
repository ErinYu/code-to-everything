"""Independent expectations, never imported into submissions."""
import math
import numpy as np

def events_and_path(c):
    p=c['params']
    scene=c['task'].split('.')[1]
    if scene=='bounce':
        d,e=p['drop_s'],p['restitution']
        ts=[d,d*(1+2*e),d*(1+2*e+2*e*e)]
        notes=list(zip(ts,[2,1,0]))
        def pos(t):
            if t<ts[0]:
                h=91*(1-(t/d)**2)
            elif t<ts[2]:
                j=int(t>=ts[1])
                h=91*(t-ts[j])*(ts[j+1]-t)/d**2
            else: h=0
            return 22+60*t,118-h
    elif scene=='rotor':
        d,P=p['first_s'],p['period_s']
        notes=[(d+i*P,(2*i+1)%3) for i in range(7) if d+i*P<=2.30000001]
        def pos(t):
            angle=math.tau*((t-d)/P)
            return 96+51*math.cos(angle),72+51*math.sin(angle)
    else:
        n,r=p['hits'],p['rotation']
        notes=sorted([(.15+.3*((k+r)%8),(2*k+k//3)%3)
                      for k in range(8) if k*n%8<n])
        def pos(t):
            x=[44+52*b for a,b in notes]
            if t<=notes[0][0]: return x[0],111
            if t>=notes[-1][0]: return x[-1],111
            j=next(i for i,(a,b) in enumerate(notes) if a>t)
            u=(t-notes[j-1][0])/(notes[j][0]-notes[j-1][0])
            return x[j-1]+(x[j]-x[j-1])*math.sin(math.pi*u/2)**2,111-78*math.sin(math.pi*u)
    return notes,np.array([pos(i/30) for i in range(72)])

def volume(c):
    p=c['params']
    z,y,x=np.indices((32,32,32))
    s=c['task'].split('.')[1]
    if s=='stairs':
        return (x>=2)&(x<2+4*p['steps'])&(y>=6)&(y<=25)&(z<((x-2)//4+1)*p['rise'])
    if s=='arch':
        return (x>=3)&(x<=28)&(y>=8)&(y<=23)&(z<=26)&((np.abs(x-15.5)>=p['opening']/2)|(z>=p['lintel_z']))
    r2=(x-15.5)**2+(y-15.5)**2
    return (z>=4)&(z<=27)&(r2>=p['bore']**2)&(r2<p['outer']**2)
