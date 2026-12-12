import json, math, collections, os
import numpy as np
T = json.load(open("sweeps.json"))
COST = {"large": 0.0005, "small": 0.002}
dates = sorted({t[3] for t in T}); cut = dates[len(dates) // 2]
def st(rows, ex, uni):
    rows = [r for r in rows if ex in r[5]]
    if len(rows) < 10: return None
    c = COST[uni]
    r = np.array([x[5][ex][0] - 2 * c for x in rows])
    by = collections.defaultdict(list)
    for x, v in zip(rows, r): by[x[3]].append(v)
    dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return dict(n=len(r), avg=r.mean() * 100, win=(r > 0).mean() * 100, t=t)
g = collections.defaultdict(list)
for t in T: g[(t[0], t[1])].append(t)
rows = []
for (uni, name), tr in g.items():
    for ex in ("1R", "2R", "close", "level"):
        a = st([x for x in tr if x[3] < cut], ex, uni); b = st([x for x in tr if x[3] >= cut], ex, uni)
        if a and b: rows.append((uni, name, ex, a, b))
rows.sort(key=lambda r: -r[3]["t"])
f = lambda s: "n=%5d %+6.2f%% w%3.0f%% t%+5.1f" % (s["n"], s["avg"], s["win"], s["t"])
print("cost: large 5 bps/side, small 20 bps/side.  train < %s <= test" % cut)
print("%-6s %-32s %-5s | %-29s | %-29s" % ("uni", "setup", "exit", "TRAIN", "TEST"))
for uni, name, ex, a, b in rows:
    flag = "  <== holds" if a["t"] > 2 and b["t"] > 2 else ("  < both +" if a["avg"] > 0 and b["avg"] > 0 else "")
    print("%-6s %-32s %-5s | %s | %s%s" % (uni, name, ex, f(a), f(b), flag))
print("\ncombos: %d; positive both halves: %d; t>2 both halves: %d" % (len(rows), sum(1 for r in rows if r[3]["avg"] > 0 and r[4]["avg"] > 0), sum(1 for r in rows if r[3]["t"] > 2 and r[4]["t"] > 2)))
