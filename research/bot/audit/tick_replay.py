"""Replay each A+ entry candle tick by tick. Order: buy-stop at trig, limit trig+0.05, reaches the market 0.5 s after the
trigger prints; stop order also 0.5 s delayed. Then 1-minute bars (stop first) with 1.5R target. 0.3% a side kept as spread/fees."""
import json, pickle, glob, warnings, os, numpy as np, datetime
warnings.simplefilter("ignore")
need={(r[1],r[2]) for r in pickle.load(open("a1_samebar.pkl","rb"))}
src=open("r33.py").read().split("TG = ")[0]
exec(src)
def T(x): return datetime.datetime.fromisoformat(x[:26].rstrip("Z")+"+00:00").timestamp() if "." in x else datetime.datetime.fromisoformat(x.rstrip("Z")+"+00:00").timestamp()
LAG=.5
rows=[]
for f in sorted(glob.glob("ticks/*.pkl")):
    r,tk=pickle.load(open(f,"rb")); _,d,s,j,k,e,st,both,rr,risk=r
    fac=RAWPC[(s,d)]/PC[(s,d)]
    M={}
    for dr in DIRS:
        g="%s/%s.json"%(dr,d)
        if os.path.exists(g):
            b=json.load(open(g)).get(s)
            if b: M=b;break
    A=ff(grid(M,d));c=A[:,3];l=A[:,2];e9=ema(c,9);trig=max(l[j-1],e9[j])+.01
    P=[(T(t),p/fac) for t,p,z in tk]
    state="wait";fill=None;res=None;why=None
    for t,p in P:
        if state=="wait":
            if p<=st: why="stop level first: order cancelled";break
            if p>=trig: state="trig";tt=t
        if state=="trig" and t>=tt+LAG:
            if p<=trig+.05/fac: fill=min(p,trig+.05/fac);state="in";ti=t
        elif state=="in" and p<=st: state="stopping";ts=t
        if state=="stopping" and t>=ts+LAG: res=min(p,st)/fill-1;why="stopped inside the entry candle";break
    if state=="stopping" and res is None: res=st/fill-1;why="stopped inside the entry candle"
    if fill is None: rows.append((d,s,both,why or "limit never filled",None));continue
    if res is None:
        why="alive after the entry candle";rk=fill-st;tgt=fill+1.5*rk
        for m in range(k+1,686):
            o_,h_,l_=A[m,0],A[m,1],A[m,2]
            if np.isnan(o_):continue
            if l_<=st:res=min(st,o_)/fill-1;break
            if h_>=tgt:res=max(tgt,o_)/fill-1;break
        else:res=A[685,3]/fill-1
    risk=(fill-st)/fill
    rows.append((d,s,both,why,(res-.006)/risk if risk>0 else None))
import collections
print(collections.Counter((r[2],r[3]) for r in rows))
for nm,lo,hi in(("2022-23","2022","2024"),("2024-25","2024","2026"),("2026","2026","2027"),("2024-26","2024","2027")):
    x=np.array([r[4] for r in rows if r[4] is not None and lo<=r[0]<hi]);b=np.random.default_rng(0).choice(x,(5000,len(x))).mean(1)
    print("%-8s n=%3d avg %+.3fR median %+.2f win %2.0f%% total %+.1fR  95%% CI %+.2f..%+.2f"%(nm,len(x),x.mean(),np.median(x),100*(x>0).mean(),x.sum(),*np.percentile(b,[2.5,97.5])))
pickle.dump(rows,open("a2_ticks.pkl","wb"))
