"""Round 29: which manipulation-candle longs to take. Base: every manipulation candle on the day's long signal
stock (top screener pick, green first hour), 1-minute candles, entries 10:31-14:30, stop under the candle within
10%, first candle of the day only. Features known at entry are recorded for each trade.
Filters are chosen on 2022-2024 only (train) and checked once on 2025-2026 (test). Writes r29.pkl."""
import json, os, pickle, collections
import numpy as np
exec(open("r28.py").read().split("V = []")[0])
RAWD = {}
for f in ("alp/daily_raw_old.json", "alp/daily_raw.json"):
    for s, R_ in json.load(open(f)).items():
        for i in range(1, len(R_)): RAWD[(s, R_[i][0])] = R_[i - 1][4]
T = []
for d in sorted(CL):
    L = [x for x in CL[d] if x["ok"]]
    if not L: continue
    s = L[0]["sym"]; M = day(d); A = ff(grid(M[s], d))
    o, h, l, c, v = A[:, 0], A[:, 1], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
    vw = lines(A)[0]; e9, e20 = ema(c, 9), ema(c, 20)
    found = None
    for j in range(O + 60, O + 300):
        prev = np.nanmin(l[j - 3:j])
        if np.isnan(l[j]) or not (l[j] < prev and c[j] > prev): continue
        for m in range(j + 1, j + 4):
            if h[m] > h[j]:
                e = max(o[m], h[j] + 0.01); st = l[j] - 0.01
                if 0 < (e - st) / e <= 0.10: found = (j, m, e, st)
                break
        break
    if not found: continue
    j, m, e, st = found
    pc = RAWD.get((s, d))
    f = dict(d=d, sym=s, risk=(e - st) / e, minute=m - O, relvol=v[j] / max(np.mean(v[O:j]), 1), wick=(c[j] - l[j]) / max(h[j] - l[j], 1e-9),
             vs_vwap=c[j] / vw[j] - 1, ema_up=bool(e9[j] > e20[j]), hour_gain=c[O + 59] / o[O] - 1, gap=(o[O] / pc - 1) if pc else np.nan,
             below_hod=1 - e / np.nanmax(h[O:m]), sweep=(prev - l[j]) / prev, price=e, vw1025=L[0]["vw"])
    for ex in ("2R", "3R", "current", "close"): f[ex] = exit_long(A, m, e, st, ex) - 2 * C
    T.append(f)
pickle.dump(T, open("r29.pkl", "wb")); print("trades", len(T))
