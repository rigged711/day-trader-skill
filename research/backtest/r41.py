"""Round 41: the 10:00 short's second candidate. Per day, candidates as in r37, ranked by pre-market dollar volume.
The first alone at 20% (now) vs the first two at 10% each (or 20% each), and the second-ranked alone."""
import pickle, numpy as np
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
D = {}
for cache in ("cache22_old.pkl", "cache22.pkl"):
    CL, CS = pickle.load(open(cache, "rb"))
    for d in CS:
        c = sorted([x for x in CS[d] if x["under"] and x["tr"] and x["op"] >= 3 and x["op"] >= 1.6 * x["pc"] and 1 <= x["pc"] < 20], key=lambda x: -x["pmdv"])
        if c: D[d] = [x["tr"]["2R"] for x in c]
sec = [(d, r[1]) for d, r in D.items() if len(r) > 1]
for nm, lo, hi in P:
    a = np.array([r for d, r in sec if lo <= d < hi]); print("second-ranked alone %s n=%d avg %+.2f%%" % (nm, len(a), 100 * a.mean()))
def sim(f):
    out = []
    for nm, lo, hi in P:
        eq = peak = 25000.0; dd = 0
        for d in sorted(D):
            if lo <= d < hi: eq += eq * f(D[d]); peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        out.append("%s $%8.0f dd %4.0f%%" % (nm, eq, 100 * dd))
    return " | ".join(out)
print("first at 20% (now):      ", sim(lambda r: 0.2 * r[0]))
print("first two at 10% each:   ", sim(lambda r: 0.1 * sum(r[:2]) if len(r) > 1 else 0.2 * r[0]))
print("first two at 20% each:   ", sim(lambda r: 0.2 * sum(r[:2])))
print("days with 2+ candidates:", {nm: sum(1 for d, r in sec if lo <= d < hi) for nm, lo, hi in P})
