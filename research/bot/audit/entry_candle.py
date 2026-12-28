"""Audit: how many A+ entries were dropped because the entry candle touched BOTH the buy trigger and the stop?
Same rule and data as r34/r35 (60%+ gap, buy 10%+ over VWAP, first setup, 1.5R, 0.3% a side)."""
import json, os, pickle, warnings, sys
import numpy as np
from multiprocessing import Pool
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
def seq2(A,ok,vw,pc,mode):
    o,h,l,c=A[:,0],A[:,1],A[:,2],A[:,3]; e9=ema(c,9)
    j=O
    while j<O+60:
        if not ok[j] or not c[j-1]>=1.3*pc: j+=1; continue
        trig=max(l[j-1],e9[j])+0.01; st=l[j]-0.01; got=None
        for k in range(j+1,min(j+4,686)):
            if np.isnan(h[k]): continue
            both=l[k]<=st and h[k]>=trig
            if l[k]<=st and not both: break
            if both and mode=="old": break
            if h[k]>=trig:
                e=max(o[k],trig)
                if 0<(e-st)/e<=.10: got=(j,k,e,st,both)
                break
        if got: return got
        j+=1
def day(d):
    M={};out=[]
    for dr in DIRS:
        f="%s/%s.json"%(dr,d)
        if os.path.exists(f):
            for s,b in json.load(open(f)).items(): M.setdefault(s,b)
    for s,b in M.items():
        pc,rpc=PC.get((s,d)),RAWPC.get((s,d))
        if not pc or not rpc or not 1<=rpc<20: continue
        A=ff(grid(b,d));h=A[:,1]
        if not np.nanmax(h[O:O+60])>=1.3*pc: continue
        o,l,c,v=A[:,0],A[:,2],A[:,3],np.nan_to_num(A[:,4]);e9,e20,e50=ema(c,9),ema(c,20),ema(c,50);cv=np.cumsum(v)
        vw=np.cumsum(np.nan_to_num((h+l+c)/3)*v)/np.maximum(cv,1)
        pm=np.array([np.nanmin(l[max(j-11,0):max(j-1,1)]) if j>11 else np.nan for j in range(len(c))])
        ok=(l<np.roll(l,1))&(l<e9)&(l>pm)&(cv>=5e5)&np.roll((e9>e20)&(e20>e50)&(c>e9),1);ok[:61]=False
        for mode in("old","fixed"):
            g=seq2(A,ok,vw,pc,mode)
            if not g: continue
            j,k,e,st,both=g
            if e/pc<1.6 or e/vw[k-1]<=1.10: continue
            risk=(e-st)/e; x=st/e-1 if both else exit_at(A,k,e,st,1.5)
            out.append((mode,d,s,j,k,float(e),float(st),bool(both),float((x-.006)/risk),float(risk)))
    return out
if __name__=="__main__":
    with Pool(4) as P: R=[r for rs in P.imap(day,days,chunksize=8) for r in rs]
    pickle.dump(R,open("a1_samebar.pkl","wb"))
    for m in("old","fixed"):
        for nm,lo,hi in(("2022-23","2022","2024"),("2024-25","2024","2026"),("2026","2026","2027"),("2024-26","2024","2027")):
            x=np.array([r[8] for r in R if r[0]==m and lo<=r[1]<hi]);b=sum(r[7] for r in R if r[0]==m and lo<=r[1]<hi)
            print("%-6s %-8s n=%3d (same-candle stop %3d) avg %+.3fR win %2.0f%% total %+.1fR"%(m,nm,len(x),b,x.mean(),100*(x>0).mean(),x.sum()))
