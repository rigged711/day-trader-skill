"""The 5-filter nightly screener, tested on what the picks do the NEXT day.
Filters at the close of day t: price < $20 (and >= $1), volume >= 5M shares, volume >= 2x its 20-day average,
shares outstanding < 20M (SEC, as filed >= 14 days earlier; float <= shares out), market cap < $2B.
Cost per side COST (low floats have wide spreads). DEV = 2024-2025, HOLDOUT = 2026."""
import os as _os, sys as _sys
BT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import json, glob, math, collections, datetime, os, bisect
import numpy as np
COST = float(os.environ.get("COST", "0.003"))
D = json.load(open("daily3y.json"))
tk = json.load(open("sec/tickers.json"))
cik_of = {v["ticker"].upper(): v["cik_str"] for v in tk.values()}
shares = collections.defaultdict(list)            # cik -> [(end_date, shares)]
for f in sorted(glob.glob("sec/CY*I.json")):
    for r in json.load(open(f))["data"]:
        shares[r["cik"]].append((r["end"], r["val"]))
for k in shares: shares[k].sort()
def shares_on(sym, d):
    c = cik_of.get(sym.replace(".", "-").upper()) or cik_of.get(sym.upper())
    if c is None or c not in shares: return None
    lim = (datetime.date.fromisoformat(d) - datetime.timedelta(days=14)).isoformat()
    lst = shares[c]; i = bisect.bisect_right([e for e, _ in lst], lim) - 1
    return lst[i][1] if i >= 0 else None
rows = []   # one per (stock, day t) that passes the liquidity basics; flags for each filter
for s, R in D.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    for i in range(21, len(R) - 1):
        d, o, p1030, p1530, c, v, h, l = R[i]
        if not (1 <= c < 20) or v < 1e6: continue
        avg = np.mean([r[5] for r in R[i - 20:i]])
        if avg <= 0: continue
        sh = shares_on(s, d)
        n = R[i + 1]
        rows.append(dict(sym=s, d=n[0], vol5m=v >= 5e6, rvol2=v / avg >= 2, float20=(sh is not None and sh < 2e7),
                         known=sh is not None, cap2b=(sh is not None and sh * c < 2e9), dayret=c / R[i - 1][4] - 1,
                         gap=n[1] / c - 1, oc=n[4] / n[1] - 1, o1030=n[2] / n[1] - 1, hi=n[6] / n[1] - 1, lo=n[7] / n[1] - 1,
                         on=n[1] / c - 1))
print("stock-days with price $1-20 and >=1M shares: %d" % len(rows))
def st(sel, key, side=1, cost=COST):
    out = []
    for lo, hi in (("0", "2026"), ("2026", "9")):
        rr = [r for r in sel if lo <= r["d"] < hi]
        if len(rr) < 15: out.append("n=%4d" % len(rr)); continue
        by = collections.defaultdict(list)
        for r in rr: by[r["d"]].append(side * r[key] - 2 * cost)
        x = np.array([side * r[key] - 2 * cost for r in rr]); dr = np.array([np.mean(v) for v in by.values()])
        t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
        out.append("n=%5d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+5.1f" % (len(x), x.mean() * 100, np.median(x) * 100, (x > 0).mean() * 100, t))
    return " | ".join(out)
full = lambda r: r["vol5m"] and r["rvol2"] and r["float20"] and r["cap2b"]
P = [r for r in rows if full(r)]
print("passes all 5 filters: %d stock-days, %d stocks, avg %.1f picks per day" % (len(P), len({r['sym'] for r in P}), len(P) / max(1, len({r['d'] for r in P}))))
print("\nNEXT DAY, %d bps a side.   columns: DEV 2024-25 | HOLDOUT 2026" % (COST * 1e4))
print("  %-40s %s" % ("buy open, sell close", st(P, "oc")))
print("  %-40s %s" % ("SHORT open, cover close", st(P, "oc", -1)))
print("  %-40s %s" % ("buy open, sell 10:30", st(P, "o1030")))
print("  %-40s %s" % ("hold overnight (buy close t, sell open)", st(P, "on")))
hi = np.array([r["hi"] for r in P]); lo = np.array([r["lo"] for r in P])
print("  next-day high vs open: median %+.1f%%, >=+10%% on %.0f%% of picks, >=+50%% on %.1f%%;  low vs open: median %+.1f%%" % (
    np.median(hi) * 100, (hi >= .1).mean() * 100, (hi >= .5).mean() * 100, np.median(lo) * 100))
print("\nDoes each filter add anything? (buy open -> close next day, same cost)")
ctrl = {
  "all 5 filters": P,
  "drop float filter (float >= 20M)": [r for r in rows if r["vol5m"] and r["rvol2"] and r["known"] and not r["float20"] and r["cap2b"]],
  "drop rvol filter (rvol < 2)": [r for r in rows if r["vol5m"] and not r["rvol2"] and r["float20"] and r["cap2b"]],
  "drop 5M volume (1M-5M shares)": [r for r in rows if not r["vol5m"] and r["rvol2"] and r["float20"] and r["cap2b"]],
  "all 5 + stock was UP >=20% today": [r for r in P if r["dayret"] >= .2],
  "all 5 + stock was DOWN today": [r for r in P if r["dayret"] < 0],
}
for k, v in ctrl.items(): print("  %-40s %s" % (k, st(v, "oc")))
json.dump([{k: (bool(v) if isinstance(v, (bool, np.bool_)) else v) for k, v in r.items()} for r in P], open("screener_picks.json", "w"))
