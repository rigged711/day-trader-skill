"""Round 30: Momentum's A+ setup from his video, on the morning's gappers, pre-market and the open.
1-minute candles with pre-market (EMAs from 4:00):
  1. Trend: 9 > 20 > 50 EMA and the candle before the flush closed above the 20 EMA (or the 9, as a variant).
  2. Flush: a candle whose low goes under the previous candle's low AND under the 9 EMA, but stays above the
     lowest low of the 10 candles before it (still a higher low).
  3. Buy when it is bought back above the level it flushed under (the previous low or the 9 EMA), within 3 candles.
     Stop 1 cent under the flush low (at most 10% away).
Window 7:00-10:30 ET. Candidates: stocks up 30%+ from the prior close at the time, real prior close $1-20,
at least 500k shares traded since 4:00 by the flush. Up to n setups per stock per day.
Exits: see EXITS.
Costs 0.3% a side from 9:30; 0.5% a side for pre-market entries (wider spreads)."""
import json, os, glob, collections, pickle
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])            # grid, ff, ema, O
PC = {}
for f in ("alp/daily_old.json", "alp/daily.json"):
    for s, R in json.load(open(f)).items():
        for i in range(1, len(R)): PC[(s, R[i][0])] = R[i - 1][4]
RAWPC = {}
for f in ("alp/daily_raw_old.json", "alp/daily_raw.json"):
    for s, R in json.load(open(f)).items():
        for i in range(1, len(R)): RAWPC[(s, R[i][0])] = R[i - 1][4]
def setups(A, pc, t0=O - 150, t1=O + 60, entry="reclaim", trend="20", n=1, gapmin=1.3):
    """Momentum's A+ setups in the window. entry 'reclaim': buy when price trades back above the level it flushed
    under (the previous candle's low or the 9 EMA, whichever is higher); 'break': buy the break of the flush candle's
    high. trend '9': the candle before closed above the 9 EMA; '20': above the 20 EMA; both need 9 > 20 > 50.
    If the entry candle's low reaches the stop, it counts as stopped (the order of prices inside a candle is unknown)."""
    o, h, l, c, v = A[:, 0], A[:, 1], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
    e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v); out = []; j = max(t0, 60)
    while j < t1 and len(out) < n:
        ok = not (np.isnan(l[j]) or np.isnan(c[j - 1]))
        ok = ok and e9[j - 1] > e20[j - 1] > e50[j - 1] and c[j - 1] > (e9 if trend == "9" else e20)[j - 1]
        ok = ok and c[j - 1] >= gapmin * pc and cv[j] >= 5e5
        ok = ok and l[j] < l[j - 1] and l[j] < e9[j] and l[j] > np.nanmin(l[j - 11:j - 1])
        if not ok: j += 1; continue
        trig = max(l[j - 1], e9[j]) + 0.01 if entry == "reclaim" else h[j] + 0.01
        st = l[j] - 0.01; got = None
        for k in range(j + 1, min(j + 4, 686)):
            if np.isnan(h[k]): continue
            if l[k] <= st: break                                   # new low first: setup failed, no entry
            if h[k] >= trig:
                e = max(o[k], trig)
                if 0 < (e - st) / e <= 0.10: got = dict(j=j, k=k, e=float(e), st=float(st))
                break
        if got: out.append(got); j = got["k"] + 1
        else: j += 1
    return out
EXITS = ("1R", "1.5R", "2R", "3R", "half 1R, rest 3R", "half 2R, trail", "close")
def exits(A, k, e, st):
    risk = e - st; out = {}
    for mode in EXITS:
        s = st; half = None; res = None
        tg = {"1R": 1, "1.5R": 1.5, "2R": 2, "3R": 3, "half 1R, rest 3R": 3}.get(mode)
        for m in range(k, 686):
            o, h, l, c, v = A[m]
            if np.isnan(o): continue
            if l <= s:
                x = (min(s, o) if m > k else s) / e - 1; res = x if half is None else 0.5 * half + 0.5 * x; break
            if m == k: continue                                    # targets only from the next candle
            if mode == "half 1R, rest 3R" and half is None and h >= e + risk: half = risk / e; s = max(s, e)
            if tg and mode != "half 1R, rest 3R" and h >= e + tg * risk: res = max(e + tg * risk, o) / e - 1; break
            if mode == "half 1R, rest 3R" and h >= e + 3 * risk: res = 0.5 * half + 0.5 * (max(e + 3 * risk, o) / e - 1); break
            if mode == "half 2R, trail":
                if half is None and h >= e + 2 * risk: half = 2 * risk / e; s = max(s, e)
                if half is not None: s = max(s, np.nanmin(A[m - 4:m + 1, 2]))
        if res is None: x = A[685, 3] / e - 1; res = x if half is None else 0.5 * half + 0.5 * x
        out[mode] = res
    return out
if __name__ == "__main__":
    d = "2026-12-11"; M = json.load(open("alp/m1/%s.json" % d))
    for s in ("XTLB", "YSXT"):
        A = ff(grid(M[s], d)); pc = PC.get((s, d)); hm = lambda i: "%02d:%02d" % (4 + i // 60, i % 60)
        for t in setups(A, pc, n=5): print(s, "prior close", pc, "flush", hm(t["j"]), "entry", hm(t["k"]), "at", round(t["e"], 3), "stop", round(t["st"], 3), {k: round(100 * v, 1) for k, v in exits(A, t["k"], t["e"], t["st"]).items()})
