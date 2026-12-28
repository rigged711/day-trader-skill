"""Round 3, K5: the waiting bid. Buys flushes with limit orders that are already there, instead of paying the spread to chase the bounce (rules and reasons in PROTOCOL.md)."""
import itertools
import numpy as np
import flush as FL, lab
from stocks import SMALL_STOP

GRID = list(itertools.product((1.5, 2.5), ("any", "trend"), (0.5, 1.0))); FIRST, LAST, HOLD, MIN_DEPTH, OUTS = 240, 660, 10, 0.01, 2


def orders(day, k, trend):
    """The bid for each stock and minute (NaN: none), and the last close it hangs from. Everything here is known when the minute starts."""
    r = np.cumsum(np.nan_to_num(day.h - day.l), 1); avg = (r - np.concatenate([np.zeros((day.n, 10)), r[:, :-10]], 1)) / 10; C = FL.last(day.c)
    with np.errstate(all="ignore"): L = np.floor((C - k * FL.last(avg)) * 100 + 1e-6) / 100; ok = (day.trend if trend == "trend" else day.q) & (L > 0) & ((C - L) / C >= MIN_DEPTH)
    ok[:, :FIRST] = ok[:, LAST:] = False; return np.where(ok, L, np.nan), C


def fills(day, L): return (day.v > 0) & (day.l <= L - 0.01 + FL.EPS)


def outcome(A, t, e, stop, target, flat, hf, c=1.0, waited=True):
    """(price got after costs, minute, why). A: that stock's candles. waited=False: a market buy at the open, so the target counts from the first minute on."""
    end = min(t + HOLD, flat)
    for m in range(t, end):
        if A[m, 2] <= stop + FL.EPS: return (stop if m == t else min(stop, A[m, 0])) * (1 - SMALL_STOP * c - hf * c), m, "stop"
        if (m > t or not waited) and A[m, 1] >= target + 0.01 - FL.EPS: return target, m, "target"
    return A[end, 0] * (1 - hf * c), end, "time"


def trades(day, version, flat, half):
    """One day of one version: [trade] with r (normal costs) and r2 (double). half(i, t): half the spread."""
    k, trend, back = version; out = []
    if not day.n: return out
    L, C = orders(day, k, trend); F = fills(day, L)
    for i in np.nonzero(F.any(1))[0]:
        free, outs = -1, 0
        for t in np.nonzero(F[i])[0]:
            if t <= free or t >= flat - 1 or outs >= OUTS: continue
            e = float(L[i, t]); D = float(C[i, t]) - e; stop, target = e - D, np.ceil((e + back * D) * 100 - 1e-6) / 100; hf = float(half(i, t)); w = min(lab.RISK / (D / e), FL.MAX_SHARE); px, x, why = outcome(day.A[i], t, e, stop, target, flat, hf); p2 = outcome(day.A[i], t, e, stop, target, flat, hf, 2.0)[0]; slip = dict(stop=SMALL_STOP + hf, time=hf, target=0.0)[why]
            free, outs = x, outs + (why == "stop"); out.append(dict(day=day.d, s=day.names[i], i=int(i), k=int(t), x=int(x), side=1, e=e, px=float(px), stop=stop, dist=D / e, up=target / e - 1, w=w, cost=0.0, r=w * (px / e - 1), r2=w * (p2 / e - 1), stopped=why == "stop", why=why, hf=hf, lost=px * slip / (1 - slip) / e))
    return out
