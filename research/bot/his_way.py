"""Round 6, H1: Momentum's way after the bell, from his own articles (rules and reasons in PROTOCOL.md).
  python3 his_way.py        every version on 2016-2024, then what each of his filters was worth. Never loads the holdout.
Minutes are counted from 4:00 ET, so 9:30 is 330. Candle j has closed when a setup is read; the buy order then waits during candle j + 1 only."""
import itertools, os, pickle, sys, time, types, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, flush as FL, lab, run_round3 as R
from stocks import SMALL_STOP
warnings.simplefilter("ignore")

BELL, FIRST, LAST, FLAT = 330, 332, 405, FL.FLAT                # 9:30, buys from 9:32 to 10:44, everything sold at 11:00
NEAR, MIN_STOP, CHASE, LOSSES, MIN_T = 0.01, 0.01, 0.02, 3, 3.0
EXITS, ROOMS, EPS = ("2R", "his"), ("any room", "2R of room"), FL.EPS
MEASURED = 0.0059                                               # how far under the stop K1's 3,697 stops sold on real trades, spread included (results/k1.txt)


# ---- his three setups. Each looks at a stock's candles up to j and says yes or no.
def look(day):
    """Adds the high of the day so far and the pre-market high."""
    if day.n and not hasattr(day, "top"): day.top = np.maximum.accumulate(np.where(np.isnan(day.h), -np.inf, day.h), 1); day.pmh = day.top[:, BELL - 1]
    return day


def chart(day, i): return types.SimpleNamespace(**{k: getattr(day, k)[i] for k in ("o", "h", "l", "c", "v", "e9", "e20", "top", "pmh")})


def broke(s, j): return s.l[j - 2:j + 1].min() < s.l[j - 7:j - 2].min() - EPS


def flush(s, j):
    """In the last 3 candles the price went under the lows of the 5 candles before them, and under the 9 EMA."""
    return bool(broke(s, j) and (s.l[j - 2:j + 1] < s.e9[j - 2:j + 1] - EPS).any())


def pullback(s, j):
    """In the last 2 candles the price came back to 1% over the 9 EMA or lower. Both closed over the 20 EMA, and the last lows held."""
    k = slice(j - 1, j + 1); return bool((s.l[k] <= s.e9[k] * (1 + NEAR) + EPS).any() and (s.c[k] > s.e20[k] + EPS).all() and not broke(s, j) and s.l[j - 7] > 0)


def retest(s, j):
    """After 9:30 a candle closed over the pre-market high on more volume than the one before it. Up to 15 candles later the price is back at that line, and no candle has closed under it since."""
    k = np.arange(BELL + 1, j); b = k[(s.c[k] > s.pmh + EPS) & (s.v[k] > s.v[k - 1])]
    return bool(s.pmh > 0 and len(b) and j - b[0] <= 15 and (s.c[b[0]:j + 1] >= s.pmh - EPS).all() and s.l[max(b[0] + 1, j - 1):j + 1].min() <= s.pmh * (1 + NEAR) + EPS)


SETUPS = dict(flush=flush, pullback=pullback, retest=retest); GRID = list(itertools.product(SETUPS, ROOMS, EXITS))


def signals(day):
    """[(minute of the buy, stock, setup, price paid before costs, stop, was the old high 2R away)] of one day. The order: a cent over the last candle's high (and over the 9 EMA), with the stop a cent under its low."""
    if not day.n: return []
    look(day); out = []; go = day.trend[:, FIRST:LAST] & (day.v[:, FIRST:LAST] > 0)
    for i in np.nonzero(go.any(1))[0]:
        s = chart(day, i)
        for t in FIRST + np.nonzero(go[i])[0]:
            j = t - 1; buy = max(s.h[j], s.e9[j]) + 0.01; stop = min(s.l[j] - 0.01, buy * (1 - MIN_STOP)); risk = buy - stop
            if risk > FL.MAX_STOP * buy + EPS or s.h[t] < buy - EPS or not stop + EPS < s.o[t] <= buy * (1 + CHASE) + EPS: continue
            out += [(int(t), int(i), name, float(max(buy, s.o[t])), float(stop), bool(s.top[j] >= buy + 2 * risk - EPS)) for name, f in SETUPS.items() if f(s, j)]
    return out


# ---- the trade
def level(e, risk, top):
    """Where his first half goes: the first of these that is at least the risk away: the high of the day before the buy, or a whole or half dollar."""
    half = float(np.ceil(round(2 * (e + risk), 6)) / 2); return min(half, float(top)) if top >= e + risk - EPS else half


def sale(v, n):
    """The first minute from n on with trades, because nobody can sell in a halt."""
    k = np.nonzero(v[n:] > 0)[0]; return n + int(k[0]) if len(k) else len(v) - 1


def follow(A, t, e, stop, how, top, flat=FLAT):
    """The trade on 1-minute candles, bought at price e in minute t. Returns (parts sold, minute of the last sale). A part is (share, price before costs, why). A stop touched in the minute of the buy counts as hit."""
    goal = e + 2 * (e - stop) if how == "2R" else level(e, e - stop, top); sold, left, now, tail = [], 1.0, stop, False; B = A[t - 1:flat].tolist(); ph = B[0][1]
    for n, (o, h, l, c, v) in enumerate(B[1:], t):
        if not v > 0: continue
        if tail: return sold + [(left, o, "topping tail")], n
        if l <= now + EPS: return sold + [(left, now if n == t else min(now, o), "stop" if now < e - EPS else "stop at entry" if now <= e + EPS else "trailing stop")], n
        if n > t and left == 1 and h >= goal + 0.01 - EPS:
            if how == "2R": return [(1.0, max(goal, o), "target")], n
            sold, left = [(0.5, max(goal, o), "first level")], 0.5
        if how == "his":
            if h > ph + EPS and c > e + EPS: now = max(now, e)
            if left < 1: now = max(now, l - 0.01)
            tail = h > top + EPS and h > l + EPS and c <= l + (h - l) / 3 + EPS; top = max(top, h)
        ph = h
    n = sale(A[:, 4], flat); return sold + [(left, float(A[n, 0]), "time")], n


def result(e, parts, hf, m=1.0, stop=None):
    """Profit as a share of the money put in. m: 0 at perfect prices, 1 at normal costs, 2 at double costs. stop: what a stop costs in all, 1% plus half the spread unless given."""
    cost = {"target": 0.0, "first level": 0.0, "topping tail": hf, "time": hf}; stop = SMALL_STOP + hf if stop is None else stop; return sum(w * p * (1 - m * cost.get(why, stop)) for w, p, why in parts) / (e * (1 + m * hf)) - 1


def one_day(d):
    """Every signal of a day with both exits' results and what the chart and filings said then."""
    day = R.load(d); S = signals(day)
    if not S: return []
    X = R.facts(d, day); H = R.half(day, [x[1] for x in S], [x[0] for x in S]); out = []
    for (t, i, name, e, stop, room), hf in zip(S, map(float, H)):
        g = dict(day=d, i=i, s=day.names[i], t=t, setup=name, e=e, stop=stop, room=room, dist=(e - stop) / e, hf=hf, leader=bool(day.leader[i, t]), usd=float(day.usd[i, t - 1]), unsure=bool(day.l[i, t] <= stop + EPS), X=X[i, t], out={})
        for how in EXITS: parts, x = follow(day.A[i], t, e, stop, how, float(day.top[i, t - 1])); g["out"][how] = dict(x=x, parts=parts, r0=result(e, parts, hf, 0), r=result(e, parts, hf), r2=result(e, parts, hf, 2))
        out.append(g)
    return out


def account(L, how, c="r"):
    """One day of one version in time order: one position a stock, 3 tries a stock, nothing new after 3 losing trades or a 2% loss, never more than the account's own money. In the same minute the stock with the most dollars traded goes first."""
    out = []
    for g in sorted(L, key=lambda g: (g["t"], -g["usd"])):
        t, o = g["t"], g["out"][how]; done, mine = [a for a in out if a["x"] < t], [a for a in out if a["s"] == g["s"]]
        if sum(a["r"] < 0 for a in done) >= LOSSES or sum(a["r"] for a in done) <= -lab.DAY_STOP: break
        w = min(FL.weight(g), 1.0 - sum(a["w"] for a in out if a["x"] >= t))
        if w <= 0.01 or len(mine) >= FL.TRIES or any(a["x"] >= t for a in mine): continue
        out.append(dict(day=g["day"], s=g["s"], k=t, x=o["x"], side=1, e=g["e"], px=o["parts"][-1][1], stop=g["stop"], dist=g["dist"], w=w, cost=0.0, r=w * o[c], r0=o["r0"], stopped="stop" in o["parts"][-1][2], why=" + ".join(p[2] for p in o["parts"]), tg=how))
    return out


def versions(G):
    """{version: trades} at normal and at double costs."""
    out = {}, {}
    for v in GRID:
        by = {}
        for g in G:
            if g["setup"] == v[0] and g["leader"] and (v[1] == ROOMS[0] or g["room"]): by.setdefault(g["day"], []).append(g)
        for T, c in zip(out, ("r", "r2")): T[v] = [t for L in by.values() for t in account(L, v[2], c)]
    return out


# ---- random entries
def watched(d):
    """Every minute in which the day's leader was on the front side and could be bought: (day, stock, minute, half the spread)."""
    day = R.load(d)
    if not day.n: return []
    i, t = np.nonzero(day.trend & day.leader & (day.v > 0)); k = (t >= FIRST) & (t < LAST); i, t = i[k], t[k]; return [(d, int(a), int(b), float(h)) for a, b, h in zip(i, t, R.half(day, i, t))] if len(i) else []


def random_day(a):
    d, rows = a; day = look(R.load(d)); res = np.zeros(R.RUNS)
    for run, i, t, hf, dist, how, w in rows: e = float(day.o[i, t]); res[run] += w * result(e, follow(day.A[i], t, e, e * (1 - dist), how, float(day.top[i, t - 1]))[0], hf)
    return res


# ---- the report
def mean_by_day(r, day):
    """(average, its 95% range). Trades of one day move together, so the error counts days."""
    d = {}
    for q, v in zip(day, r - r.mean()): d[q] = d.get(q, 0.0) + v
    return float(r.mean()), 1.96 * float(np.sqrt(sum(v * v for v in d.values()))) / len(r)


def gap(r, day, m):
    """(average when a filter is met, when it isn't, the gap in standard errors), days counted as one."""
    a, b = r[m].mean(), r[~m].mean(); d = {}
    for q, v, y in zip(day, r, m): d[q] = d.get(q, 0.0) + ((v - a) / m.sum() if y else (b - v) / (~m).sum())
    return float(a), float(b), float((a - b) / np.sqrt(sum(v * v for v in d.values())))


N = {x: i for i, x in enumerate(C.NAMES)}
def overhead(X):
    """How far the nearest old high of the daily chart is above the price (yesterday, 20, 60 and 250 days); infinite when there is none."""
    V = X[:, [N[k] for k in ("vs_yesterday_high", "vs_high20", "vs_high60", "vs_high250")]]; return np.where(V < 0, 1 / (1 + V) - 1, np.inf).min(1)


def filters(G):
    """[(his filter, met or not, known or not)] for every signal."""
    X = np.stack([g["X"] for g in G]); f = lambda k: X[:, N[k]]; mid = lambda k: f(k) - np.nanmedian(f(k)); yes = np.ones(len(G), bool)
    return [("the day's leader (most dollars traded)", np.array([g["leader"] for g in G]), yes), ("before 10:00", np.array([g["t"] < 360 for g in G]), yes), ("under 20 million shares", f("shares") < np.log10(20e6), ~np.isnan(f("shares"))),
            ("5 times a normal day's volume already", f("rel_volume") >= np.log(5), yes), ("at most 10% over VWAP", f("vs_vwap") <= 0.10, yes), ("$2 to $10", (f("price") >= np.log(2)) & (f("price") <= np.log(10)), yes), ("5%+ to the next old high on the daily chart", overhead(X) >= 0.05, yes),
            ("less volume on the pullback than on the way up", f("pullback_volume") < 0.7, ~np.isnan(f("pullback_volume"))), ("clean candles (small upper wicks)", mid("upper5") < 0, ~np.isnan(f("upper5"))), ("yesterday's gainers held up well (hot cycle)", mid("yesterday_held") > 0, ~np.isnan(f("yesterday_held")))]


def notes(G, days):
    """What the averages look like before the account's limits, at perfect prices and after costs, and his filters one at a time."""
    out = ["", "EVERY SIGNAL AS ONE TRADE, in % of the money put in (+/- is the 95% range)"]
    for name in SETUPS:
        for how in EXITS:
            L = [g for g in G if g["setup"] == name]
            if len(L) < 30: out.append("  %-9s %-4s %d signals, too few" % (name, how, len(L))); continue
            q = [g["day"] for g in L]; z = lambda k: 100 * np.array([g["out"][how][k] for g in L]); (p, pe), (a, ae) = mean_by_day(z("r0"), q), mean_by_day(z("r"), q); why = [g["out"][how]["parts"][-1][2] for g in L]; ok = np.array([not g["unsure"] for g in L]); b, be = mean_by_day(z("r0")[ok], np.array(q)[ok])
            out.append("  %-9s %-4s %5d signals: at perfect prices %+.2f%% (+/- %.2f%%), after costs %+.2f%% (+/- %.2f%%), stop %.1f%% away, %.0f%% won. Last sale: %s" % (name, how, len(L), p, pe, a, ae, 100 * np.mean([g["dist"] for g in L]), 100 * (z("r") > 0).mean(), ", ".join("%s %.0f%%" % (k, 100 * why.count(k) / len(why)) for k in sorted(set(why), key=lambda k: -why.count(k)))))
            soft = 100 * np.array([result(g["e"], g["out"][how]["parts"], g["hf"], stop=MEASURED) for g in L]); out.append("                 without the %.0f%% that touched the stop in the minute of the buy (nobody can tell from a candle which came first): %+.2f%% (+/- %.2f%%) at perfect prices, %+.2f%% after costs" % (100 * (~ok).mean(), b, be, z("r")[ok].mean()))
            out.append("                 if stops cost only the 0.59%% measured on K1's real stops: %+.2f%% after costs, and %+.2f%% without the unclear ones" % (soft.mean(), soft[ok].mean()))
    day = np.array([g["day"] for g in G]); L = filters(G); met = np.sum([m & known for _, m, known in L], 0)
    for how in EXITS:
        r = 100 * np.array([g["out"][how]["r"] for g in G]); out += ["", "HIS FILTERS ONE AT A TIME, all three setups, exit %s, after costs. A gap under 3 standard errors can be luck" % how, "  %-50s %-17s %-17s gap in standard errors" % ("", "met", "not met")]
        for name, m, known in L: a, b, z = gap(r[known], day[known], m[known]); out.append("  %-50s %+.2f%% (%5d)   %+.2f%% (%5d)   %+.1f  %s" % (name, a, (m & known).sum(), b, (~m & known).sum(), z, "better" if z >= 3 else "worse" if z <= -3 else "can't tell"))
        r0 = 100 * np.array([g["out"][how]["r0"] for g in G])
        for k in range(6, len(L) + 1):
            if (met >= k).sum() >= 30: (a, e), p = mean_by_day(r[met >= k], day[met >= k]), r0[met >= k].mean(); out.append("  meets %2d or more of the %d filters: %+.2f%% (+/- %.2f%%) after costs, %+.2f%% at perfect prices, %d signals" % (k, len(L), a, e, p, (met >= k).sum()))
    return "\n".join(out)


def main():
    days = R.sessions(); R.init(); R.MIN_T = MIN_T; t0 = time.time()
    with Pool(R.CPUS) as P:
        G = [g for L in P.imap(one_day, days, chunksize=8) for g in L]; print("  %d signals, %.0f s" % (len(G), time.time() - t0), file=sys.stderr, flush=True); T, T2 = versions(G)
        def rand(wf, picks):
            U = {}
            for L in P.imap(watched, [d for d in days if d >= "2019"], chunksize=16):
                for u in L: U.setdefault(u[0][:4], []).append(u)
            by = R.draws(wf, U.get, lambda t: t["tg"]); return sum(P.map(random_day, list(by.items()), chunksize=8))
        R.report("h1", T, T2, days, rand, ", %d signals" % len(G))
    print(notes(G, days)); pickle.dump(G, open(os.path.join(lab.DATA, "h1_signals.pkl"), "wb"))


if __name__ == "__main__": main()
