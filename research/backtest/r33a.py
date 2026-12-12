"""Round 33 analysis. Primary measure: R per trade after costs (every trade sized to the same risk).
Pick on 2024-25 (t-statistic, at least 60 trades), then read 2026 and 2022-23 once, and every year."""
import pickle, itertools, numpy as np
TA, TB, TC = pickle.load(open("r33.pkl", "rb")); O = 330
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
def st(ts, key):
    a = np.array([t[key] for t in ts if key in t and not np.isnan(t[key])])
    if len(a) < 3: return len(a), 0, 0, 0
    return len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, np.mean(a > 0)
def line(ts, key):
    out = []
    for nm, lo, hi in P:
        n, m, t, w = st([x for x in ts if lo <= x["d"] < hi], key); out.append("%s n=%4d %+5.2fR t%4.1f w%2.0f" % (nm, n, m, t, 100 * w))
    yrs = []
    for y in ("2022", "2023", "2024", "2025", "2026"):
        n, m, t, w = st([x for x in ts if x["d"][:4] == y], key); yrs.append("%+.2f(%d)" % (m, n))
    return " | ".join(out) + " | yrs " + " ".join(yrs)
FIL = {"all": lambda t: True, "above VWAP": lambda t: t["above_vwap"], "below VWAP": lambda t: not t["above_vwap"],
       "light flush": lambda t: t["flush_vol"] < 1, "heavy flush": lambda t: t["flush_vol"] >= 1,
       "entry vol > flush": lambda t: t["entry_vol"] > 1, "entry vol <= flush": lambda t: t["entry_vol"] <= 1,
       "room >= 1.5R or new high": lambda t: t["room"] >= 1.5 or t["newhigh"], "room < 1.5R": lambda t: not (t["room"] >= 1.5 or t["newhigh"]),
       "new high": lambda t: t["newhigh"], "PMH broken": lambda t: t["k"] >= O and t["pmh_room"] <= 0,
       "not extended (<10% over 20 EMA)": lambda t: t["ext9"] < 0.10}
FIL["3 questions (VWAP+room+light flush)"] = lambda t: t["above_vwap"] and (t["room"] >= 1.5 or t["newhigh"]) and t["flush_vol"] < 1
FIL["VWAP + light flush"] = lambda t: t["above_vwap"] and t["flush_vol"] < 1
FIL["VWAP + room"] = lambda t: t["above_vwap"] and (t["room"] >= 1.5 or t["newhigh"])
FIL["room + light flush"] = lambda t: (t["room"] >= 1.5 or t["newhigh"]) and t["flush_vol"] < 1
print("A) A+ setup with the 3 questions")
for (t0, gm, n) in ((O, 1.6, 1), (O, 1.3, 1), (O - 150, 1.3, 1), (O - 150, 1.6, 1), (O, 1.6, 3)):
    base = [t for t in TA if t["t0"] == t0 and t["gap"] == gm and t["i"] < n]
    print("\n== window %s gap %d%%+ first %d/stock" % ("9:30-10:30" if t0 == O else "7:00-10:30", 100 * (gm - 1), n))
    for fn, f in FIL.items():
        ts = [t for t in base if f(t)]
        best = max(("R%.1f" % g for g in (0.5, 1.0, 1.5, 2.0)), key=lambda k: st([x for x in ts if "2024" <= x["d"] < "2026"], k)[2])
        print("  %-38s 1.5R: %s" % (fn, line(ts, "R1.5")))
        if fn in ("all",):
            for g in (0.5, 1.0, 2.0): print("  %-38s %.1fR: %s" % ("", g, line(ts, "R%.1f" % g)))
            for g in (1.0, 1.5): print("  %-38s struct stop %.1fR: %s" % ("", g, line(ts, "SR%.1f" % g)))
print("\nB) Reversal at the open")
for lev in ("9 EMA", "VWAP"):
    ts = [t for t in TB if t["lev"] == lev]
    for g in (0.5, 1.0, 1.5, 2.0): print("  %-6s %.1fR: %s" % (lev, g, line(ts, "R%.1f" % g)))
print("\nC) Squeeze into the open")
for nm in ("open", "9:45"):
    for g in (0.5, 1.0, 1.5, 2.0): print("  out by %-5s %.1fR: %s" % (nm, g, line(TC, "%s R%.1f" % (nm, g))))
