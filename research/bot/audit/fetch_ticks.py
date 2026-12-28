"""Tick truth for every A+ entry candle (2022-26): which came first, the buy trigger or the stop? And what would the
buy-stop-limit (limit +5c) really have paid with a 0.5 s delay. Bars after the entry candle decide the rest."""
import json,os,pickle,sys,datetime
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
from data_fetch import get
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
R=[r for r in pickle.load(open(os.path.join(os.environ["OLD_DATA"],"a1_samebar.pkl"),"rb")) if r[0]=="fixed"]
BAD=set("IWZ4CNRP7BUVHMQ9TL")
def one(r):
    _,d,s,j,k,e,st,both,rr,risk=r
    t0=datetime.datetime.combine(datetime.date.fromisoformat(d),datetime.time(4+k//60,k%60),ZoneInfo("America/New_York")).astimezone(datetime.timezone.utc)
    f=os.path.join(os.environ["OLD_DATA"],"ticks","%s_%s.pkl"%(d,s))
    if os.path.exists(f): return pickle.load(open(f,"rb"))
    out=[];tok=None
    for _ in range(12):
        p=dict(start=t0.isoformat().replace("+00:00","Z"),end=(t0+datetime.timedelta(seconds=60)).isoformat().replace("+00:00","Z"),limit=10000,feed="sip")
        if tok:p["page_token"]=tok
        x=get("/v2/stocks/%s/trades"%s,**p)
        out+=[(q["t"],q["p"],q["s"]) for q in (x.get("trades") or []) if not(set(q.get("c") or [])&BAD)]
        tok=x.get("next_page_token")
        if not tok:break
    pickle.dump((r,out),open(f,"wb"));return r,out
os.makedirs(os.path.join(os.environ["OLD_DATA"],"ticks"),exist_ok=True)
with ThreadPoolExecutor(5) as P:T=list(P.map(one,R))
print("candles",len(T),"no ticks",sum(not t for _,t in T),"ticks",sum(len(t) for _,t in T))
