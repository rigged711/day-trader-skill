"""The round 31 pick by year, with a 5% stop cap, sizing (40% of the account a trade, or 1% risk capped at 40%),
extra slippage, and without the best trades."""
import pickle, numpy as np
T = pickle.load(open("r31.pkl", "rb")); O = 330
P = [t for t in T if t["trend"] == "9" and t["entry"] == "reclaim" and t["t0"] == O and t["gap"] == 1.6 and t["i"] == 0]
P.sort(key=lambda t: (t["d"], t["k"]))
EX = "1.5R"
def yr(ts, ex=EX, extra=0.0):
    out = []
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([t[ex] - 2 * extra for t in ts if t["d"][:4] == y])
        out.append("%s %3d %+5.2f%%" % (y[2:], len(a), 100 * a.mean() if len(a) else 0))
    a = np.array([t[ex] - 2 * extra for t in ts]); return " | ".join(out) + " | all %d %+5.2f%% t %.1f" % (len(a), 100 * a.mean(), a.mean() / a.std() * len(a) ** .5)
print("pick, 1.5R          ", yr(P))
P5 = [t for t in P if t["risk"] <= 0.05]
print("pick, stop <= 5%     ", yr(P5))
for ex in ("1R", "2R", "half 2R, trail"): print("pick, %-14s" % ex, yr(P, ex))
print("pick, +0.2%% slippage a side", yr(P, extra=0.002))
print("pick, +0.5%% slippage a side", yr(P, extra=0.005))
r = sorted([t[EX] for t in P]); print("without the 10 best trades: %+.2f%%" % (100 * np.mean(r[:-10])), " median trade %+.2f%%" % (100 * np.median(r)))
print("stop size: median %.1f%%, share within 5%%: %.0f%%" % (100 * np.median([t["risk"] for t in P]), 100 * np.mean([t["risk"] <= 0.05 for t in P])))
print("trades a week (2024-26):", round(len([t for t in P if t["d"] >= "2024"]) / 150, 1))
for nm, ts, size in (("40% a trade, stop <= 5%", P5, lambda t: 0.4), ("1% risk a trade, max 40%", P, lambda t: min(0.4, 0.01 / t["risk"])),
                     ("2% risk a trade, max 40%", P, lambda t: min(0.4, 0.02 / t["risk"]))):
    for lo, hi in (("2022", "2024"), ("2024", "2026"), ("2026", "2027"), ("2024", "2027")):
        eq = 25000.; pk = eq; dd = 0
        for t in ts:
            if lo <= t["d"] < hi: eq *= 1 + size(t) * t[EX]; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
        print("  %-26s %s-%s $25k -> $%7.0f  worst drop %3.0f%%" % (nm, lo, int(hi) - 1, eq, 100 * dd))
