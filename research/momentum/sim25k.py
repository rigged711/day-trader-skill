"""$25,000 account simulations for the page. Same rules for every method:
up to K trades a day, each POS of current equity, no margin, costs already in each trade's return,
compounding daily. More signals than K: a fixed-seed random K. Output: sim25k.json."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import json, collections, math, numpy as np, os, sys
START = 25000.0
def equity(trades, K=4, pos=0.25, seed=1, dates=None):
    rng = np.random.default_rng(seed); by = collections.defaultdict(list)
    for d, r in trades: by[d].append(r)
    days = sorted(set(dates or []) | set(by))
    eq = START; curve = []; n = 0; wins = 0; worst = 0; dayret = []
    for d in days:
        rs = by.get(d, [])
        if len(rs) > K: rs = list(rng.choice(rs, K, replace=False))
        pnl = sum(eq * pos * r for r in rs)
        dayret.append(pnl / eq if eq else 0)
        eq += pnl; n += len(rs); wins += sum(1 for r in rs if r > 0); worst = min([worst] + list(rs))
        curve.append([d, round(eq, 2)])
    e = np.array([c[1] for c in curve]); peak = np.maximum.accumulate(e)
    dd = float(((e - peak) / peak).min()) if len(e) else 0
    return dict(curve=curve, final=round(eq, 2), ret=eq / START - 1, maxdd=dd, trades=n,
                win=wins / n if n else 0, worst_trade=float(worst), days=len(days),
                best_day=float(max(dayret)) if dayret else 0, worst_day=float(min(dayret)) if dayret else 0)
D = json.load(open("daily3y.json"))
spy = D["SPY"]
def spy_bh(lo, hi):
    rows = [r for r in spy if lo <= r[0] <= hi]
    base = rows[0][1]
    return [[r[0], round(START * r[4] / base, 2)] for r in rows]
out = {"three_year": {}, "sixty_day": {}}
# ---- 3-year window
M = json.load(open("mom_hourly_best.json"))
V = {tuple(v["key"]): v for v in M["variants"]}
pre = V[tuple(M["best"])]
alt = V[("1h-high break", "close", "biggest day-1 gain", 1)]
lo3 = min(t[0] for t in pre["trades"]); hi3 = max(r[0] for r in spy)
days3 = [r[0] for r in spy if lo3 <= r[0] <= hi3]
out["three_year"]["Momentum selective (pre-committed): top pick, first hour holds, buy 10:30, 2R"] = dict(
    equity([(t[0], t[2]) for t in pre["trades"]], K=1, dates=days3), group="momentum")
out["three_year"]["Momentum selective: top pick, first-hour-high break, hold to close"] = dict(
    equity([(t[0], t[2]) for t in alt["trades"]], K=1, dates=days3), group="momentum")
P = json.load(open("screener_picks.json"))
out["three_year"]["Momentum screener, every pick: buy open, sell close (up to 4 a day)"] = dict(
    equity([(p["d"], p["oc"] - 0.006) for p in P], K=4, dates=days3), group="momentum")
S = json.load(open("h1_snap.json")); seen = set(); fade = []
for s in S:
    if s[5] >= 3 and s[6] >= .05 and (s[0], s[1]) not in seen:
        seen.add((s[0], s[1])); fade.append((s[1], -s[8] - 0.004))
out["three_year"]["Spike fade (short a 3x-volume small cap up 5% in an hour, cover in 60 min)"] = dict(
    equity(fade, K=4, dates=days3), group="other")
out["three_year"]["SPY buy and hold"] = dict(curve=spy_bh(lo3, hi3), group="benchmark")
c = out["three_year"]["SPY buy and hold"]["curve"]; e = np.array([x[1] for x in c])
out["three_year"]["SPY buy and hold"].update(final=float(e[-1]), ret=float(e[-1] / START - 1), trades=1,
    maxdd=float(((e - np.maximum.accumulate(e)) / np.maximum.accumulate(e)).min()))
# ---- 60-day window (5-minute bars)
C = json.load(open("combo_trades.json"))
lo6 = "2026-09-21"; days6 = [r[0] for r in spy if r[0] >= lo6]
out["sixty_day"]["Momentum full routine: screener picks + his setups + break rules next day, 2R (up to 2 a day)"] = dict(
    equity([(t[2], t[3]["2R"] - 0.006) for t in C], K=2, dates=days6), group="momentum")
V3 = json.load(open("video3.json"))
out["sixty_day"]["Momentum's 3 setups on every small cap, 2R (up to 4 a day)"] = dict(
    equity([(t[3], t[4]["2R"] - 0.004) for t in V3 if t[0] == "small"], K=4, dates=days6), group="momentum")
ns = {}
src = open("gapshort5.py").read().split('print("cost 10 bps')[0]
exec(src, ns)
gs = ns["pick"](5, 1e9, 0.02, 10)
out["sixty_day"]["Gap-up short, realistic 9:35 entry, stop above high (up to 4 a day)"] = dict(
    equity([(r[0], r[4]["9:35 stop"] - 0.002) for r in gs], K=4, dates=days6), group="other")
out["sixty_day"]["SPY buy and hold"] = dict(curve=spy_bh(lo6, hi3), group="benchmark")
c = out["sixty_day"]["SPY buy and hold"]["curve"]; e = np.array([x[1] for x in c])
out["sixty_day"]["SPY buy and hold"].update(final=float(e[-1]), ret=float(e[-1] / START - 1), trades=1,
    maxdd=float(((e - np.maximum.accumulate(e)) / np.maximum.accumulate(e)).min()))
# the 192-variant scatter (DEV vs 2026 average per trade)
out["variants"] = [dict(key=v["key"], dev=v["dev"]["avg"], hold=v["hold"]["avg"], dev_n=v["dev"]["n"], hold_n=v["hold"]["n"]) for v in M["variants"]]
json.dump(out, open("sim25k.json", "w"))
for w in ("three_year", "sixty_day"):
    print("==", w)
    for k, v in out[w].items():
        print("  $%10s  %+7.1f%%  maxDD %6.1f%%  trades %5s  %s" % ("{:,.0f}".format(v["final"]), v["ret"] * 100, v["maxdd"] * 100, v.get("trades"), k))
