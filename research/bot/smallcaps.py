"""Round 2 ideas C1 to C4 on small-cap stocks (rules and reasons in PROTOCOL.md). Bars start at 4:00, so minute O4 is 9:30.
Each idea gets one day's stocks as [dict(s, pc, A, ...)] and returns that day's trades, like stocks.py. If setups is a list, every stock that
qualified is added to it as (stock, first minute, last minute), whether or not it went on to trigger: random entries draw from those."""
import itertools
import numpy as np
import lab
from stocks import O4, BORROW, SMALL, SMALL_STOP, account, ride, trade

GRID = dict(c1=list(itertools.product(("12:00", "1:00"), (0.80, 0.90), ("2R", "close"))),
            c2=list(itertools.product((1.2, 1.4), ("first 5", "yesterday"), ("2R", "close"))),
            c3=list(itertools.product((0.25, 0.40), ("early", "midday"), ("2R", "close"))),
            c4=list(itertools.product((1.5, 2.0), ("any", "gap up"), ("2R", "close"))),
            n1=list(itertools.product((1.2, 1.4), (0.05, 0.10), (1.5, 3.0))),
            n2=list(itertools.product((0.05, 0.10), ("1.5R", "half", "3R"))))
STOCKS = dict(n1="c2", n2="c4")                                                      # an idea that trades another one's list of stocks
MIN_PRICE, MAX_SHARE = 2.0, 0.4


def cost(e, c=1.0): return 2 * c * max(SMALL, 0.01 / e)                     # in and out, as a fraction of price


def enter(x, k, side, e, stop, near, far, exit_, flat, c):
    """One trade with its stop kept between near and far away from the price."""
    if not (e >= MIN_PRICE and np.isfinite(stop)): return None               # no prints in the look-back means no stop, so no trade
    d = min(max(side * (e - stop) / e, near), far); stop = e * (1 - side * d); tg = 2 * d if exit_ == "2R" else None
    xx, px, st = ride(x["A"], k, side, e, stop, O4 + flat, e * (1 + side * tg) if tg else None, SMALL_STOP * c)
    t = trade(x["s"], k, side, e, stop, xx, px, st, min(lab.RISK / d, MAX_SHARE), cost(e, c) + (BORROW if side < 0 else 0))
    return dict(t, tg=tg)


def note(setups, x, w0, w1):
    if setups is not None: setups.append((x["s"], w0, w1))


def first(hit, k0):
    i = np.nonzero(hit)[0]; return k0 + int(i[0]) if len(i) else None


def c1(day, v, flat, c=1.0, setups=None):
    """Afternoon breakout: up 30%+, near the high at noon or 1:00, buy the break of the high."""
    start, near, exit_ = v; t0 = O4 + (150 if start == "12:00" else 210); end = O4 + min(330, flat - 25); T = []
    if t0 >= end: return []
    for x in day:
        A = x["A"]; p = A[t0 - 1, 3]; H = np.nanmax(A[:t0, 1])
        if not (p >= 1.3 * x["pc"] and p >= near * H and np.nansum(A[:t0, 3] * A[:t0, 4]) >= 5e6): continue
        note(setups, x, t0, end); trig = H + 0.01; k = first(A[t0:end, 1] >= trig, t0)
        if k is not None: T.append(enter(x, k, 1, max(trig, A[k, 0]), A[k - 60:k, 2].min(), 0.03, 0.15, exit_, flat, c))
    return finish(T, day, 3)


def c2(day, v, flat, c=1.0, setups=None):
    """Day two: yesterday was a big day that closed strong, buy the morning breakout."""
    up, trigger, exit_ = v; T = []; end = O4 + 90
    for x in [x for x in day if x["up"] >= up][:5]:
        A = x["A"]
        if np.isnan(A[O4, 3]): continue
        note(setups, x, O4 + 5, end); trig = max(A[O4:O4 + 5, 1].max(), x["yh"] if trigger == "yesterday" else 0) + 0.01; k = first(A[O4 + 5:end, 1] >= trig, O4 + 5)
        if k is not None: T.append(enter(x, k, 1, max(trig, A[k, 0]), A[O4:k, 2].min(), 0.03, 0.10, exit_, flat, c))
    return finish(T, day, 5)


def c3(day, v, flat, c=1.0, setups=None):
    """Panic bounce: down 25%+ on heavy volume, buy after a 5-minute candle closes above the one before it."""
    drop, when, exit_ = v; a, b = (O4 + 15, O4 + 90) if when == "early" else (O4 + 90, O4 + 270); b = min(b, O4 + flat - 25); T = []
    for x in day:
        A = x["A"]; w0 = None
        if np.isnan(A[O4, 3]): continue
        cv, cd = np.cumsum(np.nan_to_num(A[:, 4])), np.cumsum(np.nan_to_num(A[:, 3] * A[:, 4]))
        for k in range(a, b, 5):                                            # k: the minute after a 5-minute candle closes
            p = A[k - 1, 3]
            if not (p <= (1 - drop) * x["pc"] and cv[k - 1] >= 1e6 and cd[k - 1] >= 2e6): continue
            if w0 is None: w0 = k; note(setups, x, k, b)
            if A[k - 5:k, 4].sum() > 0 and p > A[k - 10:k - 5, 1].max():
                T.append(enter(x, k, 1, A[k, 0], A[O4:k, 2].min(), 0.03, 0.10, exit_, flat, c)); break
    return finish(T, day, 3)


def c4(day, v, flat, c=1.0, setups=None):
    """First red day: a multi-day runner breaks under yesterday's close, short it."""
    run, opens, exit_ = v; T = []; end = O4 + 120
    for x in [x for x in day if x["run"] >= run][:5]:
        A = x["A"]
        if np.isnan(A[O4, 3]) or (opens == "gap up" and not A[O4, 0] > x["pc"]): continue
        note(setups, x, O4 + 5, end); trig = min(x["pc"], A[O4:O4 + 5, 2].min()) - 0.01; k = first(A[O4 + 5:end, 2] <= trig, O4 + 5)
        if k is not None: T.append(enter(x, k, -1, min(trig, A[k, 0]), A[O4:k, 1].max(), 0.05, 0.20, exit_, flat, c))
    return finish(T, day, 5)


def finish(T, day, most):
    T = sorted((t for t in T if t), key=lambda t: t["k"])[:most]; return account(T, {x["s"]: x["A"] for x in day}) if T else []


def n1(day, v, flat, c=1.0, setups=None):
    """The night plan (round 5): every line is known the evening before. Buy a cent over yesterday's high, at most 2% over it, with a fixed stop and target."""
    up, far, times = v; T = []; end = O4 + 90
    for x in [x for x in day if x["up"] >= up][:3]:
        t = night(x, far, times, flat - 5, c)
        if not np.isnan(x["A"][O4, 3]) and x["A"][O4, 0] <= CHASE * (x["yh"] + 0.01): note(setups, x, O4, end)
        if t: T.append(t)
    return finish(T, day, 3)


CHASE = 1.02
def night(x, far, times, flat, c=1.0, drawn=False):
    """One stock's night plan on one day, or None if it never triggered. The stop and target are measured from the price paid; drawn: from the buy line, as they're drawn on the chart the evening before."""
    A = x["A"]; line = x["yh"] + 0.01; most = CHASE * line
    if np.isnan(A[O4, 3]) or A[O4, 0] > most: return None                    # it opened too far over the line
    k = first(A[O4:O4 + 90, 1] >= line, O4)
    if k is None: return None
    e = max(line, A[k, 0])
    if e > most:                                                             # it jumped over the line: the order waits at the limit
        k = first(A[k:O4 + 90, 2] <= most, k); e = most
        if k is None: return None
    if e < MIN_PRICE and not drawn: return None
    b = line if drawn else e; stop = b * (1 - far); goal = b * (1 + times * far); xx, px, st = ride(A, k, 1, e, stop, O4 + flat, goal, SMALL_STOP * c)
    return dict(trade(x["s"], k, 1, e, stop, xx, px, st, min(lab.RISK / far, MAX_SHARE), cost(e, c)), tg=goal / e - 1)


def n2(day, v, flat, c=1.0, setups=None):
    """His evening plan (round 8): wait until the price is over yesterday's high, then buy the dip back to that line while it's over VWAP."""
    far, exit_ = v; T = []; end = O4 + 90
    for x in day[:3]:
        t = dip(x, far, exit_, flat - 5, c); note(setups, x, O4, end)
        if t: T.append(t)
    return finish(T, day, 3)


def dip(x, far, exit_, flat, c=1.0, near=None, goal=None):
    """One stock's break and dip on one day, or None. The order to buy waits at the line from the minute after the break, and counts as filled only when a later minute trades a cent under it. near, goal: prices drawn the evening before, at any price a share."""
    A = x["A"]; line = x["yh"] + 0.01; end = O4 + 90
    if np.isnan(A[O4, 3]) or (goal is None and line < MIN_PRICE): return None
    b = first(A[O4:end, 1] >= line, O4)
    if b is None: return None
    v = np.nan_to_num(A[:end, 4]); vw = np.cumsum(np.nan_to_num(A[:end, 1:4].mean(1)) * v) / np.maximum(np.cumsum(v), 1e-9)
    k = first((A[b + 1:end, 2] <= line - 0.01) & (vw[b:end - 1] <= line), b + 1)
    if k is None: return None
    e = min(line, A[k, 0]); stop = line * (1 - far); near, goal = near or line * (1 + 1.5 * far), goal or line * (1 + 3 * far); slip = SMALL_STOP * c; w = min(lab.RISK / far, MAX_SHARE); fee = cost(e, c)
    if e <= stop: return dict(trade(x["s"], k, 1, e, stop, k, e * (1 - slip), True, w, fee), tg=near / e - 1)
    if exit_ != "half": g = near if exit_ == "1.5R" else goal; xx, px, st = ride(A, k, 1, e, stop, O4 + flat, g, slip); return dict(trade(x["s"], k, 1, e, stop, xx, px, st, w, fee), tg=g / e - 1)
    x1, p1, st = ride(A, k, 1, e, stop, O4 + flat, near, slip); x2, p2 = x1, p1
    if not st and x1 < O4 + flat: x2, p2, _ = ride(A, x1, 1, e, e, O4 + flat, goal, slip)       # half is sold, and the stop on the rest goes up to the price paid (a minute that trades at both counts as stopped)
    return dict(trade(x["s"], k, 1, e, stop, x2, (p1 + p2) / 2, st, w, fee), tg=near / e - 1, parts=(p1, p2))


FN = dict(c1=c1, c2=c2, c3=c3, c4=c4, n1=n1, n2=n2)
