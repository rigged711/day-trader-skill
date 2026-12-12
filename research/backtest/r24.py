"""Long on every period: 2022-23 (fresh) and 2024-26. Pieces of the rule, pooled results, and the trades themselves."""
import pickle, numpy as np
def load(f):
    CL, CS = pickle.load(open(f, "rb")); return CL
CL = {**load("cache22_old.pkl"), **load("cache22.pkl")}
days = sorted(CL)
top = [(d, L[0]["ret"], L[0]) for d in days for L in [[x for x in CL[d] if x["ok"]]] if L]
def hot(sig, take):
    out, h = [], []
    for d, r, x in sig:
        if len(h) >= 10 and sum(h[-10:]) > 0 and take(x): out.append((d, r))
        h.append(r)
    return out
def show(nm, tr):
    s = []
    for y in ("2022", "2023", "2024", "2025", "2026", "all"):
        a = np.array([r for d, r in tr if y == "all" or d[:4] == y])
        s.append("%s %3d %+5.1f%%" % (y, len(a), 100 * a.mean() if len(a) else 0))
    print("%-34s %s" % (nm, " | ".join(s)))
show("every green 10:30 signal", [(d, r) for d, r, x in top])
show("VWAP/EMA rule only", [(d, r) for d, r, x in top if x["vw"]])
show("fails VWAP/EMA", [(d, r) for d, r, x in top if not x["vw"]])
show("hot filter only", hot(top, lambda x: True))
show("hot + VWAP/EMA (current)", hot(top, lambda x: x["vw"]))
show("hot, fails VWAP/EMA", hot(top, lambda x: not x["vw"]))
print([(d, x["sym"], round(100 * r, 1)) for d, r, x in top if x["vw"] and d < "2024"][:40])
