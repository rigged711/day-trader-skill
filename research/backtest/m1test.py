"""Momentum-style small-cap day trading on 1-minute bars with real pre-market volume (Alpaca SIP, Jan 2024 - Dec 2026).
Stock-days: open >= 10% above the prior close, prior close $1-20.
Entries (each with its own structural stop), computed once per stock-day:
  pmh      buy-stop above the pre-market high, 9:30-10:00
  orb5     buy-stop above the first 5-minute high, 9:35-10:30
  micro    first pullback after a new high of day: break of the red candle's high, 9:31-10:30
  vwap     lose VWAP, then a green 1-min close back above it: buy next minute open, 9:35-11:00
  pre      pre-market: break of the running pre-market high between 8:00 and 9:25
Exits: 2R, 3R, trail (close under the prior 3 minutes' low), half at 2R then trail, 30 minutes, 15:55 (pre: also the 9:31 open).
Filters known at entry: gap, pre-market dollar volume, pre-market volume vs average daily volume, shares outstanding (SEC).
Pick on 2024-2025 (DEV); 2026 is the holdout, read once. Costs 0.3% a side, 0.6% in the pre-market."""
import json, os, glob, datetime, collections, itertools, math, bisect, sys
import numpy as np
C = 0.003; CP = 0.006
ss = open("screener.py").read(); D = None
exec(ss[ss.index("tk = json.load"):ss.index("rows = []")])
daily = json.load(open("alp/daily.json"))
def et_off(d):
    y = int(d[:4]); dt = datetime.date.fromisoformat(d)
    m3 = datetime.date(y, 3, 1); s2 = m3 + datetime.timedelta(days=(6 - m3.weekday()) % 7 + 7)
    n1 = datetime.date(y, 11, 1); s1 = n1 + datetime.timedelta(days=(6 - n1.weekday()) % 7)
    return 4 if s2 <= dt < s1 else 5
O = 330   # minute index 0 = 4:00 ET; 330 = 9:30; 720 = 16:00
def grid(rows, d):
    off = et_off(d); A = np.full((720, 5), np.nan, np.float32)
    for t, o, h, l, c, v in rows:
        k = (int(t[:2]) - off) * 60 + int(t[3:5]) - 240
        if 0 <= k < 720: A[k] = (o, h, l, c, v)
    return A
def ff(A):  # forward-fill prices, volume 0 where nothing traded
    last = np.nan
    for k in range(720):
        if np.isnan(A[k, 3]):
            if not np.isnan(last): A[k] = (last, last, last, last, 0)
        else: last = A[k, 3]
    return A
def manage(A, k, e, stop, exits, pre=False):
    """returns {exit: gross return} for entry at minute k (inside bar k) at price e"""
    if not (e > 0) or np.isnan(e): return None
    if stop >= e * 0.99: stop = e * 0.99
    if stop < e * 0.85: stop = e * 0.85
    risk = e - stop; out = {}
    for ex in exits:
        st = stop; half = None; tgt = {"2R": e + 2 * risk, "3R": e + 3 * risk}.get(ex)
        end = 685 if ex != "9:31 open" else 331
        if ex == "30 min": end = min(685, k + 30)
        r = None
        for m in range(k + 1, end + 1):
            o, h, l, c, v = A[m]
            if np.isnan(c): continue
            if l <= st:
                x = min(st, o) / e - 1; r = x if half is None else 0.5 * half + 0.5 * x; break
            if tgt and h >= tgt: r = max(tgt, o) / e - 1; break
            if ex == "half 2R + trail" and half is None and h >= e + 2 * risk: half = 2 * risk / e; st = max(st, e)
            if ex in ("trail", "half 2R + trail") and m - k >= 3: st = max(st, np.nanmin(A[m - 3:m, 2]))
        if r is None:
            x = (A[end, 0] if ex == "9:31 open" else A[end, 3]) / e - 1
            r = x if half is None else 0.5 * half + 0.5 * x
        out[ex] = float(r)
    return out
EX = ("2R", "3R", "trail", "half 2R + trail", "30 min", "close")
def entries(A, pc):
    res = {}; pm = A[:O]; pmh = np.nanmax(pm[:, 1]) if np.any(~np.isnan(pm[:, 1])) else np.nan
    pv = np.nancumsum(np.nan_to_num(A[:, 3]) * A[:, 4]); vv = np.nancumsum(A[:, 4])
    # pmh: buy-stop above the pre-market high, 9:30-10:00, stop at the low of the last 5 minutes
    if pmh == pmh and A[O, 0] < pmh:
        for k in range(O, O + 30):
            if A[k, 1] > pmh:
                res["pmh"] = (k, max(A[k, 0], pmh), np.nanmin(A[max(O, k - 5):k + 1, 2])); break
    # orb5
    h5 = np.nanmax(A[O:O + 5, 1]); l5 = np.nanmin(A[O:O + 5, 2])
    for k in range(O + 5, O + 60):
        if A[k, 1] > h5: res["orb5"] = (k, max(A[k, 0], h5), l5); break
    # micro pullback
    hod = A[O, 1]; red = None
    for k in range(O + 1, O + 60):
        o, h, l, c, v = A[k]
        if red is not None and h > red[0]: res["micro"] = (k, max(o, red[0]), red[1]); break
        if h > hod: hod = h; red = None
        elif c < o and hod > A[O, 0]: red = (h, l if red is None else min(l, red[1]))
    # vwap reclaim
    vw = pv / np.maximum(vv, 1); lost = False
    for k in range(O + 5, O + 90):
        c = A[k, 3]; vwk = (pv[k] - pv[O - 1]) / max(vv[k] - vv[O - 1], 1)   # session VWAP from 9:30
        if c < vwk: lost = True
        elif lost and c > vwk and c > A[k, 0]:
            res["vwap"] = (k + 1, A[k + 1, 0], np.nanmin(A[max(O, k - 10):k + 1, 2])); break
    # pre-market: break of the running pre-market high, 8:00-9:25
    runh = np.nanmax(A[:240, 1]) if np.any(~np.isnan(A[:240, 1])) else np.nan
    for k in range(240, 325):
        h = A[k, 1]
        if np.isnan(h): continue
        if runh == runh and h > runh and A[k, 4] > 0:
            res["pre"] = (k, max(A[k, 0], runh), np.nanmin(A[max(0, k - 10):k + 1, 2]), pv[k]); break
        runh = h if runh != runh else max(runh, h)
    return res
rows = []
for f in sorted(glob.glob("alp/m1/*.json")):
    d = os.path.basename(f)[:-5]
    if d < "2024-01-02": continue
    M = json.load(open(f))
    for s, b in M.items():
        R = daily.get(s)
        if not R: continue
        ds = [r[0] for r in R]
        if d not in ds: continue
        i = ds.index(d)
        if i < 21: continue
        pc = R[i - 1][4]; op = R[i][1]
        if not (1 <= pc < 20) or op < pc * 1.10: continue
        A = ff(grid(b, d))
        if np.isnan(A[O, 0]) or np.isnan(A[685, 3]): continue
        avgv = np.mean([r[5] for r in R[i - 21:i - 1]])
        pmv = float(np.nansum(A[:O - 2, 4])); pmdv = float(np.nansum(np.nan_to_num(A[:O - 2, 3]) * A[:O - 2, 4]))
        sh = shares_on(s, d)
        en = entries(A, pc); out = {}
        for name, t in en.items():
            r = manage(A, t[0], t[1], t[2], EX + (("9:31 open",) if name == "pre" else ()))
            if r: out[name] = r
        rows.append(dict(s=s, d=d, gap=op / pc - 1, pmdv=pmdv, pmrv=pmv / avgv if avgv else 0, sh=sh or 9e9, price=pc,
                         pre_dv=float(en["pre"][3]) if "pre" in en else 0, R=out))
print("stock-days:", len(rows), "days:", len({r["d"] for r in rows}))
json.dump(rows, open("m1rows.json", "w"))
