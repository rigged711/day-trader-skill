"""Anatomy of big small-cap runs (3 years, all listed stocks under $20): when does the move happen,
and was the stock on Momentum's screener the night before?"""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import json, numpy as np, collections
D = json.load(open("daily3y.json")); P = json.load(open("screener_picks.json"))
onscreen = {(p["sym"], p["d"]) for p in P}
ev = []
for s, R in D.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    for i in range(21, len(R)):
        d, o, p1030, p1530, c, v, h, l = R[i]; pc = R[i - 1][4]
        if not (0.5 <= pc < 20) or not o or not pc: continue
        if h / pc - 1 >= 1.0:   # traded at least +100% above yesterday's close at some point
            ev.append(dict(s=s, d=d, gap=o / pc - 1, hi_open=h / o - 1, oc=c / o - 1, cc=c / pc - 1, o1030=p1030 / o - 1 if p1030 else np.nan,
                           r1030c=c / p1030 - 1 if p1030 else np.nan, screen=(s, d) in onscreen, v=v * c))
print("stock-days that hit +100% vs prior close:", len(ev), " (", len({e["s"] for e in ev}), "stocks )")
a = lambda k: np.array([e[k] for e in ev], float)
print("share of the move done by the open (gap / total high): median %.0f%%" % (100 * np.nanmedian(a("gap") / (a("gap") + 1e-9) / ((1 + a("gap")) * (1 + a("hi_open")) - 1) * a("gap")) if False else 100 * np.nanmedian(np.log1p(a("gap")) / np.log1p((1 + a("gap")) * (1 + a("hi_open")) - 1))))
print("gap at the open: median %+.0f%%" % (100 * np.median(a("gap"))))
print("on Momentum's screener the night before: %d of %d (%.0f%%)" % (sum(e["screen"] for e in ev), len(ev), 100 * np.mean(a("screen"))))
print("if you bought the OPEN of every one of them: avg %+.1f%%, median %+.1f%%, win %.0f%%" % (100 * np.mean(a("oc")), 100 * np.median(a("oc")), 100 * np.mean(a("oc") > 0)))
print("bought at 10:30 (still up big): avg %+.1f%% median %+.1f%%" % (100 * np.nanmean(a("r1030c")), 100 * np.nanmedian(a("r1030c"))))
# the honest denominator: gappers that LOOKED like they could be this, i.e. every +30% gap at the open
g = []
for s, R in D.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    for i in range(21, len(R)):
        d, o, p1030, p1530, c, v, h, l = R[i]; pc = R[i - 1][4]
        if not (0.5 <= pc < 20) or not o: continue
        if o / pc - 1 >= 0.30 and v * c >= 2e6: g.append((d, s, c / o - 1, h / pc - 1 >= 1.0))
g = np.array([(x[2], x[3]) for x in g], float)
print("\nall gap-ups of +30%% or more (liquid): %d. Of them, %d went on to +100%% (%.1f%%)." % (len(g), g[:, 1].sum(), 100 * g[:, 1].mean()))
print("buy every one at the open, sell at the close: avg %+.1f%%, median %+.1f%%, win %.0f%%" % (100 * g[:, 0].mean(), 100 * np.median(g[:, 0]), 100 * (g[:, 0] > 0).mean()))
big = sorted(ev, key=lambda e: -((1 + e["gap"]) * (1 + e["hi_open"])))[:12]
print("\nbiggest 12:")
for e in big: print("  %-6s %s gap %+5.0f%%, open->high %+5.0f%%, open->close %+5.0f%%, screener night before: %s" % (e["s"], e["d"], 100 * e["gap"], 100 * e["hi_open"], 100 * e["oc"], e["screen"]))
