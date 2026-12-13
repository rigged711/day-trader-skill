"""Round 37: what makes the 10:00 short work? Rebuild it from the round 22 caches (2022-2026, point-in-time lists):
per day, the candidates under their pre-market high at 10:00 that triggered, take the most pre-market dollar volume,
cover at 2R. Then add features known by 10:00 from the 1-minute bars:
  vw: 9:59 close / VWAP (from 4:00); ema: 9 EMA < 20 EMA at 9:59; pmh: 9:59 close / pre-market high;
  oph: open / pre-market high; gap: open / prior close; fade: 9:59 close / 9:30 open; risk: stop distance;
  hodmin: minutes after 9:30 of the high of day; m: entry minute; rv: volume 9:30-9:59 / pre-market volume.
Writes r37.pkl."""
import json, os, pickle, collections, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r12.py").read().split("def one_day")[0])
def day(d, dirs):
    M = {}
    for dr in dirs:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
T = []
for cache, dirs in (("cache22_old.pkl", ("alp/m1o",)), ("cache22.pkl", ("alp/m1", "alp/m1x", "alp/m1p"))):
    CL, CS = pickle.load(open(cache, "rb"))
    for d in sorted(CS):
        c = [x for x in CS[d] if x["under"] and x["tr"] and x["op"] >= 3 and x["op"] >= 1.6 * x["pc"] and 1 <= x["pc"] < 20]
        if not c: continue
        x = max(c, key=lambda x: x["pmdv"]); M = day(d, dirs)
        A = ff(grid(M[x["sym"]], d)); o, h, l, cl, v = A[:, 0], A[:, 1], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        cv = np.cumsum(v); vw = np.cumsum(np.nan_to_num((h + l + cl) / 3) * v) / np.maximum(cv, 1)
        e9, e20 = ema(cl, 9), ema(cl, 20); i = O + 29; pmh = np.nanmax(h[:O])
        T.append(dict(d=d, sym=x["sym"], r=x["tr"]["2R"], r15=x["tr"]["1.5R"], rc=x["tr"]["close"], risk=x["tr"]["risk"], m=x["tr"]["m"] - O,
                      vw=float(cl[i] / vw[i]), ema=bool(e9[i] < e20[i]), pmh=float(cl[i] / pmh), oph=float(o[O] / pmh),
                      gap=float(x["op"] / x["pc"]), fade=float(cl[i] / o[O]), hodmin=int(np.nanargmax(h[O:i + 1])),
                      rv=float(v[O:i + 1].sum() / max(v[:O].sum(), 1)), ncand=len(c)))
pickle.dump(T, open("r37.pkl", "wb"))
for lo, hi in (("2022", "2024"), ("2024", "2026"), ("2026", "2027")):
    a = np.array([t["r"] for t in T if lo <= t["d"] < hi]); print(lo, len(a), "%+.2f%%" % (100 * a.mean()))
