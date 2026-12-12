"""Round 28: Momentum's manipulation candle as the long's entry and stop, 2022-2026.
On the day's long signal stock (top screener pick with a green first hour), from 10:30 to the cutoff:
  manipulation candle j: its low breaks the lowest low of the previous 3 candles (a stop run), and it closes back
  above that level (reclaim); optionally the close must also be above VWAP.
  Entry: the next 3 candles break its high (stop order at the high). Stop: 1 cent under its low.
  Only if the stop is at most MAXR below the entry (5% by default). One trade a day.
Exits: 2R, 3R, current (half at +20%, stop to entry, trail under the last 15-min low), the 15:25 close.
Hot filter on each version's own results. Sizing: 40% of the account, so a 5% stop risks 2% of the account."""
import json, os, pickle, collections
import numpy as np
exec(open("r27.py").read().split("V = [")[0])
def exit_long(A, m, e, st, mode):
    risk = e - st; half = None; armed = False
    tgt = {"2R": e + 2 * risk, "3R": e + 3 * risk}.get(mode)
    for k in range(m + 1, 686):
        o, h, l, c, v = A[k]
        if l <= st: x = min(st, o) / e - 1; return x if half is None else 0.5 * half + 0.5 * x
        if tgt and h >= tgt: return max(tgt, o) / e - 1
        if mode == "current":
            if half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
            if armed and k - m >= 3: st = max(st, np.nanmin(A[k - 15:k, 2]))
    x = A[685, 3] / e - 1; return x if half is None else 0.5 * half + 0.5 * x
def manip(A, tf, vwap_req, cut, maxr):
    vw = lines(A)[0]
    if tf == 1: o, h, l, c = A[:, 0], A[:, 1], A[:, 2], A[:, 3]; idx = lambda j: (j, j)
    else:
        o, h, l, c, _ = bars(A, 5); idx = lambda j: (5 * j, 5 * j + 4)
    n = len(c); start = (O + 60) // tf; stop_at = cut // tf
    for j in range(start, min(stop_at, n - 4)):
        prev = np.nanmin(l[j - 3:j])
        if np.isnan(l[j]) or not (l[j] < prev and c[j] > prev): continue
        if vwap_req and not c[j] > vw[idx(j)[1]]: continue
        for jj in range(j + 1, j + 4):
            if h[jj] > h[j]:
                a, b = idx(jj)
                for m in range(a, b + 1):                      # the minute the stop order fills
                    if A[m, 1] > h[j]:
                        e = max(A[m, 0], h[j] + 0.01); st = l[j] - 0.01
                        if (e - st) / e > maxr or st <= 0: return None
                        return m, e, st
        return None                                            # first manipulation candle only: no chasing
    return None
V = []
for tf in (5, 1):
    for vr in (False, True):
        for maxr in (0.05,):
            for cut in (O + 150, O + 300):
                V.append(("%d-min, %s, by %s, stop <= %d%%" % (tf, "close > VWAP" if vr else "any", "12:00" if cut == O + 150 else "14:30", 100 * maxr), (tf, vr, cut, maxr)))
EX = ("2R", "3R", "current", "close")
R = collections.defaultdict(list)
for d in sorted(CL):
    L = [x for x in CL[d] if x["ok"]]
    if not L: continue
    M = day(d); A = ff(grid(M[L[0]["sym"]], d))
    for nm, (tf, vr, cut, maxr) in V:
        t = manip(A, tf, vr, cut, maxr)
        if t is None: continue
        m, e, st = t
        for ex in EX: R[(nm, ex)].append((d, exit_long(A, m, e, st, ex) - 2 * C, L[0]["vw"], (e - st) / e))
pickle.dump(dict(R), open("r28.pkl", "wb"))
def hot(sig, take):
    out, h = [], []
    for d, r, vwok, rk in sig:
        if len(h) >= 10 and sum(h[-10:]) > 0 and take(vwok): out.append((d, r))
        h.append(r)
    return out
def show(nm, tr):
    s = []; pos = 0
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([r for d, r in tr if d[:4] == y]); m = a.mean() if len(a) else 0; pos += m > 0
        s.append("%s %3d %+5.1f%%" % (y[2:], len(a), 100 * m))
    a = np.array([r for d, r in tr]) if tr else np.zeros(1)
    print("%-52s %s | all %3d %+5.2f%% t %4.1f | up %d%s" % (nm, " | ".join(s), len(tr), 100 * a.mean(), a.mean() / (a.std() + 1e-9) * len(a) ** .5, pos, " <==" if pos >= 4 else ""), flush=True)
for f, take in (("no filter", None), ("VWAP/EMA at 10:25", "vw"), ("hot", lambda v: True), ("hot + VWAP/EMA", lambda v: v)):
    print("==", f)
    for nm, _ in V:
        for ex in EX:
            tr = R.get((nm, ex), [])
            if take is None: t2 = [(d, r) for d, r, v, k in tr]
            elif take == "vw": t2 = [(d, r) for d, r, v, k in tr if v]
            else: t2 = hot(tr, take)
            show(nm + ", " + ex, t2)
