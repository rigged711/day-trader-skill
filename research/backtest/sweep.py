"""Liquidity-sweep and ATR-exhaustion fades on 5m bars, every stock.
Signal on the close of bar k, entry at the OPEN of bar k+1, flat 15:55,
stop/target on later bars, stop first if both touched in a bar."""
import os, sys, json, glob, math, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from events import load, NS
B = os.path.dirname(os.path.abspath(__file__))
FL = 76

def sim(A, j, k, side, stop, tgt):
    e = A[j, k + 1, 0]
    if side > 0 and stop >= e or side < 0 and stop <= e: return None
    risk = abs(e - stop); out = {}
    for name, R in (("1R", 1), ("2R", 2), ("close", None)):
        t = None if R is None else e + side * R * risk
        if name == "tgt" : t = tgt
        x = A[j, FL, 3]
        for m in range(k + 1, FL + 1):
            o, h, l = A[j, m, 0], A[j, m, 1], A[j, m, 2]
            if side > 0:
                if l <= stop: x = min(stop, o) if m > k + 1 else stop; break
                if t is not None and h >= t: x = max(t, o) if m > k + 1 else t; break
            else:
                if h >= stop: x = max(stop, o) if m > k + 1 else stop; break
                if t is not None and l <= t: x = min(t, o) if m > k + 1 else t; break
        out[name] = (side * (x / e - 1), side * (x - e) / risk)
    if tgt is not None:   # the opposite level (e.g. sweep PDH -> target prior-day low/mid)
        x = A[j, FL, 3]
        for m in range(k + 1, FL + 1):
            o, h, l = A[j, m, 0], A[j, m, 1], A[j, m, 2]
            if side > 0:
                if l <= stop: x = min(stop, o); break
                if h >= tgt: x = max(tgt, o); break
            else:
                if h >= stop: x = max(stop, o); break
                if l <= tgt: x = min(tgt, o); break
        out["level"] = (side * (x / e - 1), side * (x - e) / risk)
    return e, out

def run(folder, uni):
    trades = []
    for f in sorted(glob.glob(B + "/" + folder + "/*.json")):
        x = load(f)
        if not x: continue
        dates, A, P = x; sym = os.path.basename(f)[:-5]
        rng = np.nanmax(A[:, :, 1], axis=1) - np.nanmin(A[:, :, 2], axis=1)
        for j in range(15, len(dates)):
            if (dates[j] - dates[j - 1]).days > 5: continue
            atr = np.mean(rng[j - 14:j]); px = A[j, 0, 0]
            if atr <= 0 or not 1 <= px: continue
            pdh, pdl = np.nanmax(A[j - 1, :, 1]), np.nanmin(A[j - 1, :, 2])
            orh, orl = np.max(A[j, :3, 1]), np.min(A[j, :3, 2])
            pre = P[j]
            pmh = max((b[1] for b in pre), default=None); pml = min((b[2] for b in pre), default=None)
            H, L, C, O = A[j, :, 1], A[j, :, 2], A[j, :, 3], A[j, :, 0]
            hod = np.maximum.accumulate(H); lod = np.minimum.accumulate(L)
            hod_at = [int(np.argmax(H[:k + 1])) for k in range(NS)]; lod_at = [int(np.argmin(L[:k + 1])) for k in range(NS)]
            done = set()
            def add(name, k, side, stop, tgt=None):
                if name in done: return
                done.add(name)
                r = sim(A, j, k, side, stop, tgt)
                if r: trades.append((uni, name, sym, dates[j].isoformat(), float(r[0]), {a: [float(b[0]), float(b[1])] for a, b in r[1].items()}))
            for k in range(3, 70):
                h, l, c = H[k], L[k], C[k]
                # 1-2 prior-day high/low sweep: trade through, close back inside; first time today
                if h > pdh and c < pdh and np.all(C[:k] < pdh): add("sweep PDH -> short", k, -1, hod[k], (pdh + pdl) / 2)
                if l < pdl and c > pdl and np.all(C[:k] > pdl): add("sweep PDL -> long", k, 1, lod[k], (pdh + pdl) / 2)
                # 3-4 opening-range sweep (after 10:00)
                if k >= 6:
                    if h > orh and c < orh and np.all(C[3:k] <= orh): add("sweep ORH -> short", k, -1, hod[k], orl)
                    if l < orl and c > orl and np.all(C[3:k] >= orl): add("sweep ORL -> long", k, 1, lod[k], orh)
                # 5-6 sweep of an earlier high/low of day set >= 30 min before
                if k >= 9:
                    ph, pa = hod[k - 1], hod_at[k - 1]
                    if k - pa >= 6 and h > ph and c < ph: add("sweep earlier HOD -> short", k, -1, h, lod[k])
                    pl, la = lod[k - 1], lod_at[k - 1]
                    if k - la >= 6 and l < pl and c > pl: add("sweep earlier LOD -> long", k, 1, l, hod[k])
                # 7-8 premarket high/low sweep (small caps file has premarket)
                if pmh is not None:
                    if h > pmh and c < pmh and np.all(C[:k] < pmh): add("sweep PM high -> short", k, -1, hod[k], pml)
                    if l < pml and c > pml and np.all(C[:k] > pml): add("sweep PM low -> long", k, 1, lod[k], pmh)
                # 9-10 ATR exhaustion: move from LOD (HOD) reaches m x ATR
                for m in (1.5, 2.0, 2.4):
                    if (c - lod[k]) >= m * atr and (C[k - 1] - lod[k - 1]) < m * atr:
                        add("exhaustion up %.1fxATR -> short" % m, k, -1, c + 0.5 * atr)
                    if (hod[k] - c) >= m * atr and (hod[k - 1] - C[k - 1]) < m * atr:
                        add("exhaustion down %.1fxATR -> long" % m, k, 1, c - 0.5 * atr)
    return trades

if __name__ == "__main__":
    T = run("data", "large") + run("small", "small")
    json.dump(T, open(B + "/sweeps.json", "w"))
    print("trades", len(T))
