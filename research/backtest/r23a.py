import pickle, os, numpy as np
CS = pickle.load(open(os.environ.get("OUT", "cache23.pkl"), "rb"))
PER = [("2024-25", "2024", "2026"), ("2026", "2026", "2027")] if "old" not in os.environ.get("OUT", "") else [("2022", "2022", "2023"), ("2023", "2023", "2024")]
def show(nm, tr):
    out = []
    for p, lo, hi in PER:
        a = np.array([r for d, r in tr if lo <= d < hi])
        out.append("%s n=%3d avg %+6.2f%% t %4.1f" % (p, len(a), 100 * a.mean() if len(a) else 0, a.mean() / a.std() * len(a) ** .5 if len(a) > 2 else 0))
    print("%-48s %s" % (nm, " | ".join(out)))
def pick(key, lim, g=1.6):
    out = []
    for d in sorted(CS):
        c = [x for x in CS[d] if key in x and x[key][0] < lim and x["gap"] >= g]
        if c: out.append((d, max(c, key=lambda x: x["pmdv"])[key][1]))
    return out
for lim, t in ((390, "10:30"), (420, "11:00"), (450, "11:30"), (480, "12:00")):
    show("current short, entry by " + t, pick("cur", lim))
for lim, t in ((420, "11:00"), (480, "12:00")):
    show("skipped gappers, VWAP loss short, by " + t, pick("vw", lim))
    show("  same, gap 100%+", pick("vw", lim, 2.0))
# combined: current by 11:00, else VWAP-loss by 12:00
cur = dict(pick("cur", 420)); vw = dict(pick("vw", 480))
show("current, else VWAP-loss short", sorted({**vw, **cur}.items()))
