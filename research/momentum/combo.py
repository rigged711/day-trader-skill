"""Screener picks (filtered the night before) traded the next day with every setup tested so far.
Long only, signals 9:35-15:00, buy-stop or next-open entries, flat 15:55, stop first."""
import os as _os, sys as _sys
BT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import os, sys, json, math, collections
import numpy as np
sys.path.insert(0, ".")
from events import load, NS
FL = 76; COST = float(os.environ.get("COST", "0.003"))
def ema(x, n=9):
    a = 2 / (n + 1); o = np.empty_like(x); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a * x[i] + (1 - a) * o[i - 1]
    return o
def manage(A, j, n, e, stop):
    if stop >= e: return None
    risk = e - stop; res = {}
    for name, tgt in (("1R", e + risk), ("2R", e + 2 * risk), ("+10%", e * 1.10), ("+20%", e * 1.2), ("close", None)):
        x = A[j, FL, 3]
        if A[j, n, 3] <= stop: res[name] = A[j, n, 3] / e - 1; continue
        for m in range(n + 1, FL + 1):
            o, h, l = A[j, m, :3]
            if l <= stop: x = min(stop, o); break
            if tgt and h >= tgt: x = max(tgt, o); break
        res[name] = x / e - 1
    return res
def buy_stop(A, j, start, trig, stop, window=3):
    for n in range(start, min(start + window, FL)):
        o, h, l = A[j, n, :3]
        if l <= stop and h <= trig: return None
        if h > trig: return n, max(o, trig)
    return None
P = json.load(open("screener_picks.json"))
picks = [r for r in P if r["d"] >= "2026-09-21"]
cache = {}; T = []
for r in picks:
    s = r["sym"]
    if s not in cache:
        f = "small/%s.json" % s if os.path.exists("small/%s.json" % s) else "data/%s.json" % s
        cache[s] = load(f) if os.path.exists(f) else None
    x = cache[s]
    if not x: continue
    dates, A, Pm = x; ds = [d.isoformat() for d in dates]
    if r["d"] not in ds: continue
    j = ds.index(r["d"])
    if j < 1: continue
    O, H, L, C, V = (A[j, :, i] for i in range(5))
    pc = A[j - 1, NS - 1, 3]; pdh = np.nanmax(A[j - 1, :, 1])
    avb = np.nanmean(A[max(0, j - 20):j, :, 4]); ar = np.nanmean(A[max(0, j - 20):j, :, 1] - A[max(0, j - 20):j, :, 2])
    pmh = max((b[1] for b in Pm[j]), default=None)
    tp = (H + L + C) / 3; cv = np.cumsum(V); vw = np.cumsum(tp * V) / np.maximum(cv, 1); e9 = ema(C); body = np.abs(C - O)
    hod = np.maximum.accumulate(H); done = {}
    def add(name, n, e, stop):
        if name in done: return
        res = manage(A, j, n, e, stop)
        if res: done[name] = res
    diplow = None
    for k in range(1, 66):
        dc = C[k] / pc - 1
        if pmh and C[k] > pmh and np.all(C[:k] <= pmh) and V[k] >= 2 * avb: add("PMH break", k + 1, O[k + 1], L[k])
        if H[k] > hod[k - 1] and C[k] > O[k] and V[k] >= 2 * avb: add("HOD break", k + 1, O[k + 1], L[k])
        if hod[k] / pc - 1 >= .15 and C[k] <= hod[k] * .95: diplow = L[k] if diplow is None else min(diplow, L[k])
        if diplow is not None and C[k] > H[k - 1] and dc >= .10: add("dip & break", k + 1, O[k + 1], diplow)
        if O[0] / pc - 1 >= .10 and C[k] > H[0] and np.all(C[1:k] <= H[0]): add("gap ORB", k + 1, O[k + 1], min(L[0], L[k]))
        if k >= 3 and C[k] > vw[k] and C[k] > O[k] and np.sum(C[k - 3:k] < vw[k - 3:k]) >= 2 and body[k] >= 1.5 * np.mean(body[max(0, k - 10):k]) and V[k] >= 1.5 * avb:
            for m in range(k + 1, min(k + 7, 66)):
                sup = max(vw[m], e9[m])
                if C[m] < vw[m]: break
                if L[m] <= sup * 1.002 and C[m] >= sup:
                    h_ = buy_stop(A, j, m + 1, H[m], L[m])
                    if h_: add("VWAP reclaim", h_[0], h_[1], L[m])
                    break
        if C[k] > pdh and C[k - 1] <= pdh and V[k] >= 2 * avb:
            for m in range(k + 2, min(k + 13, 66)):
                if C[m] < pdh * .995: break
                rg = H[m] - L[m]
                if rg > 0 and L[m] <= pdh * 1.003 and C[m] > pdh and (min(O[m], C[m]) - L[m]) >= .5 * rg:
                    h_ = buy_stop(A, j, m + 1, H[m], L[m])
                    if h_: add("supply->demand", h_[0], h_[1], L[m])
                    break
        if k >= 11:
            sh = slice(k - 4, k); shi, slo = np.max(H[sh]), np.min(L[sh])
            if shi - slo <= 1.5 * ar and C[k - 5] >= C[k - 11] + 2 * ar and np.mean(V[sh]) < np.mean(V[k - 10:k - 4]) and C[k] > shi and V[k] >= 2 * np.mean(V[sh]):
                add("coiled breakout", k + 1, O[k + 1], slo)
    for name, res in done.items(): T.append((name, s, r["d"], res))
print("screener picks in the 5m window: %d, traded setups: %d" % (len(picks), len(T)))
print("cost %d bps a side" % (COST * 1e4))
for name in sorted({t[0] for t in T}):
    rr = [t for t in T if t[0] == name]
    line = []
    for ex in ("1R", "2R", "+10%", "+20%", "close"):
        x = np.array([t[3][ex] - 2 * COST for t in rr])
        line.append("%s %+5.2f%%/w%2.0f%%" % (ex, x.mean() * 100, (x > 0).mean() * 100))
    print("  %-16s n=%3d  %s" % (name, len(rr), "  ".join(line)))
x = np.array([t[3]["2R"] - 2 * COST for t in T])
print("ALL setups pooled, 2R exit: n=%d avg %+.2f%% median %+.2f%% win %.0f%%; t=%.1f" % (len(x), x.mean() * 100, np.median(x) * 100, (x > 0).mean() * 100, x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))))
