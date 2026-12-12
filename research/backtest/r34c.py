"""Round 34c: the 'strong control' A+ (gap 60%+, first setup, buy 10%+ above VWAP, 1.5R): extra slippage,
median, without the best trades, one trade a day, and $25k at 1% risk (max 40% in a stock), 2024-2026."""
import pickle, numpy as np, collections
T = pickle.load(open("r34.pkl", "rb"))
S = sorted([t for t in T if t["i"] == 0 and t["gap"] >= 1.6 and t["vw"] > 1.10], key=lambda t: (t["d"], t["k"]))
def m(a): a = np.array(a); return "n=%d avg %+.2fR t %.1f" % (len(a), a.mean(), a.mean() / a.std() * len(a) ** .5)
for lo, hi in (("2022", "2024"), ("2024", "2026"), ("2026", "2027"), ("2022", "2027")):
    ts = [t for t in S if lo <= t["d"] < hi]; R = [t["R1.5"] for t in ts]
    print(lo, hi, m(R), "| +0.2%% slip a side %s" % m([t["R1.5"] - 0.004 / t["risk"] for t in ts]),
          "| +0.5%%: %s" % m([t["R1.5"] - 0.01 / t["risk"] for t in ts]), "| median %+.2fR" % np.median(R),
          "| w/o best 10 %+.2fR" % np.mean(sorted(R)[:-10]), "| avg stop %.1f%%" % (100 * np.mean([t["risk"] for t in ts])))
day1 = {}
for t in S: day1.setdefault(t["d"], t)
print("first trade of the day only:", m([t["R1.5"] for t in day1.values() if t["d"] >= "2024"]))
for riskp in (0.01, 0.02):
    eq = 25000.0; peak = eq; dd = 0; byy = collections.OrderedDict()
    for t in S:
        if t["d"] < "2024": continue
        size = min(riskp * eq / t["risk"], 0.4 * eq); eq += size * t["risk"] * t["R1.5"]
        peak = max(peak, eq); dd = min(dd, eq / peak - 1); byy[t["d"][:4]] = eq
    print("risk %d%%: $25k -> $%.0f, worst drop %.0f%%, by year end %s" % (100 * riskp, eq, 100 * dd, {k: round(v) for k, v in byy.items()}))
print("recent:", [(t["d"], t["sym"], round(t["R1.5"], 2)) for t in S[-8:]])
