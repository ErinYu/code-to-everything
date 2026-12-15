"""Separate a change of consumer from a change of evaluation range."""
import paired as p

def run():
    out=[]
    for label in ['replay','fixed','reactive','two_rule','drop_offset','local_fit','interaction','range_limit','drift']:
        codes=p.control('diagnostic',label)
        for i in [2,3]:
            for c in p.instances():
                for r in [0,1]:
                    pid=p.hid(p.prompt(c,r,'diagnostic'))
                    fn=p.interpret(codes[pid],c);x=p.inputs(c,i);target=c[1]+3
                    ys=[fn(x,u)[0] for u in range(25)]
                    wanted=[p.truth(c,r,x,u)[0] for u in range(25)]
                    assert wanted.count(target)==1
                    out.append(dict(control=label,axis=i,id=pid,all_values=int(ys==wanted),
                          n_values_correct=sum(a==b for a,b in zip(ys,wanted)),
                          use=int(target in ys and wanted[ys.index(target)]==target)))
    p.writecsv('use_checks.csv',out)
    for label in sorted({r['control'] for r in out}):
        print(label,[(i,*(sum(r[k] for r in out if r['control']==label and r['axis']==i) for k in ('all_values','use'))) for i in (2,3)])
if __name__=='__main__': run()
