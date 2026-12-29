"""Round 7, M1 to M3: three setups from Momentum's articles that no earlier round tested (rules and reasons in PROTOCOL.md). Never loads the holdout.
  python3 articles.py count      how many signals there are, no results
  python3 articles.py m1         after a trading pause (long)
  python3 articles.py m2         the wick, his trigger (long)
  python3 articles.py m3         the failed bounce (short)
Minutes are counted from 4:00 ET, so 9:30 is 330. A signal is read when a candle has closed, and the order goes in at the open of the next minute."""
import itertools, json, os, pickle, sys, time, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, flush as FL, his_way as H, lab, market_calendar as cal, pauses as PA, regsho, run_round3 as R, run_round4 as R4, signs as SG
from stocks import SMALL_STOP, account
warnings.simplefilter("ignore")
EPS, MIN_T, CHASE = FL.EPS, 3.0, 0.02
LATE = {"m1": 660, "m2": 420, "m3": 420}                          # no buy or short from this minute on: 15:00, 11:00, 11:00


def split(L, free_after=lambda t: t["x"]):
    """One trade a stock at a time, 3 tries a stock, in time order."""
    free, n, out = {}, {}, []
    for t in sorted(L, key=lambda t: (t["k"], t["s"])):
        if t["k"] <= free.get(t["s"], -1) or n.get(t["s"], 0) >= FL.TRIES: continue
        out.append(t); free[t["s"]] = free_after(t); n[t["s"]] = n.get(t["s"], 0) + 1
    return out


def plain(g, o, w, c="r"):
    """A signal as a trade for the account."""
    return dict(day=g["day"], s=g["s"], k=g["k"], x=o["x"], side=-1 if g.get("short") else 1, e=g["e"], px=o["px"], stop=o.get("stop", g.get("stop")), dist=o.get("dist", g.get("dist")), w=w, r=w * o[c], stopped=o.get("stopped", o.get("why") == "stop"), why=o.get("why", ""))


def booked(day, T): return account(T, {s: day.A[i] for i, s in enumerate(day.names)}) if T else []


def pool(day, d, on, minutes):
    """The minutes random entries may use."""
    ok = np.zeros(day.c.shape[1], bool); ok[list(minutes)] = True; i, t = np.nonzero(on & ok); return [(d, int(a), int(b), float(h)) for a, b, h in zip(i, t, R.half(day, i, t))] if len(i) else []


# ---- M1: after a pause
WAIT, DIP, NEAREST, FARTHEST, BLIND = 15, 0.01, 0.03, 0.15, 0.10
QUICK = {"quick": (1, 10), "2R": (2, 30)}                         # target in times the risk, minutes until everything is sold
GRID1 = list(itertools.product(("up", "down"), ("first tick", "reclaim"), QUICK)); WIDER = 2.4                   # after a pause the spread is 2.1 to 2.5 times as wide as just before it (results/pause_spread.txt)


def reopened(day, i, end):
    """[(minute of the buy, way the price was going before the pause, how, price before costs, stop, minute it reopened, last minute before the pause)] of one stock."""
    out = []; o, h, l, c, v = (getattr(day, k)[i] for k in "ohlcv")
    for a, t, move in PA.on_list(day, i, end):
        if t >= LATE["m1"]: continue
        way = "up" if move > 0 else "down"; out.append((t, way, "first tick", float(o[t]), float(o[t] * (1 - BLIND)), t, a)); low, quiet = np.inf, 0
        for m in range(t, min(t + WAIT, end - 1)):
            if not v[m] > 0:
                quiet += 1
                if quiet >= PA.SILENT: break                      # paused again
                continue
            quiet = 0; low = min(low, l[m])
            if low <= o[t] * (1 - DIP) + EPS and c[m] > o[t] + EPS:
                e = float(o[m + 1]); stop = min(float(low) - 0.01, e * (1 - NEAREST))
                if v[m + 1] > 0 and m + 1 < LATE["m1"] and stop < e <= c[m] * (1 + CHASE) + EPS and (e - stop) / e <= FARTHEST + EPS: out.append((m + 1, way, "reclaim", e, stop, t, a))
                break
    return out


def timed(A, t, e, stop, target, end):
    """(price before costs, minute, why). The stop first, also in the minute of the buy; the target from the next minute on; at `end` out at the first price from then on."""
    for m in range(t, end):
        if not A[m, 4] > 0: continue
        if A[m, 2] <= stop + EPS: return float(stop if m == t else min(stop, A[m, 0])), m, "stop"
        if m > t and A[m, 1] >= target + 0.01 - EPS: return float(max(target, A[m, 0])), m, "target"
    n = H.sale(A[:, 4], end); return float(A[n, 0]), n, "time"


def paid(e, px, why, buy, sell, c=1.0):
    """The result as a share of the money put in. buy, sell: half the spread at the way in and out; a stop costs 1% more; a target is a waiting order and pays no spread. c: 0 perfect prices, 2 double costs."""
    return px * (1 - c * {"target": 0.0, "time": sell, "stop": SMALL_STOP + sell}[why]) / (e * (1 + c * buy)) - 1


def m1_day(d):
    """([every signal of the day with both results], {version: trades}, {version: trades at double costs})"""
    day = R.load(d); out = []
    if not day.n: return out, {}, {}
    end = 330 + cal.close_minute(d) - 5
    for i in range(day.n):
        for t, way, how, e, stop, back, a in reopened(day, i, end):
            hf = float(R.half(day, [i], [a + 1])[0]); dist = (e - stop) / e; w = min(lab.RISK / dist, FL.MAX_SHARE); g = dict(day=d, s=day.names[i], i=i, k=t, way=way, how=how, e=e, stop=stop, dist=dist, w=w, side=1, hf=hf, back=back, out={}, up=bool(day.c[i, a] > day.vw[i, a]))
            for x, (r, m) in QUICK.items():
                px, at, why = timed(day.A[i], t, e, stop, e + r * (e - stop), min(t + m, end)); g["out"][x] = dict(px=px, x=at, why=why, r0=paid(e, px, why, 0, 0, 0), r=paid(e, px, why, hf * WIDER, hf * WIDER), r2=paid(e, px, why, hf * WIDER, hf * WIDER, 2.0))
            out.append(g)
    def trades(v, c): return booked(day, split([dict(plain(g, g["out"][v[2]], g["w"], "r2" if c == 2 else "r"), cost=2 * hf_ * WIDER * c, tg=v[2]) for g in out if (g["way"], g["how"]) == v[:2] for hf_ in (g["hf"],)]))
    return out, {v: trades(v, 1) for v in GRID1}, {v: trades(v, 2) for v in GRID1}


def watched1(d):
    """Every minute from 9:31 to 14:59 in which a stock on the list traded: (day, stock, minute, half the spread)."""
    day = R.load(d); return pool(day, d, day.q & (day.v > 0), range(331, min(LATE["m1"], 330 + cal.close_minute(d) - 6))) if day.n else []


def random1(a):
    d, rows = a; day = R.load(d); end = 330 + cal.close_minute(d) - 5; res = np.zeros(R.RUNS)
    for run, i, t, hf, dist, x, w in rows: e = float(day.o[i, t]); r, m = QUICK[x]; px, _, why = timed(day.A[i], t, e, e * (1 - dist), e * (1 + r * dist), min(t + m, end)); res[run] += w * paid(e, px, why, hf, hf)
    return res


# ---- M2: the wick
TOUCH, RANGE, FIRST2, FLAT2, NEAREST2, FARTHEST2, SLOW = 0.003, 0.01, 335, 450, 0.01, 0.15, 30
CHECK = dict(spread=0.20, held=0.84, wicks=0.0075); ENOUGH = 4   # his checklist: the whole spread at most a fifth of the stop, yesterday's gainers closed at 84% of their highs or better, small upper wicks
CHARTS = {"1-minute": 1, "5-minute": 5}; GRID2 = list(itertools.product(CHARTS, ("every stock", "his checks"), ("2R", "his")))


def wick(q):
    """[stock, candle]: a candle that dipped to the 9 EMA or VWAP and came back: the wick under it is at least half of it and twice its body, it closed over the line, and the chart is on the front side."""
    with np.errstate(all="ignore"):
        o, h, l, c = (q[k] for k in "ohlc"); rng, body, low = h - l, np.abs(c - o), np.minimum(o, c) - l; ok = (low >= 2 * body - EPS) & (low >= rng / 2 - EPS) & (rng >= RANGE * c - EPS)
        line = sum(((l <= x * (1 + TOUCH) + EPS) & (c > x)).astype(int) for x in (q["e9"], q["vw"])) > 0; return ok & line & (q["e9"] > q["e20"]) & (c > q["vw"])


def wicks(day, n):
    """[(minute of the buy, stock, price before costs, stop)]: the next open after a wick candle, with the stop a cent under the wick."""
    if not day.n: return []
    q = SG.candles(day, n); W = wick(q); out = []
    for i, k in zip(*np.nonzero(W)):
        t = (k + 1) * n
        if k * n < FIRST2 or t >= LATE["m2"] or not (day.q[i, t] and day.v[i, t] > 0): continue
        e = float(day.o[i, t]); stop = min(float(q["l"][i, k]) - 0.01, e * (1 - NEAREST2))
        if q["l"][i, k] - 0.01 + EPS < e <= q["c"][i, k] * (1 + CHASE) + EPS and (e - stop) / e <= FARTHEST2 + EPS: out.append((int(t), int(i), e, stop))
    return out


F = {x: i for i, x in enumerate(C.NAMES)}
def checks(x, up5, hf, dist):
    """His five checks at one moment, each True or False. x: the coach's facts; up5: is the 9 EMA over the 20 on the 5-minute chart. A company the SEC list doesn't know fails the second one."""
    f = lambda k: x[F[k]]; return (bool(up5), bool(f("offers30") == 0 and f("effect90") == 0 and not f("since_register") < 90), bool(2 * hf <= CHECK["spread"] * dist + 1e-12), bool(f("yesterday_held") >= CHECK["held"]), bool(f("upper5") <= CHECK["wicks"]))


def follow(A, t, e, stop, how, top, n=1, flat=FLAT2, slow=SLOW):
    """The trade on his chart, bought at price e at the start of minute t. Like his_way.follow, but managed on candles of n minutes, and with his exits everything is sold when nothing could be sold at a profit within 30 minutes."""
    goal = e + 2 * (e - stop) if how == "2R" else H.level(e, e - stop, top); sold, left, now, tail = [], 1.0, stop, False; w = A[t - n:t]; w = w[w[:, 4] > 0]; ph = float(w[:, 1].max()) if len(w) else np.inf
    for m in range(t, flat):
        o, h, l, c, v = A[m].tolist()
        if v > 0:
            if tail: return sold + [(left, o, "topping tail")], m
            if how == "his" and left == 1 and m >= t + slow: return [(1.0, o, "30 minutes")], m
            if l <= now + EPS: return sold + [(left, now if m == t else min(now, o), "stop" if now < e - EPS else "stop at entry" if now <= e + EPS else "trailing stop")], m
            if m > t and left == 1 and h >= goal + 0.01 - EPS:
                if how == "2R": return [(1.0, max(goal, o), "target")], m
                sold, left = [(0.5, max(goal, o), "first level")], 0.5
        if how == "his" and (m - t) % n == n - 1:
            w = A[m - n + 1:m + 1]; w = w[w[:, 4] > 0]
            if not len(w): continue
            ch, cl, cc = float(w[:, 1].max()), float(w[:, 2].min()), float(w[-1, 3])
            if ch > ph + EPS and cc > e + EPS: now = max(now, e)
            if left < 1: now = max(now, cl - 0.01)
            tail = ch > top + EPS and ch > cl + EPS and cc <= cl + (ch - cl) / 3 + EPS; top = max(top, ch); ph = ch
    k = H.sale(A[:, 4], flat); return sold + [(left, float(A[k, 0]), "time")], k


def result(e, parts, hf, c=1.0):
    """As in round 6: limit sells pay no spread, market sells half of it, stops 1% more."""
    cost = {"target": 0.0, "first level": 0.0, "topping tail": hf, "time": hf, "30 minutes": hf}; return sum(w * p * (1 - c * cost.get(why, SMALL_STOP + hf)) for w, p, why in parts) / (e * (1 + c * hf)) - 1


def m2_day(d):
    day = R.load(d); out = []; S = {n: wicks(day, n) for n in CHARTS.values()}
    if not any(S.values()): return out, {}, {}
    H.look(day); X = R.facts(d, day); q = SG.candles(day, 5); trend = q["e9"] > q["e20"]
    for n, L in S.items():
        if not L: continue
        for (t, i, e, stop), hf in zip(L, map(float, R.half(day, [x[1] for x in L], [x[0] for x in L]))):
            g = dict(day=d, s=day.names[i], i=i, t=t, n=n, e=e, stop=stop, dist=(e - stop) / e, hf=hf, usd=float(day.usd[i, t - 1]), check=checks(X[i, t], trend[i, t // 5 - 1], hf, (e - stop) / e), unsure=bool(day.l[i, t] <= stop + EPS), out={})
            for how in ("2R", "his"): parts, x = follow(day.A[i], t, e, stop, how, float(day.top[i, t - 1]), n); g["out"][how] = dict(x=x, parts=parts, r0=result(e, parts, hf, 0), r=result(e, parts, hf), r2=result(e, parts, hf, 2))
            out.append(g)
    trades = lambda v, c: H.account([g for g in out if g["n"] == CHARTS[v[0]] and (v[1] == "every stock" or sum(g["check"]) >= ENOUGH)], v[2], c)
    return out, {v: trades(v, "r") for v in GRID2}, {v: trades(v, "r2") for v in GRID2}


def watched2(d):
    """Every minute from 9:40 to 10:59 in which a stock on the list was on the front side."""
    day = R.load(d); return pool(day, d, day.trend & (day.v > 0), range(340, LATE["m2"])) if day.n else []


def random2(a):
    d, rows = a; day = H.look(R.load(d)); res = np.zeros(R.RUNS)
    for run, i, t, hf, dist, (how, n), w in rows: e = float(day.o[i, t]); res[run] += w * result(e, follow(day.A[i], t, e, e * (1 - dist), how, float(day.top[i, t - 1]), n)[0], hf)
    return res


# ---- M3: the failed bounce
REACH, UNDER, FIRST3 = 0.01, 0.03, 335
GRID3 = list(itertools.product(("any volume", "more volume"), ("bounce", "day high"), C.EXITS))


def rejection(q):
    """[stock, candle]: a red 5-minute candle that got to within 1% of VWAP or over it, and closed under it in its lower half."""
    with np.errstate(all="ignore"): h, l, c = q["h"], q["l"], q["c"]; return (h >= (1 - REACH) * q["vw"] - EPS) & (c < q["vw"]) & (c < q["o"]) & (c <= l + (h - l) / 2 + EPS)


def bounces(day):
    """[(minute of the short, stock, more volume than the candle before?, high of the bounce or VWAP)]"""
    if not day.n: return []
    q = SG.candles(day, 5); J = rejection(q); H5, V = np.where(np.isnan(q["h"]), -np.inf, q["h"]), q["v"]; top = np.maximum.accumulate(H5, 1); out = []
    with np.errstate(all="ignore"): back = J & (q["e9"] < q["e20"])
    for i, k in zip(*np.nonzero(back)):
        t = (k + 1) * 5
        if k * 5 < FIRST3 or t >= LATE["m3"] or not (day.q[i, t] and day.v[i, t] > 0): continue
        hi = float(H5[i, k - 2:k + 1].max())
        if hi <= (1 - UNDER) * top[i, k] + EPS: out.append((int(t), int(i), bool(V[i, k] > V[i, k - 1]), max(hi, float(q["vw"][i, k]))))
    return out


def m3_day(d):
    day = R.load(d); L = bounces(day); out = []
    if not L: return out, {}, {}
    no = R4.blocked_day((d, [day.names[i] for _, i, _, _ in L], [t for t, _, _, _ in L])); end = 330 + cal.close_minute(d) - 5; hf = R.half(day, [i for _, i, _, _ in L], [t for t, _, _, _ in L])
    for (t, i, more, hi), b, h in zip(L, no, map(float, hf)):
        if b: continue
        e = float(day.o[i, t]); g = dict(day=d, s=day.names[i], i=i, k=t, short=True, more=more, e=e, hf=h, out={})
        for stop in ("bounce", "day high"):
            dist = float(np.clip((hi + 0.01) / e - 1, 0.05, 0.25)) if stop == "bounce" else C.risk(day, i, t, -1)
            for x in C.EXITS: r, at, px, st = C.outcome(day.A[i], t, -1, dist, x, end); worse = SMALL_STOP * px / (1 + SMALL_STOP) / e if st else 0.0; g["out"][(stop, x)] = dict(dist=dist, stop=e * (1 + dist), r0=r + worse, r=r - C.costs(-1, h), r2=r - worse - C.costs(-1, h, 2), x=at, px=px, stopped=st)
        out.append(g)
    trades = lambda v, c: booked(day, split([dict(plain(g, g["out"][v[1:]], min(lab.RISK / g["out"][v[1:]]["dist"], FL.MAX_SHARE), "r2" if c == 2 else "r"), cost=C.costs(-1, g["hf"], c), tg=v[2]) for g in out if v[0] == "any volume" or g["more"]]))
    return out, {v: trades(v, 1) for v in GRID3}, {v: trades(v, 2) for v in GRID3}


def watched3(d):
    """Every fifth minute from 9:40 to 10:55 in which a stock on the list could be shorted."""
    day = R.load(d); L = pool(day, d, day.q & (day.v > 0), range(340, LATE["m3"], 5)) if day.n else []
    return [x for x, b in zip(L, R4.blocked_day((d, [day.names[x[1]] for x in L], [x[2] for x in L]))) if not b] if L else []


def random3(a): return R.random_moments(("k4",) + a)


# ---- counting, before any result
def count_day(d):
    day = R.load(d); y = d[:4]; out = []
    if not day.n: return out
    end = 330 + cal.close_minute(d) - 5; out += [("m1 %s %s" % x[1:3], y) for i in range(day.n) for x in reopened(day, i, end)]; X = None; trend = None
    for n in (1, 5):
        L = wicks(day, n)
        if not L: continue
        if X is None: X = R.facts(d, day); q = SG.candles(day, 5); trend = q["e9"] > q["e20"]
        for (t, i, e, stop), hf in zip(L, map(float, R.half(day, [x[1] for x in L], [x[0] for x in L]))):
            out.append(("m2 %d minute, every stock" % n, y))
            if sum(checks(X[i, t], trend[i, t // 5 - 1], hf, (e - stop) / e)) >= ENOUGH: out.append(("m2 %d minute, his checks" % n, y))
    L = bounces(day)
    if L: out += [("m3 " + k, y) for (_, _, s, _), b in zip(L, R4.blocked_day((d, [day.names[i] for _, i, _, _ in L], [t for t, _, _, _ in L]))) if not b for k in (("any volume", "more volume") if s else ("any volume",))]
    return out


def lists():
    """The threshold lists (from 2018 on) and yesterday's lows, for the short-sale checks."""
    R.W["lists"] = pickle.load(open(regsho.PATH, "rb")); R.W["yesterday"] = R4.yesterday(range(2016, 2025))


def count():
    import collections
    R.init(); lists()
    with Pool(R.CPUS) as P: N = collections.Counter(x for l in P.imap(count_day, R.sessions(), chunksize=16) for x in l)
    years = [str(y) for y in range(2016, 2025)]; print("%-30s %7s  %s" % ("signals", "all", "  ".join(years)))
    for k in sorted({k for k, _ in N}): print("%-30s %7d  %s" % (k, sum(N[(k, y)] for y in years), "  ".join("%4d" % N[(k, y)] for y in years)))


# ---- the report
IDEAS = dict(m1=(GRID1, m1_day, watched1, random1, lambda v: v[2]), m2=(GRID2, m2_day, watched2, random2, lambda v: (v[2], CHARTS[v[0]])), m3=(GRID3, m3_day, watched3, random3, lambda v: v[2]))


def line(name, G, get, dist):
    """Every signal of a kind as one trade: average at perfect prices and after costs with its 95% range, how often it wins."""
    if len(G) < 30: return "  %-44s %5d signals, too few" % (name, len(G))
    q = [g["day"] for g in G]; z = lambda k: 100 * np.array([get(g)[k] for g in G]); (p, pe), (a, ae) = H.mean_by_day(z("r0"), q), H.mean_by_day(z("r"), q)
    return "  %-44s %5d signals: at perfect prices %+.2f%% (+/- %.2f%%), after costs %+.2f%% (+/- %.2f%%), %.0f%% won, stop %.1f%% away" % (name, len(G), p, pe, a, ae, 100 * (z("r") > 0).mean(), 100 * np.mean([dist(g) for g in G]))


def described(kind, G):
    out = ["", "EVERY SIGNAL AS ONE TRADE, in % of the money put in (+/- is the 95% range)"]
    if kind == "m1": out += [line(" ".join(v), [g for g in G if (g["way"], g["how"]) == v[:2]], lambda g: g["out"][v[2]], lambda g: g["dist"]) for v in GRID1]
    if kind == "m2":
        out += [line(" ".join(v), [g for g in G if g["n"] == CHARTS[v[0]] and (v[1] == "every stock" or sum(g["check"]) >= ENOUGH)], lambda g: g["out"][v[2]], lambda g: g["dist"]) for v in GRID2]
        out += [line("%s all 5 checks %s" % (c, how), [g for g in G if g["n"] == n and all(g["check"])], lambda g: g["out"][how], lambda g: g["dist"]) for c, n in CHARTS.items() for how in ("2R", "his")]
        out += [line("%s %s, clear candles only" % (c, how), [g for g in G if g["n"] == n and not g["unsure"]], lambda g: g["out"][how], lambda g: g["dist"]) for c, n in CHARTS.items() for how in ("2R", "his")]
    if kind == "m3": out += [line(" ".join(v), [g for g in G if v[0] == "any volume" or g["more"]], lambda g: g["out"][v[1:]], lambda g: g["out"][v[1:]]["dist"]) for v in GRID3]
    return "\n".join(out)


def run(kind):
    grid, one, watch, chance, exit_ = IDEAS[kind]; days = R.sessions(); R.init(); R.MIN_T = MIN_T; t0 = time.time()
    if kind == "m3": lists()
    with Pool(R.CPUS) as P:
        L = P.map(one, days, chunksize=8); G = [g for x in L for g in x[0]]; T, T2 = ({v: [t for x in L for t in x[k].get(v, ())] for v in grid} for k in (1, 2)); print("  %d signals, %.0f s" % (len(G), time.time() - t0), file=sys.stderr, flush=True)
        def rand(wf, picks):
            U = {}
            for l in P.imap(watch, [d for d in days if d >= "2019"], chunksize=16):
                for u in l: U.setdefault(u[0][:4], []).append(u)
            by = R.draws(wf, U.get, lambda t: exit_(picks[int(t["day"][:4])])); return sum(P.map(chance, list(by.items()), chunksize=8))
        R.report(kind, T, T2, days, rand, ", %d signals" % len(G))
    print(described(kind, G)); pickle.dump(G, open(os.path.join(lab.DATA, kind + "_signals.pkl"), "wb"))


def m1(): run("m1")
def m2(): run("m2")
def m3(): run("m3")


if __name__ == "__main__": globals()[sys.argv[1]]()
