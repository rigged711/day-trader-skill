"""Ideas S2 to S5 on single stocks (rules and reasons in PROTOCOL.md). Each function returns trades for one day as dicts with
k, x (entry and exit minute), side, e, px, w (position as a fraction of equity) and r (return on equity after costs)."""
import functools, itertools, os, pickle
import numpy as np
import lab, market_calendar as cal

GRID2 = list(itertools.product((5, 10, 20), ("10% ATR", "25% ATR", "candle"), ("both", "long")))
GRID3 = list(itertools.product((1.4, 1.6, 2.0), (3.0, 5.0), ("2R", "close")))
GRID4 = list(itertools.product((1.3, 1.6), (1.10, 0.0), (1.5, 2.0)))
GRID5 = list(itertools.product((5, 10), (0.02, 0.04), ("both", "long")))
SMALL, SMALL_STOP, BORROW = 0.003, 0.01, 0.03
O4 = 330                                                       # 9:30 in bars that start at 4:00


def big_cost(px, c=1.0): return c * (0.005 + max(0.01, 0.0005 * px)) / px         # a side, as a fraction of price


def ff(A, start=0):
    """Fill empty minutes with the last close (volume 0)."""
    A = A.astype(float).copy(); ok = ~np.isnan(A[:, 3]); i = np.where(ok, np.arange(len(A)), -1); i = np.maximum.accumulate(i); m = ~ok & (i >= 0)
    A[m] = np.stack([A[i[m], 3]] * 4 + [np.zeros(m.sum())], 1); return A


def ride(A, k, side, e, stop, flat, target=None, slip=0.0):
    """Follow a trade from its entry bar. Stop first in every bar, target only from the bar after the entry. Returns (exit bar, price, stopped)."""
    o, h, l = A[k:flat, 0], A[k:flat, 1], A[k:flat, 2]
    hit = (l <= stop) if side > 0 else (h >= stop); i = int(np.argmax(hit)) if hit.any() else None
    j = None
    if target is not None and len(o) > 1:
        t = (h[1:] >= target) if side > 0 else (l[1:] <= target); j = int(np.argmax(t)) + 1 if t.any() else None
    if i is not None and (j is None or i <= j):
        px = stop if i == 0 else (min(stop, o[i]) if side > 0 else max(stop, o[i])); return k + i, px * (1 - side * slip), True
    if j is not None: return k + j, (max(target, o[j]) if side > 0 else min(target, o[j])), False
    return flat, A[flat, 0], False


def account(trades, bars=None):
    """The day rules: at most 1x equity in use, and nothing new (and everything closed) once the day is down 2%."""
    out = []
    for t in sorted(trades, key=lambda t: t["k"]):
        used = sum(u["w"] for u in out if u["x"] > t["k"]); w = min(t["w"], 1.0 - used)
        if w <= 0.01: continue
        t = dict(t, r=t["r"] * w / t["w"], w=w); out.append(t)
    if not out: return out
    ev = sorted({t["x"] for t in out} | {t["k"] for t in out})
    if bars is None:                                                      # quick trades: use closed results
        done = 0.0; keep = []
        for t in out:
            done = sum(u["r"] for u in keep if u["x"] <= t["k"])
            if done > -lab.DAY_STOP: keep.append(t)
        return keep
    n = max(len(b) for b in bars.values()); path = np.zeros(n)            # marked to each bar's worst price
    for t in out:
        A = bars[t["s"]]; worst = A[t["k"]:t["x"], 2 if t["side"] > 0 else 1]
        path[t["k"]:t["x"]] += t["w"] * (t["side"] * (worst / t["e"] - 1) - t["cost"]); path[t["x"]:] += t["r"]
    hit = np.nonzero(path <= -lab.DAY_STOP)[0]
    if not len(hit): return out
    m = int(hit[0]) + 1; res = []
    for t in out:
        if t["k"] >= m: continue
        if t["x"] > m: px = bars[t["s"]][m, 0]; t = dict(t, x=m, px=px, r=t["w"] * (t["side"] * (px / t["e"] - 1) - t["cost"]), why="daily loss limit")
        res.append(t)
    return res


def trade(s, k, side, e, stop, x, px, stopped, w, cost, why=""):
    return dict(s=s, k=k, x=x, side=side, e=float(e), px=float(px), stop=float(stop), w=float(w), cost=float(cost), r=float(w * (side * (px / e - 1) - cost)), stopped=bool(stopped), why=why)


# ---- S2: opening-range breakout on stocks in play (bars start at 9:30)
def s2(picks, bars, version, flat, c=1.0, lenient=False):
    N, stop_kind, sides = version; T = []
    for p in picks[:N]:                                                      # already ranked by relative volume
        s, o, h, l, cl, atr = p["s"], p["o"], p["h"], p["l"], p["c"], p["atr"]
        side = 1 if cl > o else -1 if cl < o else 0
        if not side or (side < 0 and sides == "long") or s not in bars: continue
        A = bars[s]; trig = h + 0.01 if side > 0 else l - 0.01
        hit = np.nonzero((A[5:flat - 25, 1] >= trig) if side > 0 else (A[5:flat - 25, 2] <= trig))[0]
        if not len(hit): continue
        k = 5 + int(hit[0]); e = max(trig, A[k, 0]) if side > 0 else min(trig, A[k, 0])
        stop = (l - 0.01 if side > 0 else h + 0.01) if stop_kind == "candle" else e - side * atr * float(stop_kind[:2]) / 100
        dist = side * (e - stop) / e
        if not 0 < dist < 0.5: continue
        B = A
        if lenient: B = A.copy(); B[k, 2 if side > 0 else 1] = e            # upper bound: pretend the entry bar can't stop us
        x, px, st = ride(B, k, side, e, stop, flat, None, 0.0005 * c)
        T.append(trade(s, k, side, e, stop, x, px, st, min(lab.RISK / dist, 1.0 / N), 2 * big_cost(e, c)))
    return account(T, bars)


# ---- S3: the 10:00 gap-up short (bars start at 4:00)
def s3_pick(day, version):
    """The one stock this version watches: chosen at 9:59, before knowing if it triggers."""
    gap, minopen, _ = version; best = None
    for s, x in day.items():
        r, A = x["row"], x["ff"]
        if not (r["o"] >= gap * r["pc"] and r["o"] >= minopen) or np.isnan(A[O4, 0]): continue
        pre = A[:O4]; pmh = np.nanmax(pre[:, 1]) if (~np.isnan(pre[:, 1])).any() else A[O4, 0]; dv = np.nansum(np.nan_to_num(pre[:-2, 3]) * np.nan_to_num(pre[:-2, 4]))
        if A[O4 + 29, 3] < pmh and (best is None or dv > best[2]): best = (s, A, dv)
    return best


def s3(day, version, flat, c=1.0):
    exit_ = version[2]; best = s3_pick(day, version)
    if not best: return []
    s, A, _ = best; lo = np.nanmin(A[O4 + 25:O4 + 30, 2]); hit = np.nonzero(A[O4 + 30:O4 + 90, 2] < lo)[0]
    if not len(hit): return []
    k = O4 + 30 + int(hit[0]); e = min(A[k, 0], lo); stop = min(max(np.nanmax(A[O4:k, 1]), e * 1.03), e * 1.25); dist = stop / e - 1
    x, px, st = ride(A, k, -1, e, stop, O4 + flat, e * (1 - 2 * dist) if exit_ == "2R" else None, SMALL_STOP * c)
    return [trade(s, k, -1, e, stop, x, px, st, min(lab.RISK / dist, 1.0), 2 * SMALL * c + BORROW)]


# ---- S4: the A+ long (bars start at 4:00)
def ema(x, n):
    out = np.full(len(x), np.nan); a = 2 / (n + 1); v = np.nan
    for i, xi in enumerate(x):
        if not np.isnan(xi): v = xi if np.isnan(v) else v + a * (xi - v)
        out[i] = v
    return out


def s4_setups(A, pc):
    """Every flush candle 9:30-10:29 with everything known at its close: (j, trigger, stop, VWAP)."""
    o, h, l, c, v = A[:, 0], A[:, 1], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4]); e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
    vw = np.cumsum(np.nan_to_num((h + l + c) / 3) * v) / np.maximum(cv, 1); out = []
    for j in range(O4, O4 + 60):
        if np.isnan(c[j - 1]) or np.isnan(e50[j - 1]) or cv[j] < 5e5 or c[j - 1] < 1.3 * pc: continue
        if not (e9[j - 1] > e20[j - 1] > e50[j - 1] and c[j - 1] > e9[j - 1] and l[j] < l[j - 1] and l[j] < e9[j] and l[j] > np.nanmin(l[j - 11:j - 1])): continue
        trig, st = max(l[j - 1], e9[j]) + 0.01, l[j] - 0.01
        if 0 < (trig - st) / trig <= 0.10: out.append((j, trig, st, vw[j]))
    return out


def s4(day, version, flat, c=1.0):
    gap, over, tgt = version; T = []
    for s, x in day.items():
        A, pc = x["ff"], x["row"]["pc"]; nxt = 0
        for j, trig, st, vw in x["aplus"]:
            if j < nxt or trig < gap * pc or trig < over * vw: continue
            k = None
            for m in range(j + 1, j + 4):
                if A[m, 2] <= st and A[m, 1] < trig: break                  # broke down first: cancelled
                if A[m, 1] >= trig: k = m if A[m, 0] <= trig + 0.05 else None; break
            if k is None: continue
            e = max(A[k, 0], trig); dist = (e - st) / e; xx, px, stp = ride(A, k, 1, e, st, O4 + flat, e + tgt * (e - st), SMALL_STOP * c)
            T.append(trade(s, k, 1, e, st, xx, px, stp, min(lab.RISK / dist, 0.4), 2 * SMALL * c)); break
    return account(T)


# ---- S5: large-cap gap reversal (bars start at 9:30)
def s5(gaps, bars, version, flat, c=1.0):
    N, g, sides = version; T = []; slots = N * (2 if sides == "both" else 1)
    lows = [p for p in gaps if p["net"] <= -g][:N]; highs = [p for p in gaps[::-1] if p["net"] >= g][:N] if sides == "both" else []
    for side, P in ((1, lows), (-1, highs)):
        for p in P:
            if p["s"] not in bars or np.isnan(bars[p["s"]][5, 0]): continue
            A = bars[p["s"]]; e = A[5, 0]; stop = e - side * p["atr"]; dist = p["atr"] / e
            if not 0 < dist < 0.5: continue
            x, px, st = ride(A, 5, side, e, stop, flat, None, 0.0005 * c); T.append(trade(p["s"], 5, side, e, stop, x, px, st, min(lab.RISK / dist, 1.0 / slots), 2 * big_cost(e, c)))
    return account(T, bars)
