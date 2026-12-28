"""Round 3, K1: Momentum's flush candle, bought inside the candle on real trade prints (rules and reasons in PROTOCOL.md).
Minutes are counted from 4:00 ET, so 8:00 is 240 and 9:30 is 330. "The last candle" is always the closed one before the current minute."""
import itertools
import numpy as np
import lab
from stocks import ff

GRID = list(itertools.product(("any", "support"), ("all", "leader"), ("2R", "pieces")))
OPEN_AT, NO_NEW, FLAT = 256, 360, 420                       # 8:16 (until 8:15 the candles hold old off-exchange trades that are reported late, see late_reports.py), 10:00, 11:00
UP, SHARES, LOW, HIGH = 1.3, 5e5, 1.0, 20.0                 # up 30%+, 500,000 shares since 4:00, $1 to $20
MAX_STOP, MAX_SHARE, TRIES, NEAR = 0.10, 0.40, 3, 0.02
SKIP = set("CHIMNQRUVW79ZP4LG")                             # sale conditions that don't make the official high and low, or are reported late
EPS = 1e-6                                                  # prices are compared in cents; this absorbs rounding inside the computer


def ema(C, n):
    """EMA of each row of closes, started at the first close."""
    a = 2 / (n + 1); out = np.empty(C.shape); v = np.full(C.shape[0], np.nan)
    for i in range(C.shape[1]):
        x = C[:, i]; v = np.where(np.isnan(v), x, np.where(np.isnan(x), v, v + a * (x - v))); out[:, i] = v
    return out


def last(a):
    """The value one minute earlier."""
    return np.concatenate([np.full((len(a), 1), np.nan), a[:, :-1]], 1)


class Day:
    """Everything the chart showed on one day, for each stock and minute. X: {ticker: dict(row, bars)}. Funds are out, and so are warrants, rights and units (a fifth letter W, R or U)."""
    def __init__(s, d, X, end=720):
        X = {k: x for k, x in X.items() if not (len(k) == 5 and k[-1] in "WRU") and not x["row"]["etf"] and x["row"]["rawpc"] < HIGH and (x["row"]["av14"] > 0) and (~np.isnan(x["bars"][:end, 3])).any()}
        s.d, s.names, s.rows = d, list(X), [x["row"] for x in X.values()]; s.n = len(X)
        if not s.n: return
        s.A = np.round(np.stack([ff(x["bars"][:end]) for x in X.values()]), 4); s.pc = np.array([float(r["pc"]) for r in s.rows])[:, None]
        s.o, s.h, s.l, s.c = (s.A[:, :, i] for i in range(4)); s.v = np.nan_to_num(s.A[:, :, 4]); tp = np.nan_to_num((s.h + s.l + s.c) / 3)
        s.cv = np.cumsum(s.v, 1); s.usd = np.cumsum(tp * s.v, 1); s.vw = s.usd / np.maximum(s.cv, 1); s.e9, s.e20, s.e50 = (ema(s.c, n) for n in (9, 20, 50))
        C = last(s.c); s.q = (C >= UP * s.pc) & (C >= LOW) & (C <= HIGH) & (last(s.cv) >= SHARES) & (last(s.v) > 0)      # what the last close showed
        s.trend = s.q & (last(s.e9) > last(s.e20)) & (C > last(s.vw))
        u = np.where(s.q, last(s.usd), -1.0); s.leader = s.q & (u == u.max(0))

    def candles(s):
        """Minutes that may hold a flush candle: [(stock, minute, last low, 9 EMA)]. The prints decide."""
        if not s.n: return []
        L, E = last(s.l), last(s.e9); m = s.trend & (s.l < L - EPS) & (s.l < E - EPS) & (s.h >= np.maximum(L, E) + 0.01 - EPS); m[:, :OPEN_AT] = m[:, NO_NEW:] = False
        return [(int(i), int(j), float(L[i, j]), float(E[i, j])) for i, j in zip(*np.nonzero(m))]

    def support(s, i, j, low):
        """VWAP, or an old swing high (above the 3 candles on each side, 5+ minutes old) that a later candle closed above, within 2% of the low."""
        if abs(s.vw[i, j - 1] / low - 1) <= NEAR: return True
        h, c = s.h[i, :j], s.c[i, :j]; p = np.nonzero(np.abs(h[3:j - 4] / low - 1) <= NEAR)[0] + 3
        return any(h[k] == h[k - 3:k + 4].max() and s.v[i, k] > 0 and c[k + 1:].max() > h[k] for k in p if k + 4 <= j)


def signal(ms, px, last_low, e9, wait=1000):
    """Read one minute's prints in order. Returns None if there is no signal, else dict(ms, e, stop, i): the time of the signal, the buy price (the highest print
    in the next second), the stop (1 cent under the low so far) and the index of the signal print."""
    under = np.nonzero((px < last_low - EPS) & (px < e9 - EPS))[0]
    if not len(under): return None
    a = under[0]; back = np.nonzero(px[a:] >= max(last_low, e9) + 0.01 - EPS)[0]
    if not len(back): return None
    i = a + back[0]; k = np.searchsorted(ms, ms[i] + wait, "right"); e = px[i:k].max(); stop = px[:i + 1].min() - 0.01
    return dict(ms=int(ms[i]), e=float(e), stop=float(stop), i=int(i), k=int(k), trig=float(px[i]), at=float(max(last_low, e9)))


def rest_of_minute(ms, px, g, exit_, wait=1000):
    """What happened between the buy and the end of its minute, print by print. Returns (parts sold, share left, stop now). A part is (share, price got, why, price asked for)."""
    e, stop = g["e"], g["stop"]; R = e - stop; sold, left, done1 = [], 1.0, False
    for n in range(g["i"] + 1, len(px)):
        p = px[n]
        if p <= stop + EPS: k = np.searchsorted(ms, ms[n] + wait, "right"); sold.append((left, float(px[n:k].min()), "stop at entry" if done1 else "stop", stop)); return sold, 0.0, stop, int(ms[n])
        if n < g["k"]: continue                                 # still being filled
        if exit_ == "2R":
            if p >= e + 2 * R + 0.01 - EPS: sold.append((left, e + 2 * R, "target", e + 2 * R)); return sold, 0.0, stop, int(ms[n])
        else:
            if not done1 and p >= e + R + 0.01 - EPS: sold.append((0.5, e + R, "first half", e + R)); left, stop, done1 = 0.5, e, True
            if done1 and p >= e + 3 * R + 0.01 - EPS: sold.append((left, e + 3 * R, "target", e + 3 * R)); return sold, 0.0, stop, int(ms[n])
    return sold, left, stop, None


def later(A, j, g, exit_, sold, left, stop, slip, flat=FLAT, half=0.0):
    """The rest of the trade on 1-minute candles from minute j + 1: stop first, a target needs 1 cent more. Returns (parts sold, exit minute)."""
    e = g["e"]; R = e - g["stop"]; done1 = left < 1.0; sold = list(sold); o, h, l = A[j + 1:flat, 0], A[j + 1:flat, 1], A[j + 1:flat, 2]; n = 0
    while left and n < len(o):
        tg = e + (2 if exit_ == "2R" else 3 if done1 else 1) * R; hit = np.nonzero((l[n:] <= stop + EPS) | (h[n:] >= tg + 0.01 - EPS))[0]
        if not len(hit): break
        n += int(hit[0])
        if l[n] <= stop + EPS: b = min(stop, o[n]); sold.append((left, b * (1 - slip), "stop at entry" if done1 else "stop", b)); return sold, j + 1 + n
        b = max(tg, o[n])
        if exit_ == "2R" or done1: sold.append((left, b, "target", b)); return sold, j + 1 + n
        sold.append((0.5, b, "first half", b)); left, stop, done1 = 0.5, e, True
        if l[n] <= stop + EPS: sold.append((left, stop * (1 - slip), "stop at entry", stop)); return sold, j + 1 + n      # same candle, order unknown: assume the worse one
        n += 1
    if left: sold.append((left, A[flat, 0] * (1 - half), "time", A[flat, 0]))
    return sold, flat


def result(g, sold, c=1.0):
    """Profit as a share of the money put in. c=2: twice the slip, on the buy and on every sell."""
    e = g["trig"] + c * (g["e"] - g["trig"]); return float(sum(s * ((b - c * (b - p)) / e - 1) for s, p, _, b in sold))


def weight(g): return min(lab.RISK / ((g["e"] - g["stop"]) / g["e"]), MAX_SHARE)


def play(day, i, j, pr, slip, half):
    """One possible flush candle: None, or the signal with both exits' results. pr: (ms, price, shares) of that minute."""
    ms, px, sz = pr; g = signal(ms, px, float(day.l[i, j - 1]), float(day.e9[i, j - 1]))
    if g is None or not 0 < (g["e"] - g["stop"]) / g["e"] <= MAX_STOP: return None
    g.update(s=day.names[i], j=j, t=j + g["ms"] / 60000, dist=(g["e"] - g["stop"]) / g["e"], leader=bool(day.leader[i, j]), support=bool(day.support(i, j, g["stop"] + 0.01)), shares=float(sz[:g["i"] + 1].sum()), out={})
    for x in ("2R", "pieces"):
        sold, left, stop, at = rest_of_minute(ms, px, g, x); end = j + at / 60000 if at is not None else None
        if left: sold, m = later(day.A[i], j, g, x, sold, left, stop, slip, half=half); end = m + 0.99
        g["out"][x] = dict(r=result(g, sold), r2=result(g, sold, 2), x=end, sold=sold)
    return g
