"""Point-in-time lists from unadjusted (raw) daily bars, as the bot sees them live:
  picks: Momentum's screener at the close of day t (raw close $1-20, raw volume >= 5M and >= 2x its prior 20-day average,
         SEC shares outstanding < 20M as filed >= 14 days before, raw close x shares < $2B), traded on the next session.
  short: gap-ups whose raw prior close is >= $1 and raw open >= $3, gap >= 60% (gap from split-adjusted bars, so a split
         on that day is not a gap).
Then fetches 1-minute bars for any stock-day not already downloaded (alp/m1p/). Writes pit_picks.json, pit_short.json."""
import json, os, time, collections, datetime, bisect, glob
import numpy as np
ss = open("screener.py").read(); exec(ss[ss.index("tk = json.load"):ss.index("rows = []")])   # shares_on (SEC)
RAW = json.load(open("alp/daily_raw.json")); ADJ = json.load(open("alp/daily.json"))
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
        if a0 and a1 and pc >= 1 and o >= 3 and a1[1] >= 1.6 * a0[4] and d >= "2024-01-01":
            shorts.append(dict(sym=s, d=d, pc_raw=pc, open_raw=o))
picks = [p for p in picks if p["d"] >= "2024-01-01"]
print("point-in-time screener picks:", len(picks), " short candidates:", len(shorts))
json.dump(picks, open("pit_picks.json", "w")); json.dump(shorts, open("pit_short.json", "w"))
have = collections.defaultdict(set)
for dr in ("alp/m1", "alp/m1x"):
    for f in glob.glob(dr + "/*.json"):
        d = os.path.basename(f)[:-5]; have[d] |= set(json.load(open(f)))
need = collections.defaultdict(set)
for p in picks + shorts:
    if p["sym"] not in have[p["d"]]: need[p["d"]].add(p["sym"])
print("stock-days missing 1-minute bars:", sum(map(len, need.values())), "on", len(need), "days")
json.dump({d: sorted(v) for d, v in need.items()}, open("pit_need.json", "w"))
