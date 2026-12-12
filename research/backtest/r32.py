"""Round 32: day rules for a green-day streak, on Momentum's A+ setup (r30/r31).
Trades are taken one at a time, in the order they trigger, across all of the morning's gappers (a setup that
triggers while a trade is open is skipped). Per trade: the result in R after costs and the exit minute.
Setups: close above the 9 EMA, reclaim entry, up to 3 per stock, gap 30%+ or 60%+, window 7:00-10:30 or
9:30-10:30. Targets 0.5R, 0.75R, 1R, 1.5R, 2R. Writes r32.pkl: per config and day, the ordered trades (entry, exit, R)."""
import json, os, glob, pickle, itertools, collections
import numpy as np
exec(open("r31.py").read().split("T = []")[0])
def exit_at(A, k, e, st, tg):
    risk = e - st
    for m in range(k, 686):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if l <= st: return (min(st, o) if m > k else st) / e - 1, m
        if m > k and h >= e + tg * risk: return max(e + tg * risk, o) / e - 1, m
    return A[685, 3] / e - 1, 685
D = collections.defaultdict(lambda: collections.defaultdict(list))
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
        with np.errstate(invalid="ignore"):
            if not np.nanmax(h[O - 150:O + 60]) >= 1.3 * pc: continue
        o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
        with np.errstate(invalid="ignore"):
            import warnings; warnings.simplefilter("ignore")
            prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        for t0, gm in itertools.product((O - 150, O), (1.3, 1.6)):
            for (j, k, e, st) in seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, t0, O + 60, 3, gm, c):
                cost = 0.005 if k < O else 0.003; risk = (e - st) / e
                for tg in (0.5, 0.75, 1.0, 1.5, 2.0):
                    r, m = exit_at(A, k, e, st, tg)
                    D[(t0, gm, tg)][d].append((k, m, (r - 2 * cost) / risk, r - 2 * cost, s))
pickle.dump({k: dict(v) for k, v in D.items()}, open("r32.pkl", "wb")); print("configs", len(D))
