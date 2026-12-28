"""S1: index noise-area momentum on SPY or QQQ, 1-minute bars (idea and rules in PROTOCOL.md).

At minute t of the day the noise band is max(open, prior close) x (1 + m x move) above and min(open, prior close) x (1 - m x move)
below, where move is the average |price / open - 1| at that same minute over the last 14 sessions. Every 30 (or 60) minutes from 10:00 to
15:30 the last closed bar is compared with the band, and any trade is made at the next bar's open."""
import itertools, os, sys
import numpy as np
import lab, market_calendar as cal

SLOTS = 390
FLAT, FLAT_EARLY = 385, 205                       # 15:55, and 12:55 on early closes
GRID = list(itertools.product((0.75, 1.0, 1.25), ("SPY", "QQQ"), ("both", "long"), (30, 60)))
COST, STOP_EXTRA = 0.0001, 0.0001                 # each side; extra slippage on a stop
LOOKBACK = 14


def fill_forward(B, days):
    """Fill minutes with no trade using the last close (volume 0), up to the official close. After-hours prints on half days are dropped."""
    B = B.copy()
    for d in range(len(B)):
        end = cal.close_minute(str(days[d])); B[d, end:] = np.nan
        ok = ~np.isnan(B[d, :, 3])
        if not ok[0]: raise ValueError("no opening bar on %s" % days[d])
        for t in np.nonzero(~ok[:end])[0]:
            B[d, t] = [B[d, t - 1, 3]] * 4 + [0, B[d, t - 1, 3]]
    return B


def load(sym, final=False):
    z = np.load(os.path.join(lab.DATA, "idx", sym + ".npz")); days, B = z["days"], z["bars"]
    if final: return days, fill_forward(B, days)
    k = lab.cut(days); return days[k], fill_forward(B[k], days[k])


def prepare(B):
    """Per day: open, prior close, noise move by minute, prior 14-day average true range (as a fraction), VWAP, last minute."""
    D = len(B); o = B[:, 0, 0]; c = B[:, :, 3]
    last = np.array([np.nonzero(~np.isnan(c[d]))[0][-1] for d in range(D)])
    close = c[np.arange(D), last]; pc = np.concatenate([[np.nan], close[:-1]])
    move = np.abs(c / o[:, None] - 1); noise = np.full((D, SLOTS), np.nan)
    hi, lo = np.nanmax(B[:, :, 1], 1), np.nanmin(B[:, :, 2], 1)
    tr = np.maximum(hi, np.nan_to_num(pc, nan=0)) - np.where(np.isnan(pc), lo, np.minimum(lo, pc)); atr = np.full(D, np.nan)
    for d in range(LOOKBACK + 1, D):
        with np.errstate(all="ignore"): noise[d] = np.nanmean(move[d - LOOKBACK:d], 0)
        atr[d] = (tr[d - LOOKBACK:d] / close[d - LOOKBACK:d]).mean()
    tp = (B[:, :, 1] + B[:, :, 2] + B[:, :, 3]) / 3; v = np.nan_to_num(B[:, :, 4])
    vwap = np.cumsum(np.nan_to_num(tp) * v, 1) / np.maximum(np.cumsum(v, 1), 1)
    return dict(o=o, pc=pc, noise=noise, atr=atr, vwap=vwap, last=last)


def bands(o, pc, noise, m):
    return max(o, pc) * (1 + m * noise), min(o, pc) * (1 - m * noise)


def day_trades(b, o, pc, noise, atr, vwap, last, m, sides, every, cost=COST, extra=STOP_EXTRA, risk=lab.RISK):
    """All trades of one session as dicts (entry, exit, side, minutes, r = return on the day's opening equity)."""
    flat = FLAT if last == SLOTS - 1 else FLAT_EARLY
    out = []; pos = None; day_r = 0.0
    if not (np.isfinite(pc) and np.isfinite(atr) and np.isfinite(noise[29])): return out
    def close(t, px, why, stopped):
        nonlocal pos, day_r
        s = pos["side"]; r = pos["w"] * (s * (px / pos["e"] - 1) - 2 * cost - (extra if stopped else 0))
        day_r += r; out.append(dict(side=s, k=pos["k"], x=t, e=pos["e"], px=px, w=pos["w"], stop=pos["stop"], why=why, r=r)); pos = None
    checks = set(range(30, min(361, flat), every)); t = 30
    while t <= flat:
        if pos:
            s = pos["side"]; op, h, l = b[t, 0], b[t, 1], b[t, 2]
            lim = pos["e"] * (1 - s * max(lab.DAY_STOP + day_r, 0) / pos["w"])       # price where the day's loss reaches 2%
            level = max(pos["stop"], lim) if s > 0 else min(pos["stop"], lim)
        if t in checks or t == flat:
            p = b[t - 1, 3]; up, dn = bands(o, pc, noise[t - 1], m)
            if pos and t == flat: close(t, b[t, 0], "end of day", False); break
            if t == flat: break
            if pos and ((pos["side"] > 0 and p < max(up, vwap[t - 1])) or (pos["side"] < 0 and p > min(dn, vwap[t - 1]))):
                close(t, b[t, 0], "back inside the band or through VWAP", False)
            if not pos and day_r > -lab.DAY_STOP:
                s = 1 if p > up else (-1 if p < dn and sides == "both" else 0)
                if s:
                    e = b[t, 0]; stop = e * (1 - s * 0.5 * atr)
                    pos = dict(side=s, k=t, e=e, stop=stop, w=min(risk / (0.5 * atr), 1.0))
                    level = stop
        if pos:
            s = pos["side"]; op, h, l = b[t, 0], b[t, 1], b[t, 2]
            if s > 0 and l <= level: close(t, min(level, op), "stop", True)
            elif s < 0 and h >= level: close(t, max(level, op), "stop", True)
        t += 1
    return out


def run(days, B, P, version, cost=COST, extra=STOP_EXTRA, start=0):
    m, sym, sides, every = version; out = []
    for d in range(start, len(days)):
        for t in day_trades(B[d], P["o"][d], P["pc"][d], P["noise"][d], P["atr"][d], P["vwap"][d], P["last"][d], m, sides, every, cost, extra):
            out.append(dict(t, day=str(days[d]), sym=sym))
    return out


def random_runs(trades, days, B, P, n=1000, seed=1, cost=COST, extra=STOP_EXTRA):
    """Same number of trades, entry times, holding times, stop distance, size rule and costs, on random days with a random side
    (long as often as the real trades). Returns the sum of returns for each run."""
    rng = np.random.default_rng(seed); ok = np.nonzero(np.isfinite(P["atr"]) & (P["last"] == SLOTS - 1))[0]
    k = np.array([t["k"] for t in trades]); hold = np.array([t["x"] - t["k"] for t in trades]); pl = np.mean([t["side"] > 0 for t in trades])
    N = len(trades); res = np.zeros(n)
    lowp = B[:, :, 2]; highp = B[:, :, 1]; op = B[:, :, 0]
    for i in range(n):
        d = rng.choice(ok, N); s = np.where(rng.random(N) < pl, 1, -1); tot = 0.0
        e = op[d, k]; x = np.minimum(k + hold, FLAT); atr = P["atr"][d]; w = np.minimum(lab.RISK / (0.5 * atr), 1.0); stop = e * (1 - s * 0.5 * atr)
        for a in range(N):
            seg_l, seg_h = lowp[d[a], k[a]:x[a]], highp[d[a], k[a]:x[a]]
            hit = (seg_l.min() <= stop[a]) if s[a] > 0 else (seg_h.max() >= stop[a]) if len(seg_l) else False
            tot += w[a] * ((-0.5 * atr[a] - extra) if hit else s[a] * (op[d[a], x[a]] / e[a] - 1)) - w[a] * 2 * cost
        res[i] = tot
    return res
