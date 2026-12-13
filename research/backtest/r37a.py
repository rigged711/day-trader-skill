"""Round 37 analysis: one-feature filters on the short, cut points at 2024-25 terciles, picked on 2024-25 by t."""
import pickle, numpy as np
T = pickle.load(open("r37.pkl", "rb"))
dev = [t for t in T if "2024" <= t["d"] < "2026"]
R = {}
for f in ("vw", "pmh", "oph", "gap", "fade", "risk", "hodmin", "m", "rv", "ncand"):
    a = np.array([t[f] for t in dev]); 
    for q in np.unique(np.percentile(a, [33.3, 66.7])):
        R["%s < %.3g" % (f, q)] = (lambda f, q: lambda t: t[f] < q)(f, q); R["%s > %.3g" % (f, q)] = (lambda f, q: lambda t: t[f] > q)(f, q)
R["9 EMA < 20"] = lambda t: t["ema"]; R["9 EMA >= 20"] = lambda t: not t["ema"]
def st(ts, k="r"):
    a = np.array([t[k] for t in ts]); return (len(a), a.mean(), a.mean() / a.std() * len(a) ** .5) if len(a) > 2 else (len(a), 0, 0)
def show(n, f, k="r"):
    s = ["%s n=%3d %+5.2f%% t%4.1f" % (nm, *[(x * 100 if i == 1 else x) for i, x in enumerate(st([t for t in T if lo <= t["d"] < hi and f(t)], k))]) for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))]
    yrs = " ".join("%+.1f" % (100 * st([t for t in T if t["d"][:4] == y and f(t)], k)[1]) for y in ("2022", "2023", "2024", "2025", "2026"))
    print("  %-18s %s | yrs %s" % (n, " | ".join(s), yrs))
show("all (2R)", lambda t: True); show("all (1.5R)", lambda t: True, "r15"); show("all (close)", lambda t: True, "rc")
res = sorted(((st([t for t in dev if f(t)])[2], n) for n, f in R.items() if st([t for t in dev if f(t)])[0] >= 100), reverse=True)
print("top filters by 2024-25 t:")
for t, n in res[:10]: show(n, R[n])
print("recent 13:", [(t["d"], t["sym"], round(100 * t["r"], 1)) for t in T[-13:]])
