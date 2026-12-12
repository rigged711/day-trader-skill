"""Round 33b: the volume question without look-ahead. The entry candle's volume is only known when it closes, so
buy at the CLOSE of the reclaim candle (if it closed above the reclaim level), and require its volume to beat the
flush candle's. Same stop (flush low) and the exit is checked from the next candle. Compared with the same
close-entry without the volume rule. Also: volume of the candle before the reclaim (known before entry)."""
import json, os, glob, pickle, itertools, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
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
        prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
        with np.errstate(invalid="ignore"):
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        for t0, gm in itertools.product((O - 150, O), (1.3, 1.6)):
            for i, (j, k, e, st) in enumerate(seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, t0, O + 60, 3, gm, c)):
                trig = max(l[j - 1], e9[j]) + 0.01; cost = 0.005 if k < O else 0.003
                row = dict(d=d, sym=s, t0=t0, gap=gm, i=i, k=k, volk=float(v[k] / max(v[j], 1)),
                           volprev=float(v[k - 1] / max(v[j], 1)) if k - 1 > j else np.nan, closed_above=bool(c[k] >= trig))
                ec = c[k]; rc = (ec - st) / ec
                if c[k] >= trig and 0 < rc <= 0.10:
                    for tg in (1.0, 1.5, 2.0):
                        p = exit_at(A, k + 1, ec, st, tg) if k + 1 < 686 else 0
                        row["CR%.1f" % tg] = (p - 2 * cost) / rc; row["CP%.1f" % tg] = p - 2 * cost
                    row["crisk"] = rc
                T.append(row)
pickle.dump(T, open("r33b.pkl", "wb")); print("trades", len(T))
