"""TOE pilot. A deterministic public development set. Python 3.11+, stdlib only.
Predictions are bounded two-expression programs, interpreted without exec or eval.
"""
import ast, json, hashlib, csv, itertools, operator, sys
from collections import defaultdict
from pathlib import Path

FAMILIES = {
 "bell": ("A cart starts at zero. A bell with tone ID k is programmed to ring at tick a OR on the first tick the cart reaches marker a*b. Baseline speed is b units per tick. At run time speed is x>0. An additional u ticks of delay always applies after triggering. Return the final ringing tick and tone ID. Each tick is 0.25 s.", (12,16,20,24), (3,4,5)),
 "chart": ("At zero returns a bar shows a units. It represents either gross sales or net sales after x returned bundles worth b units each. Add u units of new sales in either case. A comparison bar stays at k units. Return the two bar heights in that order.", (24,28,32,36), (2,3,4)),
 "sleeve": ("A sleeve starts with outer radius a, bore radius b and length k. Changing its bore to x preserves either outer radius or wall thickness. Next add u to the outer radius only. Return final outer radius and length in that order.", (12,16,20,24),(3,4,5))
}
# One program per unique evidence string. The index below is never part of the prompt.
CONTRACT = ("Exactly one of the two rules applies. Write a JSON array of two integer expression strings for all runs. "
 "Use variables a,b,k,x,u, nonnegative integer literals through 1000, parentheses and binary + - * // only. "
 "At most 120 ASCII characters and 48 AST nodes per expression. Values including intermediates must be in [-1000000,1000000]. "
 "If both rules fit, choose one. No comments. Return only the array.")
MODES = ('base','placebo','diagnostic','stated')
NAMES = ('preview','A','B','AB','keep','use','all')
def instances():
    for f,(_,aa,bb) in FAMILIES.items():
        for a,b in itertools.product(aa,bb):
            yield f,a,b,(a+b)%7+1

def inputs(c,i):
    f,a,b,k=c
    return {'bell':b*(i+1),'sleeve':b+i,'chart':i}[f]

def truth(c,r,x,u):
    f,a,b,k=c
    # r=0 fixed time, gross, or fixed outer radius. r=1 crossed marker, net, or fixed thickness.
    if r==0: v=a
    elif f=='bell': v=next(t for t in range(a+1) if t*x>=a*b)
    elif f=='chart': v=a-sum(b for _ in range(x))
    else: v=(a-b)+x
    return (v+u,k)
def prompt(c,r,mode):
    f,a,b,k=c
    lines=[FAMILIES[f][0],CONTRACT,f'a={a}, b={b}, k={k}.']
    obs=[(inputs(c,0),0)]
    if mode=='placebo':obs.append((inputs(c,0),1))
    if mode=='diagnostic':obs.append((inputs(c,1),0))
    if mode=='stated':lines.append('Use the '+('first','second')[r]+' rule.')
    for x,u in obs:
        lines.append(f'x={x}, u={u} gives {list(truth(c,r,x,u))}.')
    return '\n'.join(lines)
def hid(s):return hashlib.sha256(s.encode()).hexdigest()[:20]
def records(mode):
    seen={}
    for c in instances():
        for r in range(2):
            p=prompt(c,r,mode); seen[hid(p)]=p
    return [dict(id=i,prompt=seen[i]) for i in sorted(seen)]
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.FloorDiv:operator.floordiv}
def interpret(code,c):
    if type(code)!=list or len(code)!=2:raise ValueError('program')
    tree=[]
    for z in code:
        if type(z)!=str or len(z)>120 or not z.isascii():raise ValueError('length')
        if set(z)-set('abkxu0123456789 +-*/()'):raise ValueError('token')
        n=ast.parse(z.strip(),mode='eval').body
        if sum(1 for _ in ast.walk(n))>48:raise ValueError('size')
        tree.append(n)
    def forward(x,u):
        _,a,b,k=c
        env=dict(a=a,b=b,k=k,x=x,u=u)
        def read(n):
            if type(n)==ast.Name and n.id in env: return env[n.id]
            if type(n)==ast.Constant and type(n.value)==int and 0<=n.value<=1000:return n.value
            if type(n)==ast.BinOp and type(n.op) in OPS:
                y=OPS[type(n.op)](read(n.left),read(n.right))
                if abs(y)<=1000000:return y
            raise ValueError('unsupported expression')
        return tuple(read(z) for z in tree)
    return forward

def check(c,r,code):
    f,a,b,k=c
    res=dict.fromkeys(NAMES,0);res.update(valid=0,chosen=None,reason='')
    try:
        fun=interpret(code,c)
        base=inputs(c,0); edit=inputs(c,2); use=inputs(c,3)
        # Evaluate all branches, with no deployment search baked into the submitted program.
        jobs=[(base,0),(edit,0),(base,2),(edit,2)]
        ys=[fun(*pair) for pair in jobs]
        choices=[u for u in range(25) if fun(use,u)[0]==a+3]
        res['valid']=1
        for name,y,pair in zip(NAMES[:4],ys,jobs):res[name]=int(y[0]==truth(c,r,*pair)[0])
        res['keep']=int(all(y[1]==k for y in ys))
        if choices:
            action=choices[0]
            res['chosen']=action
            res['use']=int(truth(c,r,use,action)==(a+3,k))
        res['all']=int(all(res[key] for key in NAMES[:-1]))
        res['reason']=','.join(key for key in NAMES[:-1] if not res[key]) or 'ok'
    except (ValueError,SyntaxError,KeyError,TypeError,ZeroDivisionError,RecursionError,OverflowError) as err:
        res['reason']='invalid: '+type(err).__name__
    return res

def score(mode,byid):
    rows=[];duos=[]
    for c in instances():
        group=[]
        for r in range(2):
            pid=hid(prompt(c,r,mode));code=byid.get(pid)
            s=check(c,r,code)
            rows.append(dict(family=c[0],a=c[1],b=c[2],rule=r,id=pid,source_sha256=hashlib.sha256(json.dumps(code,ensure_ascii=True,separators=(',',':')).encode()).hexdigest(),**s))
            group.append(s['all'])
        duos.append(int(all(group)))
    return rows,dict(n=len(rows),pairs=len(duos),**{k:sum(t[k] for t in rows) for k in ('valid',)+NAMES},both=sum(duos))

def control(mode,label):
    out={}
    for c in instances():
        f,a,b,k=c
        for r in (0,1):
            pid=hid(prompt(c,r,mode))
            first='a';second=dict(bell='(a*b+x-1)//x',chart='a-b*x',sleeve='a+x-b')[f]
            # The exact two-rule solver compares the second observation with fixed-rule output.
            j=0
            if mode=='diagnostic':j=int(truth(c,r,inputs(c,1),0)[0]!=a)
            if mode=='stated':j=r
            val=(first,second)[j]
            if label=='fixed': val=first
            if label=='reactive': val=second
            program=['('+val+')+u','k']
            if label=='replay':program=['a','k']
            if label=='drop_offset':program=[val,'k']
            if label=='drift':program[1]='k+u'
            if label=='local_fit':
                # Smallest linear extrapolation through the preview and one diagnostic probe.
                if f=='bell' and j:program[0]='a-(x-b)*a//(2*b)+u'
            if label=='interaction':program[0]+='+u*(x-'+str(inputs(c,0))+')'
            if label=='range_limit':program[0]+='+x//'+str(inputs(c,3))
            if pid in out:assert program==out[pid]
            out[pid]=program
    return out

def writecsv(path,rows):
    with open(path,'w',newline='') as h:
        w=csv.DictWriter(h,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def dump(path,data):Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def run():
    summary=[];allrows=[]
    for mode in MODES:
        Path(mode+'.jsonl').write_text(''.join(json.dumps(o)+'\n' for o in records(mode)))
        for label in ['replay','fixed','reactive','two_rule','drop_offset','local_fit','interaction','range_limit','drift']:
            programs=control(mode,label)
            rows,s=score(mode,programs)
            if label=='two_rule' and mode=='diagnostic':dump('example_programs.json',programs)
            summary.append(dict(evidence=mode,control=label,**s))
            allrows.extend(dict(evidence=mode,control=label,**row) for row in rows)
    writecsv('summary.csv',summary);writecsv('cases.csv',allrows)
    for s in summary:
        if s['evidence']=='diagnostic' or s['control']=='two_rule':print(s)
def tests():
    assert len(list(instances()))==36
    assert [len(records(m)) for m in MODES]==[36,36,72,72]
    for c in instances():
        for i in (1,2,3):
            assert truth(c,0,inputs(c,i),0)!=truth(c,1,inputs(c,i),0)
        for r in (0,1):
            assert sum(truth(c,r,inputs(c,3),u)[0]==c[1]+3 for u in range(25))==1
    for mode in MODES:
        s=score(mode,control(mode,'two_rule'))[1]
        assert (s['all'],s['both'])==((36,0) if mode in ('base','placebo') else (72,36))
    for label in ('fixed','reactive','replay','drift','range_limit','drop_offset','interaction'):
        assert score('diagnostic',control('diagnostic',label))[1]['both']==0
    assert score('diagnostic',control('diagnostic','local_fit'))[1]['both']==24
    for code in (None,[],['1//0','k'],['a**u','k'],['x(x)','k'],['a','b '*200],['a.b','k'],['x/2','k']):
        assert check(next(instances()),0,code)['valid']==0
    print('paired checks passed')
if __name__=='__main__':
    if len(sys.argv)==1:run();tests()
    elif sys.argv[1]=='test':tests()
    elif len(sys.argv)==4 and sys.argv[1]=='score' and sys.argv[2] in MODES:
        byid=json.loads(Path(sys.argv[3]).read_text())
        if type(byid)!=dict:sys.exit('Expecting an object mapping id to program')
        rows,s=score(sys.argv[2],byid)
        print(json.dumps(s));writecsv('scored.csv',rows)
    else:sys.exit('Usage: python paired.py [test | score EVIDENCE predictions.json]')
