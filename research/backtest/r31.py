"""Round 31: Momentum's A+ setup (r30.py) on every gapper, 2022-2026.
Variants: trend (close above the 9 or the 20 EMA), entry (reclaim or break of the flush high), window (7:00-10:30,
pre-market 7:00-9:30, open 9:30-10:30), gap (30%+ or 60%+), setups per stock per day (1 or 3), and 7 exits.
Chosen on 2024-25 by t-statistic; checked once on 2026 and 2022-23 (2022-23 has only 60%+ gappers that opened at $3+).
Costs 0.5% a side for pre-market entries, 0.3% from 9:30. Writes r31.pkl (every trade)."""
import json, os, glob, pickle, itertools, collections
import numpy as np
exec(open("r30.py").read().split('if __name__')[0])
DIRS = ("alp/m1", "alp/m1x", "alp/m1p", "alp/m1o")
days = sorted({os.path.basename(f)[:-5] for dr in DIRS for f in glob.glob(dr + "/*.json")})
def seq(A, pc, ok, trig_of, st_of, t0, t1, n, gapmin, c):
    out = []; nxt = t0
    for j in np.nonzero(ok)[0]:
        if j < nxt or j >= t1: continue
        if c[j - 1] < gapmin * pc: continue
        trig, st = trig_of(j), st_of(j); got = None
        for k in range(j + 1, min(j + 4, 686)):
            if np.isnan(A[k, 1]): continue
            if A[k, 2] <= st and A[k, 1] < trig: break         # both in one candle = filled, then stopped (exit code books it)
            if A[k, 1] >= trig:
                e = max(A[k, 0], trig)
                if 0 < (e - st) / e <= 0.10: got = (j, k, float(e), float(st))
                break
        if got:
            out.append(got); nxt = got[1] + 1
            if len(out) >= n: break
    return out
T = []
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
        idx = np.arange(len(c)); base = np.zeros(len(c), bool)
        with np.errstate(invalid="ignore"):
            prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
            flush = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5)
            stack = np.roll((e9 > e20) & (e20 > e50), 1)
            tr = {"9": flush & stack & np.roll(c > e9, 1), "20": flush & stack & np.roll(c > e20, 1)}
        for (tn, okv), en, t0, gm in itertools.product(tr.items(), ("reclaim", "break"), (O - 150, O), (1.3, 1.6)):
            okv = okv.copy(); okv[:61] = False
            trig_of = (lambda j: max(l[j - 1], e9[j]) + 0.01) if en == "reclaim" else (lambda j: h[j] + 0.01)
            for i, (j, k, e, st) in enumerate(seq(A, pc, okv, trig_of, lambda j: l[j] - 0.01, t0, O + 60, 3, gm, c)):
                cost = 0.005 if k < O else 0.003
                r = exits(A, k, e, st)
                T.append(dict(d=d, sym=s, trend=tn, entry=en, t0=t0, gap=gm, i=i, j=j, k=k, risk=(e - st) / e, cost=cost,
                              **{x: float(r[x]) - 2 * cost for x in EXITS}, **{x + " R": float(r[x]) / ((e - st) / e) for x in EXITS}))
pickle.dump(T, open("r31.pkl", "wb")); print("trades", len(T))
