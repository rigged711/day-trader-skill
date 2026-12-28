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
            c4=list(itertools.product((1.5, 2.0), ("any", "gap up"), ("2R", "close"))))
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


FN = dict(c1=c1, c2=c2, c3=c3, c4=c4)
