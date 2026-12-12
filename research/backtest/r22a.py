"""Round 22 variants on the cached candidates (cache22.pkl). Per-trade average and t-statistic by period."""
import pickle, os, numpy as np
CL, CS = pickle.load(open(os.environ.get("CACHE", "cache22.pkl"), "rb"))
PER = [("2024-25", "2024", "2026"), ("2026", "2026", "2027")] if "old" not in os.environ.get("CACHE", "") else [("2022", "2022", "2023"), ("2023", "2023", "2024")]
def show(nm, tr):
    out = []
    for p, lo, hi in PER:
        a = np.array([r for d, r in tr if lo <= d < hi])
        out.append("%s n=%3d avg %+6.2f%% t %4.1f" % (p, len(a), 100 * a.mean() if len(a) else 0, a.mean() / a.std() * len(a) ** .5 if len(a) > 2 else 0))
    print("%-52s %s" % (nm, " | ".join(out)))
def hot(sig, take):
    out, h = [], []
    for d, r, x in sig:
        if len(h) >= 10 and sum(h[-10:]) > 0 and take(x): out.append((d, r))
        h.append(r)
    return out
days = sorted(CL)
# long
top = [(d, L[0]["ret"], L[0]) for d in days for L in [[x for x in CL[d] if x["ok"]]] if L]
show("L0 current: top green, hot, VWAP/EMA", hot(top, lambda x: x["vw"]))
walk = [(d, L[0]["ret"], L[0]) for d in days for L in [[x for x in CL[d] if x["ok"] and x["vw"]]] if L]
show("L1 walk to first pick passing VWAP/EMA, hot on those", hot(walk, lambda x: True))
show("L2 walk, no hot filter", [(d, r) for d, r, x in walk])
for k in (2, 3):
    show("L3 top-%d ranks only, walk to VWAP/EMA, hot" % k, hot([(d, L[0]["ret"], L[0]) for d in days for L in [[x for x in CL[d][:k] if x["ok"] and x["vw"]]] if L], lambda x: True))
show("L4 current, but rp >= 0.8 only", hot(top, lambda x: x["vw"] and x["rp"] >= 0.8))
# short
def spick(filt, key, ex="2R", n=1, nth=None):
    out = []
    for d in days:
        c = sorted([x for x in CS.get(d, []) if x["tr"] and x["under"] and filt(x)], key=key)
        if nth is not None: c = c[nth:nth + 1]
        for x in c[:n]: out.append((d, x["tr"][ex]))
    return out
base = lambda x: 1 <= x["pc"] < 20
pm = lambda x: -x["pmdv"]
show("S0 current: most pre-market $, 2R", spick(base, pm))
for ex in ("1.5R", "3R", "close", "half 2R, rest close"): show("S1 exit " + ex, spick(base, pm, ex))
show("S2 second candidate of the day only", spick(base, pm, nth=1))
show("S3 pick by biggest gap", spick(base, lambda x: -x["op"] / x["pc"]))
show("S4 entry by 10:30 only", spick(lambda x: base(x) and x["tr"]["m"] < 390, pm))
show("S5 stop within 15%", spick(lambda x: base(x) and x["tr"]["risk"] <= 0.15, pm))
show("S6 open $5+", spick(lambda x: base(x) and x["op"] >= 5, pm))
show("S7 gap 100%+", spick(lambda x: base(x) and x["op"] >= 2 * x["pc"], pm))
