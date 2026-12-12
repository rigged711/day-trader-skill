"""Long split by the pick's opening gap and by the first hour's size (from raw daily bars)."""
import pickle, json, os, numpy as np
exec(open("r22a.py").read().split("days = sorted(CL)")[0])
RAW = json.load(open(os.environ.get("RAWD", "alp/daily_raw.json")))
G = {}
for s, R in RAW.items():
    for i in range(1, len(R)): G[(s, R[i][0])] = (R[i][1] / R[i - 1][4] - 1, R[i - 1][4])
days = sorted(CL)
top = [(d, L[0]["ret"], dict(L[0], g=G.get((L[0]["sym"], d), (0, 0))[0])) for d in days for L in [[x for x in CL[d] if x["ok"]]] if L]
for nm, f in (("all", lambda x: True), ("gap < 0", lambda x: x["g"] < 0), ("gap 0-10%", lambda x: 0 <= x["g"] < .1), ("gap 10%+", lambda x: x["g"] >= .1), ("gap 0%+", lambda x: x["g"] >= 0), ("gap 5%+", lambda x: x["g"] >= .05)):
    show("L0 hot+VWAP, " + nm, hot(top, lambda x, f=f: x["vw"] and f(x)))
