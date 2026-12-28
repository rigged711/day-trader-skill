"""Audit of the 10:00 short (r21/best_rules4). Look-ahead in r21: (a) the 'under the pre-market high' test read the close of the
10:00 candle, but entries were allowed inside that candle; (b) the day's stock was the top candidate AMONG THOSE THAT TRIGGERED by
11:00, which nobody knows at 10:00. Fixed: pick at 9:59 by pre-market dollars, then wait for the trigger. The stop is live in the
entry candle; stop fills get slippage."""
import json, os, collections, warnings, numpy as np, sys
from multiprocessing import Pool
warnings.simplefilter("ignore")
exec(open("r12.py").read().split("def one_day")[0])
shorts=collections.defaultdict(list)
for p in json.load(open("pit_short.json")):
    if p["pc_raw"]<20: shorts[p["d"]].append(p)
def sim(A1,m,e,st,slip,samebar):
    tgt=e-2*(st-e)
    if samebar and A1[m,1]>=st: return (e-st*(1+slip))/e
    for k in range(m+1,686):
        o,h,l,c,v=A1[k]
        if h>=st: return (e-max(st,o)*(1+slip))/e
        if l<=tgt: return (e-min(tgt,o))/e
    return (e-A1[685,3])/e
def day(d):
    M={}
    for dr in("alp/m1","alp/m1x","alp/m1p"):
        f="%s/%s.json"%(dr,d)
        if os.path.exists(f):
            for s,b in json.load(open(f)).items():M.setdefault(s,b)
    C_=[]
    for p in shorts[d]:
        if p["sym"] not in M: continue
        A1=ff(grid(M[p["sym"]],d))
        if np.isnan(A1[O,0]) or np.isnan(A1[685,3]):continue
        pre=A1[:O,1];pmh=np.nanmax(pre) if np.any(~np.isnan(pre)) else A1[O,0]
        C_.append((float(np.nansum(np.nan_to_num(A1[:O-2,3])*A1[:O-2,4])),p["sym"],pmh,A1))
    out=[]
    for mode in("old","fixed"):
        best=None
        for dv,s,pmh,A1 in sorted(C_,key=lambda x:-x[0]):
            if not A1[O+30 if mode=="old" else O+29,3]<pmh: continue
            lo=np.nanmin(A1[O+25:O+30,2])
            m=next((m for m in range(O+30,O+90) if A1[m,2]<lo),None)
            if m is None:
                if mode=="old": continue
                break
            e=min(A1[m,0],lo);st=min(max(np.nanmax(A1[O:m,1]),e*1.03),e*1.25)
            best=(s,m,float(e),float(st),A1);break
        if best:
            s,m,e,st,A1=best
            out.append((mode,d,s,(st-e)/e)+tuple(sim(A1,m,e,st,sl,sb)-.006-bw for sl,sb,bw in((0,False,.01),(.01,True,.01),(.01,True,.03))))
    return out
with Pool(3) as P:R=[r for x in P.imap(day,sorted(shorts),chunksize=8) for r in x]
for mode,col,nm in(("old",4,"as documented"),("fixed",4,"selection fixed"),("fixed",5,"+1% stop slippage, same-candle stop"),("fixed",6,"+3% borrow instead of 1%")):
    for a,lo,hi in(("2024-25","2024","2026"),("2026","2026","2027")):
        x=np.array([r[col] for r in R if r[0]==mode and lo<=r[1]<hi]);print("%-38s %-8s n=%3d avg %+.2f%% win %2.0f%% t %+.1f"%(nm,a,len(x),100*x.mean(),100*(x>0).mean(),x.mean()/x.std(ddof=1)*len(x)**.5))
r=[r[3] for r in R if r[0]=="fixed"];print("stop distance: median %.0f%% mean %.0f%%; at 20%% of the account the average trade risks %.1f%% of it"%(100*np.median(r),100*np.mean(r),20*np.mean(r)))
