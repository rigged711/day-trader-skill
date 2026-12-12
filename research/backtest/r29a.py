"""Round 29 search: filters on the manipulation-candle longs, chosen on 2022-2024, checked once on 2025-2026.
Price is left out: the 1-minute bars are split-adjusted, so a price level leaks later reverse splits. Single thresholds (train quantiles 25/33/50/67/75%, either side) on each feature, the two yes/no features, and
pairs of the 15 best singles; 4 exits. At least 40 train trades. Ranked by train t-statistic; the top one is
the pick, fixed before reading the test."""
import pickle, itertools, numpy as np
T = pickle.load(open("r29.pkl", "rb"))
tr = [t for t in T if t["d"] < "2025"]; te = [t for t in T if t["d"] >= "2025"]
NUM = ("risk", "minute", "relvol", "wick", "vs_vwap", "hour_gain", "gap", "below_hod", "sweep")
F = []
for k in NUM:
    vals = np.array([t[k] for t in tr if not np.isnan(t[k])])
    for q in (25, 33, 50, 67, 75):
        x = float(np.percentile(vals, q))
        F.append(("%s <= %.3g" % (k, x), lambda t, k=k, x=x: t[k] <= x)); F.append(("%s > %.3g" % (k, x), lambda t, k=k, x=x: t[k] > x))
F += [("9 EMA > 20 EMA", lambda t: t["ema_up"]), ("VWAP/EMA at 10:25", lambda t: t["vw1025"])]
EX = ("2R", "3R", "current", "close")
def st(ts, ex):
    a = np.array([t[ex] for t in ts])
    return (len(a), a.mean(), a.mean() / a.std() * len(a) ** .5) if len(a) > 2 else (len(a), 0, 0)
res = []
for (nm, f), ex in itertools.product(F, EX):
    n, m, t = st([x for x in tr if f(x)], ex)
    if n >= 40: res.append((t, nm, ex, f))
res.sort(key=lambda r: -r[0])
top = res[:15]
for (t1, n1, e1, f1), (t2, n2, e2, f2) in itertools.combinations(top, 2):
    if e1 != e2 or n1.split()[0] == n2.split()[0]: continue
    n, m, t = st([x for x in tr if f1(x) and f2(x)], e1)
    if n >= 40: res.append((t, n1 + " & " + n2, e1, lambda x, f1=f1, f2=f2: f1(x) and f2(x)))
res.sort(key=lambda r: -r[0])
print("all trades, by exit:", {ex: "train %+.2f%% / test %+.2f%%" % (100 * st(tr, ex)[1], 100 * st(te, ex)[1]) for ex in EX})
print("versions tried:", len(res))
for i, (t, nm, ex, f) in enumerate(res[:10]):
    a = st([x for x in tr if f(x)], ex); b = st([x for x in te if f(x)], ex)
    yrs = {y: np.mean([x[ex] for x in T if x["d"][:4] == y and f(x)] or [0]) for y in ("2022", "2023", "2024", "2025", "2026")}
    print("%s%-58s %-7s train n=%3d %+5.2f%% t %3.1f | TEST n=%3d %+5.2f%% t %4.1f | %s" % ("PICK " if i == 0 else "     ", nm, ex, a[0], 100 * a[1], a[2], b[0], 100 * b[1], b[2],
          " ".join("%s %+.1f" % (y[2:], 100 * v) for y, v in yrs.items())))
