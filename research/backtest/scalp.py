"""Small caps, long only, intraday only. No break = no trade.
Entries (signal on close of bar k, buy OPEN of bar k+1, first per stock/day per setup):
  PMH break   : first close above the pre-market high, stock >= +5% on day, bar vol >= 2x avg bar
  HOD break   : new high of day on a green bar, >= +5% on day, bar vol >= 2x avg bar
  dip & break : stock ran >= 15% (HOD vs prev close), pulled back >= 5% off HOD, then a bar closes
                above the prior bar's high while still >= +10% on day (first pullback)
  gap ORB     : gap >= 20%, first close above the first 5-min bar's high
Exits grid: take profit TP, stop SL (structure = signal bar low / dip low, or fixed %),
time stop (after N bars, if not up >= 1%, sell), flat 15:55. Stop checked first in a bar."""
import os, sys, json, glob, math, collections, itertools
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from events import load, NS
B = os.path.dirname(os.path.abspath(__file__)); FL = 76
COST = float(os.environ.get("COST", "0.002"))
TPS = (0.03, 0.05, 0.10, 0.20, None); SLS = ("struct", 0.03, 0.05); TSS = (None, 3, 6)
def exits(A, j, k, struct):
    e = A[j, k + 1, 0]; res = {}
    for tp, sl, ts in itertools.product(TPS, SLS, TSS):
        stop = struct if sl == "struct" else e * (1 - sl)
        if stop >= e: res[(tp, sl, ts)] = None; continue
        tgt = e * (1 + tp) if tp else None; x = A[j, FL, 3]
        for m in range(k + 1, FL + 1):
            o, h, l, c = A[j, m, :4]
            if l <= stop: x = min(stop, o); break
            if tgt and h >= tgt: x = max(tgt, o); break
            if ts and m == k + ts and c < e * 1.01: x = c; break
        res[(tp, sl, ts)] = x / e - 1
    return e, res
rows = []
for f in sorted(glob.glob(B + "/small/*.json")):
    x = load(f)
    if not x: continue
    dates, A, P = x; sym = os.path.basename(f)[:-5]
    barvol = np.nanmean(A[:, :, 4], axis=1)
    for j in range(1, len(dates)):
        if (dates[j] - dates[j - 1]).days > 5: continue
        avgbar = np.mean(barvol[max(0, j - 20):j])
        if avgbar <= 0: continue
        pc = A[j - 1, NS - 1, 3]; op = A[j, 0, 0]
        if not 1 <= op <= 20: continue
        pmh = max((b[1] for b in P[j]), default=None)
        O, H, L, C, V = (A[j, :, i] for i in range(5))
        hod = np.maximum.accumulate(H)
        done = set()
        def take(name, k, struct):
            if name in done: return
            done.add(name); e, r = exits(A, j, k, struct)
            rows.append((name, sym, dates[j].isoformat(), float(e), {"%s|%s|%s" % kk: (None if v is None else float(v)) for kk, v in r.items()}))
        diplow = None
        for k in range(1, 70):
            dc = C[k] / pc - 1
            if pmh and C[k] > pmh and np.all(C[:k] <= pmh) and dc >= .05 and V[k] >= 2 * avgbar:
                take("PMH break", k, L[k])
            if H[k] > hod[k - 1] and C[k] > O[k] and dc >= .05 and V[k] >= 2 * avgbar:
                take("HOD break", k, L[k])
            run = hod[k] / pc - 1
            if run >= .15 and C[k] <= hod[k] * .95:
                diplow = L[k] if diplow is None else min(diplow, L[k])
            if diplow is not None and C[k] > H[k - 1] and dc >= .10 and C[k] > hod[k] * .95 * 0 + C[k - 1]:
                take("dip & break", k, diplow)
            if op / pc - 1 >= .20 and k >= 1 and C[k] > H[0] and np.all(C[1:k] <= H[0]):
                take("gap ORB", k, L[0] if L[0] < C[k] else L[k])
json.dump(rows, open(B + "/scalp.json", "w"))
dates = sorted({r[2] for r in rows}); cut = dates[len(dates) // 2]
def st(rr, key):
    v = [(r[2], r[4][key]) for r in rr if r[4][key] is not None]
    if len(v) < 10: return None
    a = np.array([x for _, x in v]) - 2 * COST
    by = collections.defaultdict(list)
    for (d, _), y in zip(v, a): by[d].append(y)
    dr = np.array([np.mean(y) for y in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return dict(n=len(a), avg=a.mean() * 100, win=(a > 0).mean() * 100, t=t)
out = []
for name in sorted({r[0] for r in rows}):
    rr = [r for r in rows if r[0] == name]
    for key in rr[0][4]:
        a = st([r for r in rr if r[2] < cut], key); b = st([r for r in rr if r[2] >= cut], key)
        if a and b: out.append((name, key, a, b))
fmt = lambda s: "n=%5d %+6.2f%% w%3.0f%% t%+5.1f" % (s["n"], s["avg"], s["win"], s["t"])
print("entries:", collections.Counter(r[0] for r in rows), " cost %d bps/side, train < %s <= test" % (COST * 1e4, cut))
print("%-12s %-22s | %-29s | %-29s" % ("entry", "TP|SL|timestop(bars)", "TRAIN", "TEST"))
out.sort(key=lambda z: -z[2]["t"])
for name, key, a, b in out[:25]:
    print("%-12s %-22s | %s | %s" % (name, key, fmt(a), fmt(b)))
print("\nBest exit per entry (by train):")
for name in sorted({o[0] for o in out}):
    z = [o for o in out if o[0] == name][0]
    print("  %-12s %-22s | %s | %s" % (name, z[1], fmt(z[2]), fmt(z[3])))
print("\nconfigs %d; positive in both halves %d; t>2 both %d" % (len(out), sum(1 for o in out if o[2]["avg"] > 0 and o[3]["avg"] > 0), sum(1 for o in out if o[2]["t"] > 2 and o[3]["t"] > 2)))
