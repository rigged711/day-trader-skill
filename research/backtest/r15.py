"""Round 15: with Momentum's VWAP + 9/20/50 filter doing the screening at 10:30, what else should change?
  pick:  'first'  = the top-ranked pick with a green first hour, skipped if it fails the filter (round 12)
         'walk'   = walk down the ranked list to the first pick with a green first hour that also passes the filter
  hot:   none / on the unfiltered 10:30 signals (round 12) / on the filtered signals themselves
Exit: half at +20%, trail the rest under the last 15-min low, flat 15:55. 2024-25 vs 2026."""
import json, collections
import numpy as np
src = open("mom1m.py").read(); exec(src[:src.index('print("screener picks')])
ns = {}; exec(open("r12.py").read().split("def one_day")[0], ns)
bars5, ema_ = ns["bars"], ns["ema"]
def passes(s, d):
    A = ff(grid(m1(d)[s], d)); o, h, l, c, v = bars5(A, 5); tp = (h + l + c) / 3; live = np.arange(len(c)) >= O // 5
    pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0)); j = 77
    e9, e20, e50 = ema_(c, 9)[j], ema_(c, 20)[j], ema_(c, 50)[j]
    return bool(c[j] > pv[j] / max(vv[j], 1e-9) and e9 > e20 > e50)
for r in rows:
    if r["R"]: r["ok"] = passes(r["s"], r["d"])
by = collections.defaultdict(list)
for r in rows: by[r["d"]].append(r)
EX = "half +20% then trail"; rk = lambda r: -r["rp"]
first, walk, raw = [], [], []
for d in sorted(by):
    lst = [r for r in sorted(by[d], key=rk) if r["R"]]
    if not lst: continue
    raw.append((d, lst[0]["s"], lst[0]["R"][EX], lst[0]["ok"]))
    w = [r for r in lst if r["ok"]]
    if w: walk.append((d, w[0]["s"], w[0]["R"][EX]))
def hot(stream, keep):
    out = []; hist = []
    for t in stream:
        if len(hist) >= 10 and sum(hist[-10:]) > 0 and keep(t): out.append(t[:3])
        hist.append(t[2])
    return out
V = {"first, no hot filter": [t[:3] for t in raw if t[3]],
     "first, hot on all 10:30 signals (round 12)": hot(raw, lambda t: t[3]),
     "first, hot on filtered signals": hot([t for t in raw if t[3]], lambda t: True),
     "walk, no hot filter": walk,
     "walk, hot on walk signals": hot(walk, lambda t: True),
     "no VWAP filter, hot (round 9 rule)": hot(raw, lambda t: True)}
out = {}
for nm, tr in V.items():
    a = [t[2] for t in tr if t[0] < "2026"]; b = [t[2] for t in tr if t[0] >= "2026"]
    out[nm] = dict(dev=[len(a), float(np.mean(a))], hold=[len(b), float(np.mean(b))], trades=tr)
    print("%-44s 2024-25 n=%3d avg %+6.2f%% win %2.0f%% | 2026 n=%3d avg %+6.2f%% win %2.0f%%" % (nm, len(a), 100 * np.mean(a), 100 * np.mean(np.array(a) > 0), len(b), 100 * np.mean(b), 100 * np.mean(np.array(b) > 0)))
json.dump(out, open("r15.json", "w"), default=float)
