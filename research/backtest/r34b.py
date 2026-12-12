"""Round 34b: is 'well above VWAP' (his 'who's in control') a knife edge? First A+ setup per stock, 9:30-10:30."""
import pickle, numpy as np
T = pickle.load(open("r34.pkl", "rb"))
exec(open("r34a.py").read().split("show(\"all")[0].split("dev = ")[0])
def show(name, f, key="R1.5"):
    s = []
    for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024")):
        a = np.array([x[key] for x in T if lo <= x["d"] < hi and f(x)])
        s.append("%s n=%4d %+.2fR t%4.1f w%2.0f" % (nm, len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, 100 * np.mean(a > 0)))
    yrs = " ".join("%+.2f" % np.mean([x[key] for x in T if x["d"][:4] == y and f(x)] or [0]) for y in ("2022", "2023", "2024", "2025", "2026"))
    print("  %-34s %s | yrs %s" % (name, " | ".join(s), yrs))
for g in (1.3, 1.6):
    print("gap %d%%+, first setup per stock" % (100 * (g - 1)))
    for c in (1.0, 1.03, 1.05, 1.07, 1.10, 1.15):
        show("entry > VWAP x %.2f" % c, lambda t, c=c, g=g: t["i"] == 0 and t["gap"] >= g and t["vw"] > c)
    for k in ("R1.0", "R2.0"): show("VWAP x 1.07 " + k, lambda t, g=g: t["i"] == 0 and t["gap"] >= g and t["vw"] > 1.07, k)
