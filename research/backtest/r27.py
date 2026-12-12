"""Round 27: stop losses for the 10:30 long, 2022-2026 (point-in-time lists). Signal as now: top screener pick
with a green first hour, buy 10:31. Exits as now (half at +20%, stop to entry, trail under the last 15-min low,
flat 15:25) plus a different initial stop or an extra 'line' exit. Hot filter on each version's own results.
A version counts only if it makes money in at least 4 of the 5 years."""
import json, os, pickle, collections
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
src = open("r19.py").read(); exec(src[src.index("def ind_ok"):src.index("def sim")])
DIRS = ("alp/m1", "alp/m1x", "alp/m1p", "alp/m1o")
def day(d):
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
CL = {**pickle.load(open("cache22_old.pkl", "rb"))[0], **pickle.load(open("cache22.pkl", "rb"))[0]}
def lines(A):
    tp = (A[:, 1] + A[:, 2] + A[:, 3]) / 3; v = np.nan_to_num(A[:, 4]); live = np.arange(len(v)) >= O
    vw = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)) / np.maximum(np.cumsum(np.where(live, v, 0)), 1e-9)
    o, h, l, c, v5 = bars(A, 5); vw5 = vw[4::5]
    return vw, c, ema(c, 9), ema(c, 20), vw5
def sim(A, init="hour", line=None, be=None):
    k = O + 60; e = A[k, 0]; hl = np.nanmin(A[O:k, 2])
    st = {"hour": max(hl, e * 0.8), "candle": max(np.nanmin(A[O + 55:O + 60, 2]), e * 0.8)}.get(init) or e * (1 - init)
    vw, c5, e9, e20, vw5 = lines(A); half = None; armed = False; out = None
    for m in range(k, 686):
        o, h, l, c, v = A[m]
        if l <= st: x = min(st, o) / e - 1; out = x if half is None else 0.5 * half + 0.5 * x; break
        if half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
        if be and h >= e * (1 + be): st = max(st, e)
        if armed and m >= O + 63: st = max(st, np.nanmin(A[m - 15:m, 2]))
        exit_now = False
        if line == "VWAP 1-min close" and m > k and c < vw[m]: exit_now = True
        if line and m % 5 == 4 and m > k:
            j = m // 5
            if line == "VWAP 5-min close" and c5[j] < vw5[j]: exit_now = True
            if line == "9 EMA 5-min close" and c5[j] < e9[j]: exit_now = True
            if line == "20 EMA 5-min close" and c5[j] < e20[j]: exit_now = True
        if exit_now and m + 1 < 686:
            x = A[m + 1, 0] / e - 1; out = x if half is None else 0.5 * half + 0.5 * x; break
    if out is None: x = A[685, 3] / e - 1; out = x if half is None else 0.5 * half + 0.5 * x
    return out - 2 * C
V = [("current: first-hour low (max 20%)", dict())] + [("fixed %d%% stop" % (100 * p), dict(init=p)) for p in (0.05, 0.08, 0.10, 0.15)] + \
    [("low of the 10:25 candle", dict(init="candle")), ("breakeven after +10%", dict(be=0.10)), ("fixed 8% + breakeven after +10%", dict(init=0.08, be=0.10))] + \
    [("first-hour low + exit on " + ln, dict(line=ln)) for ln in ("VWAP 1-min close", "VWAP 5-min close", "9 EMA 5-min close", "20 EMA 5-min close")] + \
    [("fixed 8% + exit on VWAP 5-min close", dict(init=0.08, line="VWAP 5-min close"))]
R = collections.defaultdict(list)
for d in sorted(CL):
    L = [x for x in CL[d] if x["ok"]]
    if not L: continue
    M = day(d); A = ff(grid(M[L[0]["sym"]], d))
    for nm, kw in V: R[nm].append((d, sim(A, **kw), L[0]["vw"]))
pickle.dump(dict(R), open("r27.pkl", "wb"))
def hot(sig, take):
    out, h = [], []
    for d, r, vwok in sig:
        if len(h) >= 10 and sum(h[-10:]) > 0 and take(vwok): out.append((d, r))
        h.append(r)
    return out
def show(nm, tr):
    s = []; pos = 0
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([r for d, r in tr if d[:4] == y]); m = a.mean() if len(a) else 0; pos += m > 0
        s.append("%s %3d %+5.1f%%" % (y[2:], len(a), 100 * m))
    a = np.array([r for d, r in tr])
    print("%-46s %s | all %3d %+5.2f%% t %4.1f | up %d%s" % (nm, " | ".join(s), len(a), 100 * a.mean(), a.mean() / a.std() * len(a) ** .5, pos, " <==" if pos >= 4 else ""), flush=True)
for f, take in (("hot + VWAP/EMA", lambda v: v), ("VWAP/EMA only", None), ("hot only", lambda v: True)):
    print("==", f)
    for nm, _ in V:
        show(nm, hot(R[nm], take) if take else [(d, r) for d, r, v in R[nm] if v])
