"""pit.py for 2022-2023: point-in-time screener picks and short candidates from alp/daily_raw_old.json and
alp/daily_old.json, then the stock-days whose 1-minute bars are needed (pit_old_need.json)."""
import json, collections, glob, datetime, bisect
import numpy as np
ss = open("screener.py").read(); exec(ss[ss.index("tk = json.load"):ss.index("rows = []")])
RAW = json.load(open("alp/daily_raw_old.json")); ADJ = json.load(open("alp/daily_old.json"))
picks = []; shorts = []
for s, R in RAW.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    A = {r[0]: r for r in ADJ.get(s, [])}
    for i in range(21, len(R)):
        d, o, h, l, c, v = R[i]
        if i + 1 < len(R) and 1 <= c < 20 and v >= 5e6:
            avg = np.mean([r[5] for r in R[i - 20:i]])
            if avg > 0 and v >= 2 * avg:
                sh = shares_on(s, d)
                if sh is not None and sh < 2e7 and sh * c < 2e9:
                    picks.append(dict(sym=s, d=R[i + 1][0], screen_day=d, rp=(c - l) / max(1e-9, h - l)))
        pc = R[i - 1][4]; a0, a1 = A.get(R[i - 1][0]), A.get(d)
        if a0 and a1 and pc >= 1 and o >= 3 and a1[1] >= 1.6 * a0[4] and "2022-01-01" <= d < "2024-01-01":
            shorts.append(dict(sym=s, d=d, pc_raw=pc, open_raw=o))
picks = [p for p in picks if "2022-01-01" <= p["d"] < "2024-01-01"]
print("2022-23 picks:", len(picks), " short candidates:", len(shorts))
json.dump(picks, open("pit_old_picks.json", "w")); json.dump(shorts, open("pit_old_short.json", "w"))
need = collections.defaultdict(set)
for p in picks + shorts: need[p["d"]].add(p["sym"])
json.dump({d: sorted(v) for d, v in need.items()}, open("pit_old_need.json", "w"))
print("stock-days:", sum(map(len, need.values())), "on", len(need), "days")
