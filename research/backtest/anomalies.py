"""Documented anomalies, daily portfolios. DEV = 2024-2025, HOLDOUT = 2026 (looked at once).
Row: date, open, 10:30, 15:30, close, vol, high, low."""
import json, math, collections
import numpy as np
D = json.load(open("daily3y.json")); HOLD = "2026-01-01"
IDX = ("SPY", "QQQ", "IWM")
def stats(series, cost_per_day=0.0):
    """series: {date: daily return}. -> dev / holdout summaries."""
    out = []
    for lo, hi in (("0", HOLD), (HOLD, "9")):
        r = np.array([v - cost_per_day for d, v in sorted(series.items()) if lo <= d < hi])
        if len(r) < 20: out.append("n/a"); continue
        t = r.mean() / (r.std(ddof=1) / math.sqrt(len(r)))
        sh = r.mean() / r.std() * math.sqrt(252)
        out.append("%+5.1f bps/day t%+4.1f Sharpe %+4.1f total %+6.1f%%" % (r.mean() * 1e4, t, sh, (np.prod(1 + r) - 1) * 100))
    return out
def show(name, series, cost=0.0):
    a, b = stats(series, cost); print("  %-46s | DEV %-48s | 2026 %s" % (name, a, b))

print("=== A. Index ETFs (cost 1 bp a side)")
for s in IDX:
    rows = D[s]
    bh = {rows[i][0]: rows[i][4] / rows[i - 1][4] - 1 for i in range(1, len(rows))}
    on = {rows[i][0]: rows[i][1] / rows[i - 1][4] - 1 for i in range(1, len(rows))}
    intra = {r[0]: r[4] / r[1] - 1 for r in rows}
    show("%s buy & hold" % s, bh)
    show("%s overnight only (buy close, sell open)" % s, on, .0002)
    show("%s daytime only (buy open, sell close)" % s, intra, .0002)
    # first hour (prev close -> 10:30) predicts last half hour (15:30 -> close)
    lh = {}
    for i in range(1, len(rows)):
        f = rows[i][2] / rows[i - 1][4] - 1
        if f != 0: lh[rows[i][0]] = np.sign(f) * (rows[i][4] / rows[i][3] - 1)
    show("%s last-half-hour momentum" % s, lh, .0002)

print("\n=== B. Liquid stocks (price>=$10, 20-day avg $vol>=$20M), cost 5 bps a side")
# panel
dates = sorted({r[0] for s, rows in D.items() if s not in IDX for r in rows})
di = {d: i for i, d in enumerate(dates)}
N = len(dates)
syms = [s for s in D if s not in IDX]
O = np.full((len(syms), N), np.nan); C = O.copy(); V = O.copy()
for a, s in enumerate(syms):
    for r in D[s]:
        i = di[r[0]]; O[a, i], C[a, i], V[a, i] = r[1], r[4], r[5]
DV = C * V
adv = np.full_like(DV, np.nan)
for i in range(20, N): adv[:, i] = np.nanmean(DV[:, i - 20:i], axis=1)
def port(sig_fn, k=20, cost=.0005, legs=2):
    """sig_fn(i) -> (scores over syms, returns over syms); buy the k lowest scores. Daily return series."""
    out = {}
    for i in range(21, N - 1):
        sc, ret = sig_fn(i)
        ok = (C[:, i] >= 10) & (adv[:, i] >= 2e7) & np.isfinite(sc) & np.isfinite(ret)
        if ok.sum() < 200: continue
        idx = np.where(ok)[0]; pick = idx[np.argsort(sc[idx])[:k]]
        out[dates[i + 1] if legs else dates[i]] = np.mean(ret[pick]) - 2 * cost
    return out
r1 = lambda i: C[:, i] / C[:, i - 1] - 1
show("1-day losers: buy at close, sell next close", port(lambda i: (r1(i), C[:, i + 1] / C[:, i] - 1)))
show("1-day losers: buy at close, sell next open", port(lambda i: (r1(i), O[:, i + 1] / C[:, i] - 1)))
show("1-day WINNERS short: close -> next close", port(lambda i: (-r1(i), -(C[:, i + 1] / C[:, i] - 1))))
show("5-day losers: buy close, hold 1 day", port(lambda i: (C[:, i] / C[:, i - 5] - 1, C[:, i + 1] / C[:, i] - 1)))
# same-day: gap down at the open, buy open sell close (decision at open of day i+1)
show("biggest gap-downs: buy open, sell close", port(lambda i: (O[:, i + 1] / C[:, i] - 1, C[:, i + 1] / O[:, i + 1] - 1)))
show("biggest gap-ups SHORT: open -> close", port(lambda i: (-(O[:, i + 1] / C[:, i] - 1), -(C[:, i + 1] / O[:, i + 1] - 1))))
allon = {}
for i in range(21, N - 1):
    ok = (C[:, i] >= 10) & (adv[:, i] >= 2e7)
    rr = O[ok, i + 1] / C[ok, i] - 1; rr = rr[np.isfinite(rr)]
    if len(rr) > 200: allon[dates[i + 1]] = rr.mean() - .001
show("all liquid stocks overnight (close -> open)", allon)
