"""Round 7: what Momentum's articles say to look at, as facts the model can read (rules and reasons in PROTOCOL.md). As in coach.facts(), everything at minute t was known when the candle before it closed.

  python3 signs.py past 2016-2024      each mover's own past from the daily chart -> facts/past_YYYY.pkl (needs data_fetch.py history)"""
import datetime, os, pickle, sys
import numpy as np
import coach as C, fails, flush as FL, lab, market_calendar as cal, pauses as PA

NAMES = tuple(("m5_vs_ema9 m5_ema9_20 m5_ema20_50 m5_body m5_upper m5_lower m5_volume m5_lower_highs m5_higher_lows vwap_rejections vwap_holds tails pmh_fails "
               "vwap_side legs retrace bounce_volume pauses since_pause pause_move premarket_share open_gap premarket_fade spread to_half runs_before runs_held since_run yesterday_volume fails_usual fails_days").split())
OPEN, CLEAN, LEG, NEAR = 330, 52, 15, 0.005         # 9:30; candles count from 8:20 on (before that they hold late reports); a new push starts 15 minutes after the last high; half a percent counts as touching VWAP


def candles(day, m=5):
    """The chart in candles of m minutes, [stock, candle], on the clock. A candle without a trade doesn't exist (NaN), as on a real chart, and the averages stand still over it."""
    n, K = day.n, day.c.shape[1] // m; f = lambda a: a[:, :K * m].reshape(n, K, m); v = f(day.v); on = v > 0; any_ = on.any(2)
    with np.errstate(all="ignore"):
        first = np.take_along_axis(f(day.o), on.argmax(2)[:, :, None], 2)[:, :, 0]; pick = lambda a: np.where(any_, a, np.nan)
        q = dict(o=pick(first), h=pick(np.where(on, f(day.h), -np.inf).max(2)), l=pick(np.where(on, f(day.l), np.inf).min(2)), c=pick(f(day.c)[:, :, -1]), v=v.sum(2), vw=f(day.vw)[:, :, -1])
    for k in (9, 20, 50): q["e%d" % k] = FL.ema(q["c"], k)
    return q


def story(q, pmh):
    """What the 5-minute candles have done so far, counted at each candle's close: {fact: [stock, candle]}. pmh: the pre-market high."""
    n, K = q["c"].shape; z = lambda: np.zeros(n); last = {k: np.full(n, np.nan) for k in ("h", "l", "c", "vw")}; top = np.full(n, -np.inf); run = {k: z() for k in ("m5_lower_highs", "m5_higher_lows", "vwap_rejections", "vwap_holds", "tails", "pmh_fails")}; out = {k: np.zeros((n, K)) for k in run}
    with np.errstate(all="ignore"):
        for k in range(K):
            h, l, c, vw = (q[x][:, k] for x in ("h", "l", "c", "vw")); ok = ~np.isnan(c); late = k >= CLEAN
            run["m5_lower_highs"] = np.where(ok, np.where(h < last["h"], run["m5_lower_highs"] + 1, 0), run["m5_lower_highs"]); run["m5_higher_lows"] = np.where(ok, np.where(l > last["l"], run["m5_higher_lows"] + 1, 0), run["m5_higher_lows"])
            if late:
                run["vwap_rejections"] = run["vwap_rejections"] + (ok & (h >= (1 - NEAR) * vw) & (c < vw) & (last["c"] < last["vw"])); run["vwap_holds"] = run["vwap_holds"] + (ok & (l <= (1 + NEAR) * vw) & (c > vw) & (last["c"] > last["vw"]))
                run["tails"] = run["tails"] + (ok & (h > top + FL.EPS) & (h > l) & (c <= l + (h - l) / 3 + FL.EPS))
            if k >= OPEN // 5: run["pmh_fails"] = run["pmh_fails"] + (ok & (h > pmh + FL.EPS) & (c < pmh - FL.EPS))
            top = np.where(ok, np.fmax(top, h), top)
            for x in last: last[x] = np.where(ok, q[x][:, k], last[x])
            for x in run: out[x][:, k] = run[x]
    return out


def since_high(day):
    """(pushes to a new high so far, where the price is between the low since the high and the high, volume a minute on the bounce over the volume a minute on the way down), at each minute's close."""
    n, T = day.c.shape; H = np.full(n, -np.inf); at = np.full(n, -10 ** 6); lo = np.full(n, np.inf); legs, dv, dm, bv, bm = (np.zeros(n) for _ in range(5)); L, R, B = (np.full((n, T), np.nan) for _ in range(3))
    with np.errstate(all="ignore"):
        for t in range(T):
            on = day.v[:, t] > 0; h, l, c, v = day.h[:, t], day.l[:, t], day.c[:, t], day.v[:, t]; new = on & (h > H + FL.EPS)
            legs = legs + (new & (t - at >= LEG)); H = np.where(new, h, H); at = np.where(new, t, at)
            low = on & ~new & (l < lo); up = on & ~new & ~low
            dv = np.where(new, 0, np.where(low, dv + bv + v, dv)); dm = np.where(new, 0, np.where(low, dm + bm + 1, dm)); bv = np.where(new | low, 0, np.where(up, bv + v, bv)); bm = np.where(new | low, 0, np.where(up, bm + 1, bm)); lo = np.where(new, np.inf, np.where(low, l, lo))
            L[:, t] = legs; R[:, t] = np.where(np.isfinite(lo) & (H > lo), (c - lo) / (H - lo), np.nan); B[:, t] = np.where((bm > 0) & (dv > 0), (bv / bm) / (dv / dm), np.nan)
    return L, R, B


def signs(day, d, past=None, known=None, b=None):
    """[stock, minute, fact] as float32. past: {ticker: own past from the daily chart}; known: {ticker: (shares outstanding, rows of fails.pkl)}; b: the spread formula."""
    n, T = day.c.shape; X = np.full((n, T, len(NAMES)), np.nan, np.float32); put = lambda name, a, m0=0: X.__setitem__((slice(None), slice(m0, None), NAMES.index(name)), np.where(np.isfinite(a), a, np.nan)); end = min(T, OPEN + cal.close_minute(d))
    with np.errstate(all="ignore"):
        q = candles(day); K = q["c"].shape[1]; j = np.arange(5, T) // 5 - 1; j = np.minimum(j, K - 1); at5 = lambda a: a[:, j]; c1 = day.c[:, 4:T - 1]                # minutes 5 on: the last finished 5-minute candle, and the last close
        hold = lambda a: a[:, np.maximum.accumulate(np.arange(K))] if a.shape[1] else a
        keep = np.maximum.accumulate(np.where(~np.isnan(q["c"]), np.arange(K), -1), 1); fill = lambda a: np.where(keep >= 0, np.take_along_axis(a, np.maximum(keep, 0), 1), np.nan)                # the last candle that exists
        o, h, l, c = (fill(q[x]) for x in "ohlc"); rng = h - l; m6 = C.roll(q["v"], 7, np.sum, 0.0) - q["v"]
        put("m5_vs_ema9", c1 / at5(q["e9"]) - 1, 5); put("m5_ema9_20", at5(q["e9"] / q["e20"] - 1), 5); put("m5_ema20_50", at5(q["e20"] / q["e50"] - 1), 5); put("m5_body", at5(c / o - 1), 5)
        put("m5_upper", at5(np.where(rng > 0, (h - np.maximum(o, c)) / rng, 0)), 5); put("m5_lower", at5(np.where(rng > 0, (np.minimum(o, c) - l) / rng, 0)), 5); put("m5_volume", at5(np.where(m6 > 0, q["v"] / (m6 / 6), np.nan)), 5)
        up = np.where(day.v > 0, day.h, -np.inf); pmh = up[:, :OPEN].max(1); S = story(q, np.where(np.isfinite(pmh), pmh, np.inf))
        for k, a in S.items(): put(k, at5(a), 5)
        side = np.sign(day.c - day.vw); turn = np.concatenate([np.ones((n, 1), bool), side[:, 1:] != side[:, :-1]], 1); k = np.arange(T)[None]; put("vwap_side", (side * (k - np.maximum.accumulate(np.where(turn, k, 0), 1) + 1))[:, :-1], 1)
        for name, a in zip(("legs", "retrace", "bounce_volume"), since_high(day)): put(name, a[:, :-1], 1)
        P = np.full((3, n, T), np.nan); P[0] = 0
        for i in range(n):
            for m, (a, t, move) in enumerate(PA.pauses(day.v[i], day.c[i], end), 1): P[0, i, t + 1:] = m; P[1, i, t + 1:] = np.arange(1, T - t); P[2, i, t + 1:] = move
        for name, a in zip(("pauses", "since_pause", "pause_move"), P): put(name, a)
        pv = day.cv[:, min(OPEN, T) - 1][:, None]; put("premarket_share", (np.where(k < OPEN, day.cv, pv) / np.maximum(day.cv, 1))[:, :-1], 1)
        if T > OPEN: put("open_gap", np.broadcast_to(np.log(day.o[:, OPEN] / day.pc[:, 0])[:, None], (n, T - OPEN - 1)), OPEN + 1); put("premarket_fade", np.broadcast_to((day.c[:, OPEN - 1] / pmh - 1)[:, None], (n, T - OPEN)), OPEN)
        usd5 = C.roll(np.nan_to_num(day.v * day.c), 5, np.sum, 0.0); put("spread", C.half(day.c[:, :-1], usd5[:, :-1], np.arange(1, T), b), 1); put("to_half", ((np.floor(day.c * 2 + 1e-9) + 1) / 2 / day.c - 1)[:, :-1], 1)
    for i, s in enumerate(day.names):
        if past and s in past: X[i, :, NAMES.index("runs_before"):NAMES.index("yesterday_volume") + 1] = past[s]
        if known is not None: sh, rows = known.get(s, (np.nan, None)); X[i, :, NAMES.index("fails_usual"):] = fails.known(rows, d, sh, float(day.rows[i]["av14"]))[2:]
    return X


# ---- the stock's own past
PAST = ("runs_before", "runs_held", "since_run", "yesterday_volume")
def own_past(B, d):
    """From the split-adjusted daily bars before day d (at most 250 sessions with trades): how often it was up 30%+ at some point of a day, how much of the high it kept on those days on average, sessions since the last one, and yesterday's volume over the 14 days before it (log)."""
    old = (datetime.date.fromisoformat(d) - datetime.timedelta(days=400)).isoformat(); a = np.array([x[1:6] for x in B if old <= x[0] < d and x[5] > 0][-251:], float).reshape(-1, 5); n = len(a)
    if n < 2: return (np.nan,) * 4
    run = np.nonzero(a[1:, 1] >= 1.3 * a[:-1, 3])[0] + 1; w = a[-15:-1, 4]; return float(len(run)), float((a[run, 3] / a[run, 1]).mean()) if len(run) else np.nan, float(n - run[-1]) if len(run) else np.nan, float(np.log(a[-1, 4] / w.mean())) if len(w) and w.mean() > 0 else np.nan


def past_year(y):
    import data_fetch as F
    ALL = F.all_movers(y)[2]; adj = F.load_daily(y, "split"); before = pickle.load(open("%s/daily/%d_before.pkl" % (F.D, y), "rb")) if y > 2016 else {}; out = {}
    for d, s in zip(map(str, ALL["d"]), map(str, ALL["s"])): out.setdefault(d, {})[s] = own_past(before.get(s, ([],))[0] + (adj.get(s) or []), d)
    pickle.dump(out, open("%s/facts/past_%d.pkl" % (F.D, y), "wb")); return y, sum(map(len, out.values()))


def past(years="2016-2024"):
    from multiprocessing import Pool
    y0, y1 = map(int, years.split("-"))
    with Pool(3) as P:
        for y, n in P.imap_unordered(past_year, range(y0, y1 + 1)): print("past", y, n, "stock-days", flush=True)


if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
