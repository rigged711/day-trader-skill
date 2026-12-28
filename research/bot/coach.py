"""Round 3, K2 to K4: the coach, a model that scores a moment from what the chart shows then (rules and reasons in PROTOCOL.md). Everything in facts() at minute t is
known when the candle before it closes. The model for a year is trained only on earlier years."""
import bisect, itertools, json, os
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows
import filings as FI, flush as FL, lab
from stocks import BORROW, SMALL_STOP

NAMES = tuple(("minute price up vs_vwap vs_ema9 vs_ema20 vs_ema50 ema9_20 ema20_50 slope_ema9 slope_vwap from_high since_high from_low r1 r3 r5 r10 r30 range5 range15 range60 body upper lower upper5 lower5 greens higher_lows "
         "dollars rel_volume vol1 vol5 buy_share pullback_volume vs_premarket_high vs_open vs_yesterday_high vs_high20 vs_high60 vs_high250 room change1 change5 listed shares rotation cap usual_volume usual_dollars usual_range "
         "movers rank dollar_share yesterday_movers yesterday_held week_held to_dollar quiet30 merged").split()) + FI.NAMES
EXITS = ("2R", "none"); GRID = list(itertools.product(("profit", "top 2%"), EXITS)); TOP = 98
HOURS = dict(k3=(240, 420, 1), k4=(330, 660, 5))             # first minute, end, step
SPREAD = os.path.join(lab.HERE, "results", "spread.json")
FIT = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, max_features=0.5); SEEDS = 3


def roll(a, n, f, pad):
    """f over the last n minutes, this one included."""
    return f(windows(np.concatenate([np.full((len(a), n - 1), pad), a], 1), n, axis=1), -1)


def ago(a, n): return np.concatenate([np.full((len(a), n), np.nan), a[:, :-n]], 1)


def mean(a, n): return roll(a, n, np.sum, 0.0) / n


def facts(day, daily, heat, filed=None):
    """[stock, minute, fact] as float32. daily: {ticker: FACTS from data_fetch}; heat: (movers yesterday, how well they held, the same over five days); filed: {ticker: filings.known()}."""
    o, h, l, c, v, n, T = day.o, day.h, day.l, day.c, day.v, day.n, day.c.shape[1]; k = np.arange(T)[None, :]; F = {}
    with np.errstate(all="ignore"):
        up = np.where(np.isnan(h), -np.inf, h); H = np.maximum.accumulate(up, 1); at = np.maximum.accumulate(np.where((up >= H) & (v > 0), k, -1), 1); Lo = np.minimum.accumulate(np.where(np.isnan(l), np.inf, l), 1)
        F["price"] = np.log(c); F["up"] = np.log(c / day.pc); F["vs_vwap"] = c / day.vw - 1; F["vs_ema9"] = c / day.e9 - 1; F["vs_ema20"] = c / day.e20 - 1; F["vs_ema50"] = c / day.e50 - 1
        F["ema9_20"] = day.e9 / day.e20 - 1; F["ema20_50"] = day.e20 / day.e50 - 1; F["slope_ema9"] = day.e9 / ago(day.e9, 5) - 1; F["slope_vwap"] = day.vw / ago(day.vw, 10) - 1
        F["from_high"] = c / H - 1; F["since_high"] = (k - at).astype(float); F["from_low"] = np.log(c / Lo)
        for m in (1, 3, 5, 10, 30): F["r%d" % m] = c / ago(c, m) - 1
        dn = np.where(np.isnan(l), np.inf, l)
        for m in (5, 15, 60): F["range%d" % m] = (roll(up, m, np.max, -np.inf) - roll(dn, m, np.min, np.inf)) / c
        F["body"] = c / o - 1; F["upper"] = (h - np.maximum(o, c)) / c; F["lower"] = (np.minimum(o, c) - l) / c; F["upper5"] = mean(np.nan_to_num(F["upper"]), 5); F["lower5"] = mean(np.nan_to_num(F["lower"]), 5)
        g = (c > o).astype(float); F["greens"] = mean(g, 10); F["higher_lows"] = mean((l > ago(l, 1)).astype(float), 10)
        F["dollars"] = np.log10(day.usd + 1); av = np.array([float(r["av14"]) for r in day.rows])[:, None]; F["rel_volume"] = np.log((day.cv + 1) / av)
        m10 = mean(v, 10); F["vol1"] = v / m10; F["vol5"] = mean(v, 5) / mean(v, 30); F["buy_share"] = mean(v * g, 10) / m10
        cv0 = np.concatenate([np.zeros((n, 1)), day.cv], 1); a = np.maximum(at, 0); since = (day.cv - np.take_along_axis(day.cv, a, 1)) / np.maximum(k - a, 1); push = (np.take_along_axis(cv0, a + 1, 1) - np.take_along_axis(cv0, np.maximum(a - 9, 0), 1)) / 10
        F["pullback_volume"] = np.where(k > a, since / push, np.nan)
        pm = np.where(k < 330, H, H[:, min(329, T - 1)][:, None]); F["vs_premarket_high"] = c / pm - 1; F["vs_open"] = np.where(k < 330, np.nan, c / (o[:, 330][:, None] if T > 330 else np.nan) - 1)
        D = np.array([daily.get(s, [np.nan] * 10) for s in day.names], float); D = {x: D[:, i][:, None] for i, x in enumerate(("hi5", "hi20", "hi60", "hi250", "yday_high", "chg1", "chg5", "listed", "shares", "merged"))}
        F["vs_yesterday_high"] = c / D["yday_high"] - 1; F["vs_high20"] = c / D["hi20"] - 1; F["vs_high60"] = c / D["hi60"] - 1; F["vs_high250"] = c / D["hi250"] - 1
        over = np.stack([np.where(x > c, x / c - 1, np.inf) for x in (H, *(np.broadcast_to(D[x], c.shape) for x in ("yday_high", "hi5", "hi20", "hi60", "hi250")))]).min(0); F["room"] = np.where(np.isinf(over), 9.0, over)      # 9: nothing overhead in a year
        one = np.ones((n, T)); F["change1"] = D["chg1"] * one; F["change5"] = D["chg5"] * one; F["listed"] = D["listed"] * one; F["shares"] = np.log10(D["shares"]) * one; F["rotation"] = np.log((day.cv + 1) / D["shares"]); F["cap"] = np.log10(D["shares"] * c)
        F["merged"] = D["merged"] * one; F["usual_volume"] = np.log10(av) * one; F["usual_dollars"] = np.log10(np.array([float(r["dv14"]) for r in day.rows])[:, None] + 1) * one; F["usual_range"] = np.array([float(r["atr"]) for r in day.rows])[:, None] / day.pc * one
        F["to_dollar"] = (np.floor(c + 1e-9) + 1 - c) / c; F["quiet30"] = mean((v == 0).astype(float), 30)
        X = np.full((n, T, len(NAMES)), np.nan, np.float32); X[:, :, 0] = k
        q = day.q; u = np.where(q, FL.last(day.usd), 0.0); tot = u.sum(0); now = dict(movers=q.sum(0) * one, rank=(u[:, None, :] < u[None, :, :]).sum(1) + 1.0, dollar_share=u / np.maximum(tot, 1), yesterday_movers=heat[0] * one, yesterday_held=heat[1] * one, week_held=heat[2] * one)
        for i, x in enumerate(NAMES):
            if x in F: X[:, 1:, i] = np.where(np.isfinite(F[x]), F[x], np.nan)[:, :-1]          # shown when the minute before closed
            elif x in now: X[:, :, i] = now[x]
    for i, s in enumerate(day.names):
        if filed and s in filed: X[i, :, -len(FI.NAMES):] = filed[s][:, :T].T
    return X


def heat_before(H, days):
    """{day: (movers the session before, their close over their high, the average of that over the last five sessions)}."""
    out = {}; past = []
    for d in days: a = [x[1] for x in past[-5:] if x[0]]; out[d] = (past[-1][0], past[-1][1], float(np.mean(a)) if a else np.nan) if past else (np.nan,) * 3; past.append(H.get(d, (0, np.nan, 0))[:2])
    return out


# ---- costs, from real quotes (data_fetch.py spread)
def fit_spread(rows):
    """Half the bid-ask spread as a share of the price: a straight line in logs on price, dollars traded in the last 5 minutes, and whether the market is open."""
    R = [r for r in rows if r["ask"] > r["bid"] > 0 and r["usd5"] > 0 and (r["ask"] - r["bid"]) / r["bid"] < 0.5]; px = np.array([r["px"] for r in R]); usd = np.array([r["usd5"] for r in R]); pre = np.array([r["j"] < 330 for r in R], float)
    y = np.array([(r["ask"] - r["bid"]) / (r["ask"] + r["bid"]) for r in R]); X = np.stack([np.ones(len(R)), np.log(px), np.log(usd), pre], 1); b = np.linalg.lstsq(X, np.log(y), rcond=None)[0]; k = float(y.mean() / np.exp(X @ b).mean()); b[0] += np.log(k)       # so the average cost is right, not only the typical one
    return [float(x) for x in b], y, np.exp(X @ b)


def half(px, usd5, minute, b=None):
    """Half the usual spread for a stock at this price and activity, never under half a cent."""
    b = b or json.load(open(SPREAD))["b"]
    return np.maximum(np.exp(b[0] + b[1] * np.log(px) + b[2] * np.log(np.maximum(usd5, 1e3)) + b[3] * (np.asarray(minute) < 330)), 0.005 / px)


# ---- one trade from the open of minute t
def risk(day, i, t, side):
    """Stop distance as a share of the entry price. Long: the low of the last 5 candles, 2% to 10%. Short: the high of the day so far, 5% to 25%."""
    e = day.o[i, t]
    return float(np.clip((e - np.nanmin(day.l[i, t - 5:t])) / e, 0.02, 0.10)) if side > 0 else float(np.clip(np.nanmax(day.h[i, :t]) / e - 1, 0.05, 0.25))


def outcome(A, t, side, dist, exit_, flat, c=1.0):
    """(result before the spread, exit minute, exit price, stopped): stop first, a target needs 1 cent more, stops 1% worse."""
    e = A[t, 0]; stop = e * (1 - side * dist); h, l = A[t:flat, 1], A[t:flat, 2]; hit = np.nonzero(l <= stop if side > 0 else h >= stop)[0]; i = int(hit[0]) if len(hit) else None; j = None
    if exit_ == "2R" and flat - t > 1:
        tg = e * (1 + side * 2 * dist); g = np.nonzero(h[1:] >= tg + 0.01 if side > 0 else l[1:] <= tg - 0.01)[0]; j = int(g[0]) + 1 if len(g) else None
    if i is not None and (j is None or i <= j): x, px, st = t + i, (stop if i == 0 else (min(stop, A[t + i, 0]) if side > 0 else max(stop, A[t + i, 0]))) * (1 - side * SMALL_STOP * c), True
    elif j is not None: x, px, st = t + j, (max(tg, A[t + j, 0]) if side > 0 else min(tg, A[t + j, 0])), False
    else: x, px, st = flat, A[flat, 0], False
    return side * (px / e - 1), x, float(px), st


def costs(side, hf, c=1.0): return 2 * hf * c + (BORROW if side < 0 else 0)


# ---- learning
def years_before(year, days): return np.array([d[:4] < str(year) for d in days])


def learn(X, y, leaf=200):
    from sklearn.ensemble import HistGradientBoostingRegressor
    ok = np.isfinite(y); return [HistGradientBoostingRegressor(min_samples_leaf=leaf, random_state=s, **FIT).fit(X[ok], np.clip(y[ok], -0.5, 0.5)) for s in range(SEEDS)]


def expect(models, X): return np.mean([m.predict(X) for m in models], 0)


def pack(models):
    """The trees as plain arrays, so a saved coach gives the same answers whatever scikit-learn version is installed (or none)."""
    N = [p[0].nodes for m in models for p in m._predictors]; size = np.array([len(n) for n in N]); at = np.concatenate([[0], np.cumsum(size)[:-1]]); A = np.concatenate(N); up = np.repeat(at, size)
    return dict(root=at.astype(np.int32), feature=A["feature_idx"].astype(np.int16), limit=A["num_threshold"], left=(A["left"] + up).astype(np.int32), right=(A["right"] + up).astype(np.int32), blank_left=A["missing_go_to_left"].astype(bool), leaf=A["is_leaf"].astype(bool),
                value=A["value"], base=np.array([float(np.ravel(m._baseline_prediction)[0]) for m in models]))


def unpacked(P, X):
    """expect() for a packed coach."""
    X = np.asarray(X, np.float64); row = np.arange(len(X)); out = np.full(len(X), P["base"].sum())
    for r in P["root"]:
        at = np.full(len(X), r)
        while True:
            go = ~P["leaf"][at]
            if not go.any(): break
            x = X[row, P["feature"][at]]; left = np.where(np.isnan(x), P["blank_left"][at], x <= P["limit"][at]); at = np.where(go, np.where(left, P["left"][at], P["right"][at]), at)
        out += P["value"][at]
    return out / len(P["base"])


def bars_for(rule, last_year):
    """The score a moment needs: over zero, or over the 98th percentile of last year's scores (which were out of sample too)."""
    return 0.0 if rule == "profit" else float(np.percentile(last_year, TOP))


def choose(rows, need, play, tries=FL.TRIES):
    """Go through one day's moments in order: rows = [(minute, stock, score)]. play(stock, minute) returns a trade dict with x (exit minute), or None. One position a stock at a time, 3 tries a stock."""
    free, n, out = {}, {}, []
    for t, i, s in sorted(rows, key=lambda r: (r[0], -r[2], r[1])):          # same minute: the best score gets the money first
        if s <= need or t <= free.get(i, -1) or n.get(i, 0) >= tries: continue
        g = play(i, t)
        if g: out.append(g); free[i] = g["x"]; n[i] = n.get(i, 0) + 1
    return out
