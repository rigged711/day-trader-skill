"""Round 3, K5 and K6: the waiting bid. Buys flushes with limit orders that are already there, instead of paying the spread to chase the bounce (rules and reasons in PROTOCOL.md)."""
import itertools
import numpy as np
import flush as FL, lab
from stocks import SMALL_STOP

DEPTHS, BACKS = (1.5, 2.5), (0.5, 1.0); GRID = list(itertools.product(DEPTHS, ("any", "trend"), BACKS)); FIRST, LAST, HOLD, MIN_DEPTH, OUTS = FL.OPEN_AT, 660, 10, 0.01, 2


def orders(day, k, trend):
    """The bid for each stock and minute (NaN: none), and the last close it hangs from. Everything here is known when the minute starts."""
    r = np.cumsum(np.nan_to_num(day.h - day.l), 1); avg = (r - np.concatenate([np.zeros((day.n, 10)), r[:, :-10]], 1)) / 10; C = FL.last(day.c)
    with np.errstate(all="ignore"): L = np.floor((C - k * FL.last(avg)) * 100 + 1e-6) / 100; ok = (day.trend if trend == "trend" else day.q) & (L > 0) & ((C - L) / C >= MIN_DEPTH)
    ok[:, :FIRST] = ok[:, LAST:] = False; return np.where(ok, L, np.nan), C


def fills(day, L): return (day.v > 0) & (day.l <= L - 0.01 + FL.EPS)


def outcome(A, t, e, stop, target, flat, hf, c=1.0, waited=True):
    """(price got after costs, minute, why). A: that stock's candles. waited=False: a market buy at the open, so the target counts from the first minute on."""
    end = min(t + HOLD, flat)
    while end < flat and not A[end, 4] > 0: end += 1                              # halted: out at the first price after it
    for m in range(t, end):
        if A[m, 2] <= stop + FL.EPS: return (stop if m == t else min(stop, A[m, 0])) * (1 - SMALL_STOP * c - hf * c), m, "stop"
        if (m > t or not waited) and A[m, 1] >= target + 0.01 - FL.EPS: return target, m, "target"
    return A[end, 0] * (1 - hf * c), end, "time"


def one(day, i, t, e, D, back, flat, hf):
    """One bid that was hit at price e, D dollars under the last close, sold `back` of the way up: the whole trade, at normal (r) and double costs (r2)."""
    A = day.A[i]; stop, target = e - D, np.ceil((e + back * D) * 100 - 1e-6) / 100; w = min(lab.RISK / (D / e), FL.MAX_SHARE); px, x, why = outcome(A, t, e, stop, target, flat, hf); p2 = outcome(A, t, e, stop, target, flat, hf, 2.0)[0]; slip = dict(stop=SMALL_STOP + hf, time=hf, target=0.0)[why]
    return dict(day=day.d, s=day.names[i], i=int(i), k=int(t), x=int(x), side=1, e=e, px=float(px), stop=stop, dist=D / e, up=target / e - 1, w=w, cost=0.0, r=w * (px / e - 1), r2=w * (p2 / e - 1), stopped=why == "stop", why=why, hf=hf, lost=px * slip / (1 - slip) / e)


def trades(day, version, flat, half):
    """One day of one version. half(i, t): half the spread."""
    k, trend, back = version; out = []
    if not day.n: return out
    L, C = orders(day, k, trend); F = fills(day, L)
    for i in np.nonzero(F.any(1))[0]:
        free, outs = -1, 0
        for t in np.nonzero(F[i])[0]:
            if t <= free or t >= flat - 1 or outs >= OUTS: continue
            g = one(day, i, t, float(L[i, t]), float(C[i, t]) - float(L[i, t]), back, flat, float(half(i, t))); free, outs = g["x"], outs + g["stopped"]; out.append(g)
    return out


def placed(rows, need):
    """K6: the bids that really go out. Each minute the best scores come first, as long as the account has the money for them; one trade a stock at a time, and two stop-outs drop the stock for the day.
    rows: (minute, stock, score, share of the account, minute it's sold or None when nobody hits it, stopped). Returns which rows became trades."""
    by, out, held, outs = {}, [], {}, {}
    for n, r in enumerate(rows):
        if r[2] > need: by.setdefault(r[0], []).append(n)
    for t in sorted(by):
        held = {i: h for i, h in held.items() if h[0] >= t}; money = 1.0 - sum(h[1] for h in held.values())
        for n in sorted(by[t], key=lambda n: -rows[n][2]):
            _, i, _, w, x, stopped = rows[n]
            if i in held or outs.get(i, 0) >= OUTS or w > money + 1e-9: continue
            money -= w
            if x is not None: out.append(n); held[i] = (x, w); outs[i] = outs.get(i, 0) + bool(stopped)
    return out
