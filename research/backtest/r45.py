"""Round 45: Momentum's A+ setup on his own screener's stocks (the 5-filter list from the night before; point-in-time
lists from pit.py / pit_old.py), with no gap requirement. 9:30-10:30, first setup per stock, 1.5R, costs 0.3% a side.
Splits by distance above VWAP and by today's gap, and the top-ranked pick only."""
import json, os, pickle, collections, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
rows = []
for lst, dirs in (("pit_old_picks.json", ("alp/m1o",)), ("pit_picks.json", ("alp/m1", "alp/m1x", "alp/m1p"))):
    byd = collections.defaultdict(list)
    for p in json.load(open(lst)): byd[p["d"]].append(p)
    for d, ps in sorted(byd.items()):
        M = {}
        for dr in dirs:
            f = "%s/%s.json" % (dr, d)
            if os.path.exists(f):
                for s, b in json.load(open(f)).items(): M.setdefault(s, b)
        ranked = sorted(ps, key=lambda p: -p["rp"])
        for rank, p in enumerate(ranked):
            s = p["sym"]; pc = PC.get((s, d))
            if s not in M or not pc: continue
            A = ff(grid(M[s], d)); h = A[:, 1]; o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
            e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
            vw = np.cumsum(np.nan_to_num((h + l + c) / 3) * v) / np.maximum(cv, 1)
            prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
            with np.errstate(invalid="ignore"):
                ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
            ok[:61] = False
            S = seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, O, O + 60, 1, 0.0, c)
            if not S: continue
            j, k, e, st = S[0]; risk = (e - st) / e
            rows.append(dict(d=d, sym=s, rank=rank, gap=float(e / pc), vw=float(e / vw[k - 1]), R=(exit_at(A, k, e, st, 1.5) - 0.006) / risk))
pickle.dump(rows, open("r45.pkl", "wb"))
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
def show(nm, f):
    out = []
    for p, lo, hi in P:
        a = np.array([r["R"] for r in rows if lo <= r["d"] < hi and f(r)])
        out.append("%s n=%4d %+.2fR t%4.1f w%2.0f" % (p, len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, 100 * np.mean(a > 0)) if len(a) > 2 else "%s n=%d" % (p, len(a)))
    print("  %-34s %s" % (nm, " | ".join(out)))
show("all screener stocks", lambda r: True)
show("top-ranked pick only", lambda r: r["rank"] == 0)
for c in (1.0, 1.05, 1.10): show("10%%+ VWAP rule: > VWAP x %.2f" % c, lambda r, c=c: r["vw"] > c)
for lo, hi in ((0, 1.0), (1.0, 1.1), (1.1, 1.3), (1.3, 1.6), (1.6, 99)): show("buy at %.0f%% to %.0f%% vs prior close" % (100 * (lo - 1), 100 * (hi - 1)), lambda r, lo=lo, hi=hi: lo <= r["gap"] < hi)
show("under 60% gap, > VWAP x 1.10", lambda r: r["gap"] < 1.6 and r["vw"] > 1.10)
