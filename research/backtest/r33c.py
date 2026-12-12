import pickle, numpy as np
T = pickle.load(open("r33b.pkl", "rb")); O = 330
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
def line(ts, key):
    out = []
    for nm, lo, hi in P:
        a = np.array([t[key] for t in ts if lo <= t["d"] < hi and key in t])
        out.append("%s n=%4d %+5.2fR t%4.1f w%2.0f" % (nm, len(a), a.mean() if len(a) else 0, a.mean() / a.std() * len(a) ** .5 if len(a) > 2 else 0, 100 * np.mean(a > 0) if len(a) else 0))
    yrs = []
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([t[key] for t in ts if t["d"][:4] == y and key in t]); yrs.append("%+.2f(%d)" % (a.mean() if len(a) else 0, len(a)))
    return " | ".join(out) + " | " + " ".join(yrs)
for (t0, gm, n) in ((O, 1.6, 1), (O, 1.3, 1), (O, 1.6, 3), (O, 1.3, 3), (O - 150, 1.3, 1), (O - 150, 1.6, 1)):
    base = [t for t in T if t["t0"] == t0 and t["gap"] == gm and t["i"] < n]
    print("\n== %s gap %d%% %d/stock" % ("9:30-10:30" if t0 == O else "7:00-10:30", 100 * (gm - 1), n))
    for fn, f in (("close entry, all", lambda t: True), ("close entry, vol > flush", lambda t: t["volk"] > 1),
                  ("close entry, vol > 1.5x flush", lambda t: t["volk"] > 1.5), ("close entry, vol <= flush", lambda t: t["volk"] <= 1),
                  ("close entry, prior candle vol > flush", lambda t: t["volprev"] > 1)):
        ts = [t for t in base if f(t)]
        for tg in (1.0, 1.5, 2.0): print("  %-38s %.1fR %s" % (fn, tg, line(ts, "CR%.1f" % tg)))
