"""The old bot's own paper record (momentum_bot.json): trades, win rate, profit factor, worst drop. Usage: record.py FILE"""
import json,sys,numpy as np
P=sys.argv[1]
st=json.load(open(P)); 
print({k:(len(v) if not isinstance(v,dict) or k!='record' else {a:len(b) for a,b in v.items()}) for k,v in st.items()})
def stats(name,rs,size,start=25000.):
    eq=start;pk=start;dd=0;pn=[]
    for r in rs:
        p=eq*size*r;pn.append(p);eq+=p;pk=max(pk,eq);dd=min(dd,eq/pk-1)
    r=np.array(rs);w=r[r>0];l=r[r<=0];pn=np.array(pn)
    pf=pn[pn>0].sum()/-pn[pn<0].sum() if (pn<0).any() else float('inf')
    print(f"{name:26s} n={len(r):3d} net=${eq-start:9.2f} ({100*(eq/start-1):+.1f}%) win={100*(r>0).mean():.0f}% avgwin={100*w.mean() if len(w) else 0:+.2f}% avgloss={100*l.mean() if len(l) else 0:+.2f}% PF={pf:.2f} maxDD={100*dd:.1f}% avg={100*r.mean():+.2f}%")
R=st['record']
for k,sz in (('long',.4),('short',.2)):
    print(k,R[k][0]['day'],'->',R[k][-1]['day'])
    stats(k+' all signals',[x['ret'] for x in R[k]],sz)
    t=[x['ret'] for x in R[k] if x['taken']]
    if t: stats(k+' taken',t,sz)
ev=sorted([(x['day'],0,x['ret'],.4) for x in R['long'] if x['taken']]+[(x['day'],1,x['ret'],.2) for x in R['short'] if x['taken']])
eq=25000.;pk=eq;dd=0;pn=[]
for d,_,r,s in ev:
    p=eq*s*r;pn.append(p);eq+=p;pk=max(pk,eq);dd=min(dd,eq/pk-1)
pn=np.array(pn);print(f"BOT TAKEN COMBINED n={len(pn)} net=${eq-25000:.2f} win={100*(pn>0).mean():.0f}% avgwin=${pn[pn>0].mean():.2f} avgloss=${pn[pn<=0].mean():.2f} PF={pn[pn>0].sum()/-pn[pn<0].sum():.2f} maxDD={100*dd:.1f}%")
for x in R['short']: print(x['day'],x['sym'],x['ret'],end=' | ')
print()
