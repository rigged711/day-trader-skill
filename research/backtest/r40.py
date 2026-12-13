"""Round 40: sizing the 10:00 short. Flat 20% (now) vs risk-based: lose X% of the account at the stop, capped at
Y% of the account. Also: take the top 2 candidates (by pre-market $) at half size each. Compounded from $25,000 in
each period separately; pick on 2024-25 by return / worst drop, read 2026 and 2022-23."""
import pickle, numpy as np, collections
T = pickle.load(open("r37.pkl", "rb"))
def sim(ts, fn):
    out = {}
    for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024")):
        eq = peak = 25000.0; dd = 0
        for t in ts:
            if not lo <= t["d"] < hi: continue
            eq += fn(t, eq) * t["r"]; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        out[nm] = (eq, dd)
    return out
rows = [("flat 20% (now)", lambda t, eq: 0.2 * eq)]
for x in (0.01, 0.015, 0.02, 0.03):
    for cap in (0.2, 0.3, 0.4):
        rows.append(("risk %.1f%%, cap %d%%" % (100 * x, 100 * cap), (lambda x, cap: lambda t, eq: min(x * eq / t["risk"], cap * eq))(x, cap)))
for x in (0.25, 0.3):
    rows.append(("flat %d%%" % (100 * x), (lambda x: lambda t, eq: x * eq)(x)))
for nm, fn in rows:
    o = sim(T, fn)
    print("%-22s " % nm + " | ".join("%s $%9.0f dd %4.0f%% ratio %5.1f" % (k, e, 100 * d, (e / 25000 - 1) / -d if d else 0) for k, (e, d) in o.items()))
print("avg stop %.1f%%, median %.1f%%" % (100 * np.mean([t["risk"] for t in T]), 100 * np.median([t["risk"] for t in T])))
