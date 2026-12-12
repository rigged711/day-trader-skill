"""The video's three setups, long only, 5m bars, signals 9:45-15:00, flat 15:55.
Stop/target checked from the bar after entry; stop first if both touched."""
import os as _os, sys as _sys
BT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import os, sys, json, glob, math, collections
import numpy as np
from events import load, NS
B = BT; FL = 76
COST = {"large": 0.0005, "small": 0.002}

def ema(x, n=9):
    a = 2 / (n + 1); out = np.empty_like(x); out[0] = x[0]
    for i in range(1, len(x)): out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out

def manage(A, j, n, e, stop):
    """Entered during bar n at e. -> {exit: return}"""
    if stop >= e: return None
    risk = e - stop; res = {}
    for name, R in (("1R", 1), ("2R", 2), ("3R", 3), ("close", None)):
        tgt = e + R * risk if R else None; x = A[j, FL, 3]
        if A[j, n, 3] <= stop: res[name] = A[j, n, 3] / e - 1; continue   # closed below stop in the entry bar
        for m in range(n + 1, FL + 1):
            o, h, l = A[j, m, :3]
            if l <= stop: x = min(stop, o); break
            if tgt and h >= tgt: x = max(tgt, o); break
        res[name] = x / e - 1
    return res

def buy_stop(A, j, start, trig, stop, window=3):
    """Buy if price trades above trig within `window` bars from `start`; cancel if stop hit first."""
    for n in range(start, min(start + window, FL)):
        o, h, l = A[j, n, :3]
        if l <= stop and h <= trig: return None
        if h > trig: return n, max(o, trig)
    return None

trades = []
for uni, folder in (("large", "data"), ("small", "small")):
    for f in sorted(glob.glob(B + "/" + folder + "/*.json")):
        x = load(f)
        if not x: continue
        dates, A, P = x; sym = os.path.basename(f)[:-5]
        barvol = np.nanmean(A[:, :, 4], axis=1)
        brng = np.nanmean(A[:, :, 1] - A[:, :, 2], axis=1)
        for j in range(1, len(dates)):
            if (dates[j] - dates[j - 1]).days > 5: continue
            av = np.mean(barvol[max(0, j - 20):j]); ar = np.mean(brng[max(0, j - 20):j])
            if av <= 0 or ar <= 0 or A[j, 0, 0] < 1: continue
            O, H, L, C, V = (A[j, :, i] for i in range(5))
            tp = (H + L + C) / 3; cv = np.cumsum(V); vw = np.where(cv > 0, np.cumsum(tp * V) / np.maximum(cv, 1), C)
            e9 = ema(C); body = np.abs(C - O)
            pdh = np.nanmax(A[j - 1, :, 1]); hod = np.maximum.accumulate(H)
            done = set()
            def rec(name, n, e, stop):
                if name in done: return
                r = manage(A, j, n, e, stop)
                if r is None: return
                done.add(name)
                trades.append((uni, name, sym, dates[j].isoformat(), r))
            for k in range(3, 60):
                # ---- 1. VWAP reclaim -> manipulation candle -> break of its high
                if "VWAP reclaim" not in done and C[k] > vw[k] and C[k] > O[k] and np.sum(C[k - 3:k] < vw[k - 3:k]) >= 2 \
                        and body[k] >= 1.5 * np.mean(body[max(0, k - 10):k]) and V[k] >= 1.5 * av:
                    for m in range(k + 1, min(k + 7, 66)):
                        sup = max(vw[m], e9[m])
                        if C[m] < vw[m]: break                       # lost VWAP: setup dead
                        if L[m] <= sup * 1.002 and C[m] >= sup and C[m] >= O[m] - 0.1 * (H[m] - L[m]):
                            hit = buy_stop(A, j, m + 1, H[m], L[m])
                            if hit: rec("VWAP reclaim", hit[0], hit[1], L[m])
                            break
                # ---- 2. supply -> demand: break of a past supply level on volume, retest with a bottoming tail
                for lvl_name, S in (("supply=prior-day high", pdh), ("supply=earlier HOD", hod[k - 6] if k >= 9 and hod[k - 1] == hod[k - 6] else None)):
                    nm = "supply->demand (%s)" % lvl_name
                    if S is None or nm in done: continue
                    if C[k] > S and C[k - 1] <= S and C[k] > O[k] and V[k] >= 2 * av:
                        for m in range(k + 2, min(k + 13, 66)):
                            if C[m] < S * 0.995: break               # supply did not flip to demand
                            rng = H[m] - L[m]
                            if rng > 0 and L[m] <= S * 1.003 and C[m] > S and (min(O[m], C[m]) - L[m]) >= 0.5 * rng:
                                hit = buy_stop(A, j, m + 1, H[m], L[m])
                                if hit: rec(nm, hit[0], hit[1], L[m])
                                break
                # ---- 3. coiled breakout: run-up, tight shelf on falling volume, break on volume, room above
                for N in (4, 6):
                    nm = "coiled breakout shelf=%d" % (N * 5)
                    if nm in done or k < N + 7: continue
                    sh = slice(k - N, k)
                    shi, slo = np.max(H[sh]), np.min(L[sh])
                    if shi - slo > 1.5 * ar: continue                            # tight range
                    if C[k - N - 1] < C[k - N - 7] + 2 * ar: continue            # it ran up first
                    if np.mean(V[sh]) >= np.mean(V[k - N - 6:k - N]): continue   # volume dried up on the shelf
                    if not (C[k] > shi and V[k] >= 2 * np.mean(V[sh])): continue # breaks with volume
                    room = (pdh - C[k]) if pdh > C[k] else np.inf
                    if room < 2 * (C[k] - slo): continue                         # needs range above
                    rec(nm, k + 1, O[k + 1], slo)
json.dump(trades, open(B + "/video3.json", "w"))
dates = sorted({t[3] for t in trades}); cut = dates[len(dates) // 2]
def st(rows, ex, uni):
    if len(rows) < 10: return None
    r = np.array([x[4][ex] - 2 * COST[uni] for x in rows])
    by = collections.defaultdict(list)
    for x, v in zip(rows, r): by[x[3]].append(v)
    dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return "n=%5d %+6.2f%% w%3.0f%% t%+5.1f" % (len(r), r.mean() * 100, (r > 0).mean() * 100, t), r.mean(), t
print("train < %s <= test; cost large 5 / small 20 bps a side" % cut)
print("%-6s %-38s %-5s | %-29s | %-29s" % ("uni", "setup", "exit", "TRAIN", "TEST"))
both = 0; tot = 0
for (uni, name) in sorted({(t[0], t[1]) for t in trades}):
    rr = [t for t in trades if t[0] == uni and t[1] == name]
    for ex in ("1R", "2R", "3R", "close"):
        a = st([t for t in rr if t[3] < cut], ex, uni); b = st([t for t in rr if t[3] >= cut], ex, uni)
        if not (a and b): continue
        tot += 1; ok = a[1] > 0 and b[1] > 0; both += ok
        print("%-6s %-38s %-5s | %s | %s%s" % (uni, name, ex, a[0], b[0], "  < both +" if ok else ""))
print("\ncombos %d, positive in both halves %d" % (tot, both))
