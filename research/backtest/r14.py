"""Round 14: Momentum's entries used where they belong: on the stock the 10:30 rule already chose (hot filter on).
Same exit for everything: half at +20%, the rest trails under the last 15 minutes' low (once +20% is hit), flat 15:55.
  A  baseline: buy 10:31 open, stop at the first-hour low (max 20%)
  B  VWAP filter (round 12): A, only if above VWAP and 5-min 9 > 20 > 50 at 10:30
  C  one-candle entry on the same stock, 10:30-12:00 (5-min, wick >= half, confluence VWAP / 9 EMA / pre-market high),
     buy-stop above it, stop at the wick low. No candle, no trade.
  D  B, plus a one-candle re-entry later the same day if B's trade stops out (one re-entry)
  E  second chance: when B rejects the stock at 10:30, buy it if a 5-min bar closes back above VWAP with 9 > 20 before 12:00
     (next minute's open, stop at that bar's low), on top of B
2024-25 vs 2026, each a single pre-stated rule."""
import json, collections
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
L = json.load(open("best_rules.json"))["long"]
def pb_exit(A, k, e, stop):
    stop = min(max(stop, e * 0.8), e * 0.99); st = stop; half = None; armed = False
    for m in range(k + 1 if k > O + 60 else k, 686):
        o, h, l, c, v = A[m]
        if l <= st: x = min(st, o) / e - 1; return (x if half is None else 0.5 * half + 0.5 * x) - 2 * C, m
        if half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
        if armed and m >= O + 63: st = max(st, np.nanmin(A[m - 15:m, 2]))
    x = A[685, 3] / e - 1; return (x if half is None else 0.5 * half + 0.5 * x) - 2 * C, 686
def ind(A):
    o, h, l, c, v = bars(A, 5); tp = (h + l + c) / 3; live = np.arange(len(c)) >= O // 5
    pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0))
    with np.errstate(all="ignore"): vw = np.where(vv > 0, pv / vv, np.nan)
    return o, h, l, c, vw, ema(c, 9), ema(c, 20), ema(c, 50)
def one_candle(A, o, h, l, c, vw, e9, e20, pmh, j_from, j_to):
    for j in range(max(j_from, 2), j_to):
        if not (c[j - 1] < o[j - 1] and c[j - 2] > o[j - 2] and e9[j - 1] > e20[j - 1]): continue
        if not (l[j] < l[j - 1] and c[j] > l[j - 1] and c[j] > o[j] and c[j] > vw[j]): continue
        rg = h[j] - l[j]
        if rg <= 0 or (min(o[j], c[j]) - l[j]) / rg < 0.5: continue
        if not (l[j] <= vw[j] * 1.005 or (l[j] <= e9[j] * 1.005 and c[j] > e9[j]) or (pmh == pmh and l[j] <= pmh * 1.005 and c[j] > pmh)): continue
        k0 = 5 * j + 5
        for k in range(k0, min(k0 + 10, 684)):
            if A[k, 1] > h[j]: return k, max(h[j], A[k, 0]), l[j]
    return None
R = collections.defaultdict(list)
for d, s, ret, rp in L:
    M = json.load(open("alp/m1/%s.json" % d))
    if s not in M: continue
    A = ff(grid(M[s], d)); o, h, l, c, vw, e9, e20, e50 = ind(A)
    pmh = np.nanmax(A[:O, 1]) if np.any(~np.isnan(A[:O, 1])) else np.nan
    e = A[O + 60, 0]; l60 = np.nanmin(A[O:O + 60, 2])
    a, mout = pb_exit(A, O + 60, e, l60); R["A"].append((d, s, a, ret))
    j = 77; ok = c[j] > vw[j] and e9[j] > e20[j] > e50[j]
    if ok:
        R["B"].append((d, s, a))
        R["D"].append((d, s, a))
        if a < 0 and mout < 685:   # stopped out: one re-entry on a one-candle later
            oc = one_candle(A, o, h, l, c, vw, e9, e20, pmh, mout // 5 + 1, 132)
            if oc: R["D"][-1] = (d, s, a + pb_exit(A, oc[0], oc[1], oc[2])[0])
    else:
        for jj in range(78, 102):    # 10:30-12:00 second chance
            if c[jj] > vw[jj] and e9[jj] > e20[jj]:
                k = 5 * jj + 5; R["E"].append((d, s, pb_exit(A, k, A[k, 0], l[jj])[0])); break
    oc = one_candle(A, o, h, l, c, vw, e9, e20, pmh, 78, 102)
    if oc: R["C"].append((d, s, pb_exit(A, oc[0], oc[1], oc[2])[0]))
R["B+E"] = sorted(R["B"] + R["E"])
print("check: my baseline vs the stored trades, mean abs diff %.4f" % np.mean([abs(x[2] - x[3]) for x in R["A"]]))
def show(nm, tr):
    a = [t[2] for t in tr if t[0] < "2026"]; b = [t[2] for t in tr if t[0] >= "2026"]
    print("%-58s 2024-25 n=%3d avg %+6.2f%% | 2026 n=%3d avg %+6.2f%% | sum of trades %+6.0f%%" % (nm, len(a), 100 * np.mean(a), len(b), 100 * np.mean(b), 100 * (sum(a) + sum(b))))
    return [len(a), float(np.mean(a)), len(b), float(np.mean(b))]
out = {}
for k, nm in (("A", "A baseline 10:31"), ("B", "B VWAP + 9>20>50 filter"), ("C", "C one-candle entry instead (10:30-12:00)"),
              ("D", "D B + one re-entry after a stop-out"), ("E", "E second chance only (B-rejects reclaiming VWAP)"), ("B+E", "B + E")):
    out[k] = show(nm, R[k])
json.dump({"res": out, "trades": {k: v for k, v in R.items()}}, open("r14.json", "w"), default=float)
