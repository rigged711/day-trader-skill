"""Short the biggest gap-ups (liquid, $adv>=$20M), realistic entries on 5m bars.
Entry at the close of the 9:30 bar (9:35) or 9:40 bar (9:45). Optional stop: high of day so far + 0.5%.
Exit 15:55. Halves: first vs second 30 sessions."""
import os, sys, glob, math, collections
import numpy as np
sys.path.insert(0, ".")
from events import load
rows = []
for folder in ("data", "small"):
    for f in glob.glob(folder + "/*.json"):
        x = load(f)
        if not x: continue
        dates, A, P = x; s = os.path.basename(f)[:-5]
        dv = np.nansum(A[:, :, 3] * A[:, :, 4], axis=1)
        for j in range(21, len(dates)):
            pc = A[j - 1, 77, 3]; o = A[j, 0, 0]
            if np.mean(dv[j - 20:j]) < 2e7 or pc < 5: continue
            g = o / pc - 1
            if g < 0.02: continue
            res = {}
            for ek, lbl in ((0, "9:35"), (2, "9:45")):
                e = A[j, ek, 3]; hod = np.max(A[j, :ek + 1, 1]); stop = hod * 1.005
                x_ns = A[j, 76, 3]; x_s = x_ns
                for m in range(ek + 1, 77):
                    if A[j, m, 1] >= stop: x_s = max(stop, A[j, m, 0]); break
                res[lbl] = -(x_ns / e - 1); res[lbl + " stop"] = -(x_s / e - 1)
            rows.append((dates[j].isoformat(), s, g, pc, res))
dates = sorted({r[0] for r in rows}); cut = dates[len(dates) // 2]
def pick(price_lo, price_hi, gmin, k):
    by = collections.defaultdict(list)
    for r in rows:
        if price_lo <= r[3] < price_hi and r[2] >= gmin: by[r[0]].append(r)
    out = []
    for d, rr in by.items(): out += sorted(rr, key=lambda r: -r[2])[:k]
    return out
def st(sel, key, cost):
    o = []
    for half in (lambda d: d < cut, lambda d: d >= cut):
        rr = [r for r in sel if half(r[0])]
        if len(rr) < 10: o.append("n=%d" % len(rr)); continue
        by = collections.defaultdict(list)
        for r in rr: by[r[0]].append(r[4][key] - 2 * cost)
        x = np.array([r[4][key] - 2 * cost for r in rr]); dr = np.array([np.mean(v) for v in by.values()])
        t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 else 0
        o.append("n=%4d %+6.1fbps w%2.0f%% t%+4.1f" % (len(x), x.mean() * 1e4, (x > 0).mean() * 100, t))
    return " | ".join(o)
print("cost 10 bps a side; halves split at", cut)
for plo, phi in ((5, 10), (10, 40), (40, 1e9), (5, 1e9)):
    for gmin in (0.02, 0.05):
        sel = pick(plo, phi, gmin, 10)
        print("price $%s-%s gap>=%d%%:" % (plo, "max" if phi > 1e6 else phi, gmin * 100))
        for key in ("9:35", "9:35 stop", "9:45", "9:45 stop"):
            print("   %-10s %s" % (key, st(sel, key, .001)))
