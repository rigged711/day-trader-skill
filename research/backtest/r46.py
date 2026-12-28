"""Round 46: Momentum's rules from the 16 transcribed videos, as testable strategies on the morning's gappers.
Every setup is known before the buy. Window 9:30-10:30 ET, first setup per stock and strategy.
Common rules (his 5 boxes, where testable): price above VWAP, 9 EMA above the 20 EMA, prior close $1-20.
  BRK  "No break, no trade": a level (pre-market high; or the 9:30-9:34 opening-range high) is broken by a candle
       that CLOSES above it. Then wait for a pullback candle whose low comes back to the level or the 9 EMA and
       shows a wick off the low (close in the top half of the candle) and closes above the level ("confirmation").
       Buy the break of that candle's high (+1c) within 3 candles. Stop: that candle's low -1c (or the level -1c).
  VW   VWAP reclaim at the open: under VWAP at 9:30, a candle closes above VWAP with 9 > 20, then the same
       confirmation pullback (to VWAP or the 9 EMA), same entry and stop.
  APLUS the current A+ (flush under the 9 EMA, reclaim), for the daily-range and wick filters.
Features: room to the nearest past daily high above the buy (his "range on the daily chart", in R; clear sky if
none in the last 250 sessions), the confirmation wick, VWAP distance, gap.
Exits: 1R, 1.5R, 2R; daily-range target (sell at the past daily high if 1R or more away, else 1.5R); and his
trims: half at 1.5R, stop to breakeven, rest trails the prior candle's low (out by 15:25).
Costs 0.3% a side. Writes r46.pkl."""
import json, os, glob, pickle, itertools, warnings, bisect
import numpy as np
warnings.simplefilter("ignore")
exec(open("r31.py").read().split("T = []")[0])
DH = {}
for f in ("alp/daily_old.json", "alp/daily.json"):
    for s, R in json.load(open(f)).items():
        for r in R: DH.setdefault(s, {})[r[0]] = r[2]
DHS = {s: sorted(v.items()) for s, v in DH.items()}
def past_highs(s, d):
    R = DHS.get(s, []); i = bisect.bisect_left(R, (d,))
    return [h for _, h in R[max(0, i - 250):i]]
def room_R(highs, e, st):
    up = [h for h in highs if h > e * 1.005]
    return (min(up) - e) / (e - st) if up else 99.0
COST = 0.003
def ex_fixed(A, k, e, st, tg, tmax=685):
    for m in range(k, tmax + 1):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if l <= st: return (min(st, o) if m > k else st) / e - 1
        if m > k and h >= e + tg * (e - st): return max(e + tg * (e - st), o) / e - 1
    m = tmax
    while m > k and np.isnan(A[m, 3]): m -= 1
    return A[m, 3] / e - 1
def ex_level(A, k, e, st, lev, tmax=685):
    for m in range(k, tmax + 1):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if l <= st: return (min(st, o) if m > k else st) / e - 1
        if m > k and h >= lev: return max(lev, o) / e - 1
    m = tmax
    while m > k and np.isnan(A[m, 3]): m -= 1
    return A[m, 3] / e - 1
def ex_trim(A, k, e, st, tmax=685):
    r = e - st; t1 = e + 1.5 * r; half = None; s = st
    for m in range(k, tmax + 1):
        o, h, l, c, v = A[m]
        if np.isnan(o): continue
        if half is None:
            if l <= s: return (min(s, o) if m > k else s) / e - 1
            if m > k and h >= t1:
                half = max(t1, o); s = e
                continue
        else:
            if l <= s: return 0.5 * (half / e - 1) + 0.5 * (min(s, o) / e - 1)
            pl = A[m, 2]
            if not np.isnan(pl): s = max(s, pl - 0.01)
    m = tmax
    while m > k and np.isnan(A[m, 3]): m -= 1
    last = A[m, 3] / e - 1
    return last if half is None else 0.5 * (half / e - 1) + 0.5 * last
def confirm_entry(A, j0, t1, lvl_of, e9, vw, e20):
    """From candle j0 on: first pullback candle whose low touches the level or the 9 EMA (within 0.5%), closes above
    the level, top-half close (wick off the low), with price above VWAP and 9 > 20. Buy its high + 1c within 3 candles."""
    o, h, l, c = A[:, 0], A[:, 1], A[:, 2], A[:, 3]
    for j in range(j0, t1):
        if np.isnan(l[j]) or np.isnan(l[j - 1]): continue
        L = lvl_of(j); sup = max(L, e9[j])
        if not (l[j] <= sup * 1.005 and l[j] < l[j - 1] and c[j] > L and c[j] > vw[j] and e9[j] > e20[j]): continue
        rng = h[j] - l[j]
        if rng <= 0 or (c[j] - l[j]) / rng < 0.5: continue
        trig = h[j] + 0.01
        for k in range(j + 1, min(j + 4, 686)):
            if np.isnan(h[k]): continue
            if l[k] < l[j] and h[k] < trig: break              # both in one candle = filled, then stopped
            if h[k] >= trig:
                e = max(o[k], trig); return j, k, float(e), float(l[j] - 0.01), float(L - 0.01), float((c[j] - l[j]) / rng)
        # no fill: keep looking for the next pullback
    return None
T = []
for d in days:
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    for s, b in M.items():
        pc, rpc = PC.get((s, d)), RAWPC.get((s, d))
        if not pc or not rpc or not (1 <= rpc < 20): continue
        A = ff(grid(b, d)); h = A[:, 1]
        if not np.nanmax(h[O - 150:O + 60]) >= 1.3 * pc: continue
        o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
        tp = np.nan_to_num((h + l + c) / 3); vw = np.cumsum(tp * v) / np.maximum(cv, 1)
        hn = np.nan_to_num(h, nan=0.0); highs = None
        if cv[O - 1] < 2e5: continue
        pmh = hn[:O].max(); orh = hn[O:O + 5].max()
        def rec(kind, j, k, e, st, lst, wick):
            global highs
            if highs is None: highs = past_highs(s, d)
            if c[j] < 1.3 * pc: return
            for stn, S in (("candle", st), ("level", lst)):
                risk = (e - S) / e
                if not (0 < risk <= 0.10): continue
                rr = room_R(highs, e, S); lev = e + rr * (e - S) if rr < 99 else None
                row = dict(d=d, sym=s, kind=kind, stop=stn, k=k, gap=float(c[j] / pc), risk=risk, vw=float(e / vw[k - 1]),
                           room=rr, wick=wick, ext9=float(e / e9[k - 1] - 1), mins=k - O)
                for tg in (1.0, 1.5, 2.0): row["R%.1f" % tg] = (ex_fixed(A, k, e, S, tg) - 2 * COST) / risk
                row["Rrange"] = ((ex_level(A, k, e, S, lev) if (lev and rr >= 1.0) else ex_fixed(A, k, e, S, 1.5)) - 2 * COST) / risk
                row["Rtrim"] = (ex_trim(A, k, e, S) - 2 * COST) / risk
                T.append(row)
        # BRK on the pre-market high and on the opening-range high
        for kind, L, j0 in (("BRK-pmh", pmh, O), ("BRK-orh", orh, O + 5)):
            if L <= 0: continue
            jb = None
            for j in range(j0, O + 60):
                if not np.isnan(c[j]) and c[j] > L and c[j] > vw[j] and e9[j] > e20[j]: jb = j; break
            if jb is None: continue
            r = confirm_entry(A, jb + 1, O + 60, lambda j, L=L: L, e9, vw, e20)
            if r: rec(kind, *r)
        # VW: under VWAP at 9:30, then closes above it
        if c[O - 1] < vw[O - 1]:
            jb = None
            for j in range(O, O + 60):
                if not np.isnan(c[j]) and c[j] > vw[j] and e9[j] > e20[j]: jb = j; break
            if jb is not None:
                r = confirm_entry(A, jb + 1, O + 60, lambda j: vw[j - 1], e9, vw, e20)
                if r: rec("VW", *r)
        # APLUS (current rules) with its features
        prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
        with np.errstate(invalid="ignore"):
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        for (j, k, e, st) in seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, O, O + 60, 1, 1.3, c):
            rng = h[j] - l[j]; wk = float((c[j] - l[j]) / rng) if rng > 0 else 0.0
            rec("APLUS", j, k, e, st, st, wk)
pickle.dump(T, open("r46.pkl", "wb")); print("rows", len(T))
