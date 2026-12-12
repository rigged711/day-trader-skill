"""Round 33: what the 7 new Momentum videos teach, as testable rules.
A) The A+ setup (r31 pick family: trend > 9 EMA, reclaim entry) with his "3 questions" as filters:
   1. Who's in control: entry above VWAP (and 9 > 20 > 50, already required).
   2. Where's the fight: room to the high of the day so far (resistance) in R, or a new high.
   3. Is anyone showing up: the flush (pullback) on lighter volume than the push before it; the entry candle on
      more volume than the flush.
   And his stop video: stop under structure (the higher low the flush held, i.e. the lowest low of the 10 candles
   before) with smaller size, against the flush-low stop.
B) Reversal at the open (TWG video): a gapper that faded into 9:30 (last pre-market close under its 20 EMA and 15%+
   under the pre-market high) flushes after 9:30 and is bought back above the 9 EMA or VWAP by 9:45.
   Stop under the low since 9:30. Quick targets.
C) Squeeze into the open (WFF video): 9:15-9:29, a candle breaks the pre-market high on 2x the average volume of the
   10 candles before; buy the break, stop under the prior candle's low, out by 9:31 or at a target.
Costs 0.5% a side for pre-market entries, 0.3% from 9:30. Writes r33.pkl."""
import json, os, glob, pickle, itertools, collections, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r31.py").read().split("T = []")[0])
def exit_at(A, k, e, st, tg, tmax=685):
    risk = e - st
    for m in range(k, tmax + 1):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if l <= st: return (min(st, o) if m > k else st) / e - 1
        if m > k and h >= e + tg * risk: return max(e + tg * risk, o) / e - 1
    m = tmax
    while m > k and np.isnan(A[m, 3]): m -= 1
    return A[m, 3] / e - 1
TG = (0.5, 1.0, 1.5, 2.0)
TA, TB, TC = [], [], []
for d in days:
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    for s, b in M.items():
        pc, rpc = PC.get((s, d)), RAWPC.get((s, d))
        if not pc or not rpc or not (1 <= rpc < 20): continue
        A = ff(grid(b, d)); h = A[:, 1]
        if not np.nanmax(h[O - 150:O + 60]) >= 1.3 * pc: continue
        o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
        tp = np.nan_to_num((h + l + c) / 3); vw = np.cumsum(tp * v) / np.maximum(cv, 1)
        hn = np.nan_to_num(h, nan=0.0); hod = np.maximum.accumulate(hn)
        prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
        with np.errstate(invalid="ignore"):
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        # A) A+ setups
        for t0, gm in itertools.product((O - 150, O), (1.3, 1.6)):
            for i, (j, k, e, st) in enumerate(seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, t0, O + 60, 3, gm, c)):
                cost = 0.005 if k < O else 0.003; risk = (e - st) / e
                push = v[j - 11:j - 1].max(); sst = prevmin[j] - 0.01; srisk = (e - sst) / e
                row = dict(d=d, sym=s, t0=t0, gap=gm, i=i, j=j, k=k, risk=risk, cost=cost,
                           above_vwap=bool(e > vw[k - 1]), vw_dist=float(e / vw[k - 1] - 1),
                           room=float((hod[k - 1] - e) / (e - st)), newhigh=bool(e >= hod[k - 1]),
                           pmh_room=float((hn[:O].max() - e) / (e - st)) if k >= O else np.nan,
                           flush_vol=float(v[j] / max(push, 1)), entry_vol=float(v[k] / max(v[j], 1)),
                           srisk=float(srisk), ext9=float(e / e20[k - 1] - 1))
                for tg in TG:
                    row["R%.1f" % tg] = (exit_at(A, k, e, st, tg) - 2 * cost) / risk
                    row["P%.1f" % tg] = exit_at(A, k, e, st, tg) - 2 * cost
                    if 0 < srisk <= 0.15:
                        row["SR%.1f" % tg] = (exit_at(A, k, e, sst, tg) - 2 * cost) / srisk
                        row["SP%.1f" % tg] = exit_at(A, k, e, sst, tg) - 2 * cost
                TA.append(row)
        # B) reversal at the open
        pmh = hn[O - 150:O].max() if hn[O - 150:O].max() > 0 else np.nan
        if c[O - 1] >= 1.3 * pc and c[O - 1] < e20[O - 1] and c[O - 1] < 0.85 * pmh and cv[O - 1] >= 5e5:
            for lev in ("9 EMA", "VWAP"):
                lo = np.inf; flushed = False
                for k in range(O, O + 16):
                    if np.isnan(h[k]): continue
                    L = e9[k - 1] if lev == "9 EMA" else vw[k - 1]
                    if flushed and h[k] >= L + 0.01 and k > O:
                        e = max(o[k], L + 0.01); st = min(lo, l[k]) - 0.01; risk = (e - st) / e
                        if 0 < risk <= 0.12:
                            row = dict(d=d, sym=s, lev=lev, k=k, risk=risk, cost=0.003, gap=float(c[O - 1] / pc))
                            for tg in TG:
                                p = exit_at(A, k, e, st, tg); row["R%.1f" % tg] = (p - 0.006) / risk; row["P%.1f" % tg] = p - 0.006
                            TB.append(row)
                        break
                    lo = min(lo, l[k])
                    if l[k] < c[O - 1] and c[k] < L: flushed = True
        # C) squeeze into the open
        for k in range(O - 15, O):
            if np.isnan(h[k]) or np.isnan(l[k - 1]): continue
            pm = hn[O - 330:k].max()
            if c[k - 1] >= 1.3 * pc and h[k] > pm + 0.01 and v[k] >= 2 * v[k - 10:k].mean() and cv[k] >= 3e5:
                e = max(o[k], pm + 0.01); st = l[k - 1] - 0.01; risk = (e - st) / e
                if 0 < risk <= 0.10:
                    row = dict(d=d, sym=s, k=k, risk=risk, cost=0.005)
                    for tg in TG:
                        for tm, nm in ((O + 1, "open"), (O + 15, "9:45")):
                            p = exit_at(A, k, e, st, tg, tm); row["%s R%.1f" % (nm, tg)] = (p - 0.01) / risk; row["%s P%.1f" % (nm, tg)] = p - 0.01
                    TC.append(row)
                break
pickle.dump((TA, TB, TC), open("r33.pkl", "wb")); print("A", len(TA), "B", len(TB), "C", len(TC))
