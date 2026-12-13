"""Round 39: more trades from the long. Total R (sum) and avg per period, for gap 30%/45%/60%, up to 1/2/3 setups a
stock, VWAP line 10%. One trade at a time is not enforced here (count of overlapping trades is shown)."""
import pickle, numpy as np
T = pickle.load(open("r34.pkl", "rb"))
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
for g in (1.3, 1.45, 1.6):
    for n in (1, 2, 3):
        f = lambda t: t["gap"] >= g and t["i"] < n and t["vw"] > 1.10
        s = []
        for nm, lo, hi in P:
            a = np.array([t["R1.5"] for t in T if lo <= t["d"] < hi and f(t)]); s.append("%s n=%3d avg %+.2fR sum %+5.1fR t%4.1f" % (nm, len(a), a.mean(), a.sum(), a.mean() / a.std() * len(a) ** .5))
        yrs = " ".join("%+.2f" % np.mean([t["R1.5"] for t in T if t["d"][:4] == y and f(t)]) for y in ("2022", "2023", "2024", "2025", "2026"))
        print("gap %2d%%+ up to %d/stock | %s | yrs %s" % (100 * (g - 1), n, " | ".join(s), yrs))
# the 2nd/3rd setups alone
for g in (1.3, 1.6):
    f = lambda t: t["gap"] >= g and t["i"] >= 1 and t["vw"] > 1.10
    print("gap %d%% later setups only:" % (100 * (g - 1)), " | ".join("%s n=%d %+.2fR" % (nm, len(a), a.mean()) for nm, lo, hi in P for a in [np.array([t["R1.5"] for t in T if lo <= t["d"] < hi and f(t)])]))
    f = lambda t: 1.3 <= t["gap"] < 1.6 and t["i"] == 0 and t["vw"] > 1.10
print("gap 30-60% only, first setup:", " | ".join("%s n=%d %+.2fR" % (nm, len(a), a.mean()) for nm, lo, hi in P for a in [np.array([t["R1.5"] for t in T if lo <= t["d"] < hi and f(t)])]))
