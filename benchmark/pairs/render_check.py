"""Cross-check the public rule solver through fixed, lossless, deterministic adapters.
This checks serialization of the two scalars, not free-form media generation."""
import io, math, wave, csv
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import paired as t

def render(c,x,y):
    v,k=y
    if c[0]=='bell':
        # A tone and an aligned visual cue on a 4 Hz score strip.
        im=Image.new('L',(40,8));im.putpixel((v,k),255)
        sound=np.zeros(40*1000,dtype='<i2')
        start=v*1000
        sound[start:start+400]=np.rint(12000*np.cos(2*np.pi*100*k*np.arange(400)/4000))
        wav=io.BytesIO()
        with wave.open(wav,'wb') as w:
            w.setparams((1,2,4000,0,'NONE','not compressed'));w.writeframes(sound.tobytes())
        buf=io.BytesIO();im.save(buf,'PNG')
        return (buf.getvalue(),wav.getvalue())
    if c[0]=='chart':
        im=Image.new('L',(64,10));d=ImageDraw.Draw(im)
        for i,width in enumerate(y):d.rectangle((0,i*5,width-1,i*5+2),fill=255)
        buf=io.BytesIO();im.save(buf,'PNG')
        return (buf.getvalue(),)
    j,i=np.ogrid[-32:32,-32:32];r=i*i+j*j
    mask=((r>=x*x)&(r<v*v)).astype('uint8')
    volume=np.zeros((8,64,64),dtype='uint8');volume[:k]=mask
    buf=io.BytesIO();np.save(buf,volume,allow_pickle=False)
    return (buf.getvalue(),)

def decode(c,x,data):
    if c[0]=='bell':
        im=np.array(Image.open(io.BytesIO(data[0])))
        (k,),(v,)=np.nonzero(im)
        with wave.open(io.BytesIO(data[1])) as w:s=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
        start=int(np.flatnonzero(s)[0])
        freq=int(np.argmax(abs(np.fft.rfft(s[start:start+400]))))*10
        assert start==v*1000 and freq==k*100
        return int(v),int(k)
    if c[0]=='chart':
        arr=np.array(Image.open(io.BytesIO(data[0])))
        return tuple(int(np.count_nonzero(arr[y])) for y in (1,6))
    z=np.load(io.BytesIO(data[0]),allow_pickle=False)
    depth=int(np.any(z,axis=(1,2)).sum())
    occupied=np.flatnonzero(z[0,32,32:])
    assert int(occupied[0])==x
    return int(occupied[-1])+1,depth

def run():
    sol=t.control('diagnostic','two_rule')
    rows=[]
    for c in t.instances():
        for i in (0,2):
            for u in (0,2):
                x=t.inputs(c,i)
                outputs=[]
                for r in (0,1):
                    fn=t.interpret(sol[t.hid(t.prompt(c,r,'diagnostic'))],c)
                    files=render(c,x,fn(x,u));observed=decode(c,x,files)
                    assert observed==t.truth(c,r,x,u)
                    outputs.append(files)
                same=outputs[0]==outputs[1]
                assert same==(i==0)
                rows.append(dict(family=c[0],a=c[1],b=c[2],x=x,u=u,same_bytes=int(same),decoded_both=1))
    t.writecsv('render_checks.csv',rows)
    print(len(rows)*2,'serialized output sets verified')
if __name__=='__main__':run()
