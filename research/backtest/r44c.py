"""Round 44: can the A+ long run on the free real-time IEX feed? The trend, flush, EMAs and VWAP come from IEX
1-minute bars (what a free live feed shows); the 500k-share check uses the full-market volume (a scanner shows it);
the buy-stop, stop and target are filled on the full-market SIP bars, as a real order would be.
Compared with the same rule run entirely on SIP. Gap 60%+, 9:30-10:30, first setup, 10%+ above VWAP, 1.5R."""
import json, os, pickle, warnings, collections
import numpy as np
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
def setup(P, A, pc, cvS, vline):
    """P: bars for detection (IEX or SIP), A: SIP bars for fills. First A+ setup 9:30-10:30."""
    o, h, l, c, v = (P[:, i] for i in range(5)); v = np.nan_to_num(v)
    e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
    vw = np.cumsum(np.nan_to_num((h + l + c) / 3) * v) / np.maximum(cv, 1)
    prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
    with np.errstate(invalid="ignore"):
        ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cvS >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
    for j in np.nonzero(ok)[0]:
        if j < O or j >= O + 60 or c[j - 1] < 1.3 * pc: continue
        trig = max(l[j - 1], e9[j]) + 0.01; st = l[j] - 0.01
        for k in range(j + 1, min(j + 4, 686)):
            if np.isnan(A[k, 1]): continue
            if A[k, 2] <= st and A[k, 1] < trig: break         # both in one candle = filled, then stopped
            if A[k, 1] >= trig:
                if LIM is not None and A[k, 0] > trig + LIM: break      # opened past the limit: no fill
                e = max(A[k, 0], trig)
                if 0 < (e - st) / e <= 0.10: return dict(j=j, k=k, e=float(e), st=float(st), vw=float(e / vw[k - 1]))
                break                                          # no fill: look for the next flush (as r31 seq does)
    return None
import sys
LIM = None if sys.argv[1] == "none" else float(sys.argv[1])
rows = []
for f in sorted(os.listdir("alp/iex")):
    d = f[:-5]; I = json.load(open("alp/iex/" + f)); M = {}
    for dr in ("alp/m1", "alp/m1x", "alp/m1p"):
        g = "%s/%s.json" % (dr, d)
        if os.path.exists(g):
            for s, b in json.load(open(g)).items():
                if s in I: M.setdefault(s, b)
    for s in I:
        if s not in M: continue
        pc = PC.get((s, d)); A = ff(grid(M[s], d)); B = ff(grid(I[s], d)); cvS = np.cumsum(np.nan_to_num(A[:, 4]))
        for src, P in (("SIP", A), ("IEX", B)):
            t = setup(P, A, pc, cvS, 1.10)
            if t and t["e"] / pc >= 1.6 and t["vw"] > 1.10:
                risk = (t["e"] - t["st"]) / t["e"]
                rows.append(dict(src=src, d=d, sym=s, k=t["k"], e=t["e"], R=(exit_at(A, t["k"], t["e"], t["st"], 1.5) - 0.006) / risk))
pickle.dump(rows, open("r44_%s.pkl" % sys.argv[1], "wb"))
for src in ("SIP", "IEX"):
    for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027")):
        a = np.array([r["R"] for r in rows if r["src"] == src and lo <= r["d"] < hi])
        print("%s %s n=%3d avg %+.2fR t%4.1f w%2.0f" % (src, nm, len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, 100 * np.mean(a > 0)))
S = {(r["d"], r["sym"]): r for r in rows if r["src"] == "SIP"}; X = {(r["d"], r["sym"]): r for r in rows if r["src"] == "IEX"}
both = set(S) & set(X)
print("SIP signals %d, IEX signals %d, both %d, same entry minute %d" % (len(S), len(X), len(both), sum(S[k]["k"] == X[k]["k"] for k in both)))
