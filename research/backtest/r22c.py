"""Short sizing by stop distance: size = min(cap, R / risk), vs a flat 20%. Account growth from $25k, short leg alone."""
import pickle, os, numpy as np
CL, CS = pickle.load(open(os.environ.get("CACHE", "cache22.pkl"), "rb"))
PER = [("2024-25", "2024", "2026"), ("2026", "2026", "2027")] if "old" not in os.environ.get("CACHE", "") else [("2022", "2022", "2023"), ("2023", "2023", "2024")]
tr = []
for d in sorted(CS):
    c = sorted([x for x in CS[d] if x["tr"] and x["under"] and 1 <= x["pc"] < 20], key=lambda x: -x["pmdv"])
    if c: tr.append((d, c[0]["tr"]["2R"], c[0]["tr"]["risk"]))
def grow(f):
    out = []
    for p, lo, hi in PER:
        eq = 1.; pk = 1; dd = 0; sz = []
        for d, r, k in tr:
            if lo <= d < hi: s = f(k); sz.append(s); eq *= 1 + s * r; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
        out.append("%s x%5.2f dd %3.0f%% avg size %2.0f%%" % (p, eq, 100 * dd, 100 * np.mean(sz)))
    return " | ".join(out)
print("flat 20%                ", grow(lambda k: 0.2))
for R in (0.02, 0.03, 0.04):
    for cap in (0.3, 0.4):
        print("risk %.0f%%, cap %.0f%%      " % (100 * R, 100 * cap), grow(lambda k, R=R, cap=cap: min(cap, R / max(k, 1e-3))))
