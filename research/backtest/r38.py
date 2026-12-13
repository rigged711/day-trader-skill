"""Round 38: exits for the strong-control A+ long (gap 60%+, first setup, 9:30-10:30, 10%+ above VWAP).
Exits: 1R, 1.5R, 2R; breakeven after 1R then 2R; half at 1R then the rest at 3R; half at 1.5R then trail under the
9 EMA (exit when a candle closes under it); all out on a close under the 9 EMA; 1.5R or out after 15 or 30 minutes.
Costs 0.3% a side. Results in R."""
import json, os, pickle, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
want = {(t["d"], t["sym"]) for t in pickle.load(open("r34.pkl", "rb")) if t["i"] == 0 and t["gap"] >= 1.6 and t["vw"] > 1.10}
def run(A, k, e, st, e9, mode):
    r = e - st; s = st; half = None; T = None
    for m in range(k, 686):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if l <= s:
            x = (min(s, o) if m > k else s) / e - 1; return x if half is None else 0.5 * half + 0.5 * x
        if m == k: continue
        if mode.startswith("1.5R, out after"):
            if h >= e + 1.5 * r: return max(e + 1.5 * r, o) / e - 1
            if m - k >= int(mode.split()[-2]): return c / e - 1
        elif mode[0].isdigit() and mode.endswith("R") and " " not in mode:
            tg = float(mode[:-1])
            if h >= e + tg * r: return max(e + tg * r, o) / e - 1
        elif mode == "breakeven at 1R, out at 2R":
            if h >= e + r: s = max(s, e)
            if h >= e + 2 * r: return max(e + 2 * r, o) / e - 1
        elif mode == "half 1R, rest 3R":
            if half is None and h >= e + r: half = r / e; s = max(s, e)
            if h >= e + 3 * r: return 0.5 * half + 0.5 * (max(e + 3 * r, o) / e - 1)
        elif mode == "half 1.5R, trail 9 EMA":
            if half is None and h >= e + 1.5 * r: half = 1.5 * r / e; s = max(s, e)
            if half is not None and c < e9[m]: return 0.5 * half + 0.5 * (c / e - 1)
        elif mode == "close under 9 EMA":
            if c < e9[m]: return c / e - 1
    x = A[685, 3] / e - 1; return x if half is None else 0.5 * half + 0.5 * x
MODES = ("1R", "1.5R", "2R", "breakeven at 1R, out at 2R", "half 1R, rest 3R", "half 1.5R, trail 9 EMA", "close under 9 EMA", "1.5R, out after 15 min", "1.5R, out after 30 min")
out = []
for d in days:
    syms = {s for dd, s in want if dd == d}
    if not syms: continue
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items():
                if s in syms: M.setdefault(s, b)
    for s, b in M.items():
        pc = PC.get((s, d)); A = ff(grid(b, d)); h = A[:, 1]; o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v); vw = np.cumsum(np.nan_to_num((h + l + c) / 3) * v) / np.maximum(cv, 1)
        prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
        with np.errstate(invalid="ignore"):
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        S = seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, O, O + 60, 1, 1.3, c)
        if not S: continue
        j, k, e, st = S[0]
        if not (e / pc >= 1.6 and e / vw[k - 1] > 1.10): continue
        risk = (e - st) / e; out.append(dict(d=d, sym=s, **{m: (run(A, k, e, st, e9, m) - 0.006) / risk for m in MODES}))
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
for m in MODES:
    s = []
    for nm, lo, hi in P:
        a = np.array([t[m] for t in out if lo <= t["d"] < hi]); s.append("%s n=%3d %+.2fR t%4.1f w%2.0f" % (nm, len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, 100 * np.mean(a > 0)))
    print("%-28s %s" % (m, " | ".join(s)))
pickle.dump(out, open("r38.pkl", "wb"))
