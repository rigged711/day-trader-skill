"""Round 3 on 2016-2024 (rules in PROTOCOL.md). Never loads the holdout.
  python3 run_round3.py k1      the flush candle, on real trade prints
  python3 run_round3.py k2      the coach picks flush candles
  python3 run_round3.py k3      the coach buys at any minute
  python3 run_round3.py k4      the coach shorts at any minute
  python3 run_round3.py k5      the waiting bid
  python3 run_round3.py k6      the coach places the bids"""
import json, os, pickle, sys, time, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, data_fetch as F, filings as FI, flush as FL, lab, market_calendar as cal, resting as RS
from stocks import SMALL_STOP, account
warnings.simplefilter("ignore")
W = {}; RUNS = 1000; MIN_T = 2.5; CPUS = int(os.environ.get("BOT_CPUS", 4)); FIRST = 2018          # first year with out-of-sample scores to compare against
EXTRA = ("second", "flush_depth", "stop_distance", "chase", "support", "leader", "minute_volume", "tries")


def sessions(final=False): return [d for d in map(str, np.load(lab.DATA + "/idx/SPY.npz")["days"]) if final or d < lab.HOLDOUT]


def load(d):
    if d in W.get("new", {}): return W["new"][d]                    # a paper-trading day (paper_small.py), built after its close
    if d >= lab.HOLDOUT and not W.get("final"): raise lab.HoldoutLocked(d)          # only replay.py --final opens it, once
    return FL.Day(d, F.movers(d))


def init(last=2024):
    if W.get("heat"): return
    W["b"] = json.load(open(C.SPREAD))["b"]; W["daily"] = {}; H = {}
    for y in range(2016, last + 1):
        o, h = pickle.load(open("%s/facts/%d.pkl" % (lab.DATA, y), "rb")); H.update(h)
        for (d, s), v in o.items(): W["daily"].setdefault(d, {})[s] = v
    S = sessions(last > 2024); W["heat"] = C.heat_before(H, S); W["who"], W["filed"], W["prev"] = pickle.load(open(lab.DATA + "/sec/cik.pkl", "rb")), pickle.load(open(lab.DATA + "/sec/filings.pkl", "rb")), dict(zip(S[1:], S))


def facts(d, day):
    """What the coach may see on day d."""
    filed = {}
    if W.get("prev", {}).get(d):
        closed = FI.minute(W["prev"][d], 330 + cal.close_minute(W["prev"][d])); y = int(d[:4])
        for s in day.names: filed[s] = FI.known(W["filed"].get(W["who"].get((s, str(y))) or W["who"].get((s, str(y - 1)))), d, closed)
    return C.facts(day, W["daily"].get(d, {}), W["heat"][d], filed)


def half(day, i, t):
    """Half the usual spread of stock i at minute t, from what was known a minute earlier."""
    i, t = np.asarray(i), np.asarray(t); return C.half(day.c[i, t - 1], np.array([np.nansum(day.v[a, b - 5:b] * day.c[a, b - 5:b]) for a, b in zip(i, t)]), t, W["b"])


# ---- K3 and K4: every moment, and what a trade from there would have made
def times(kind, day, end):
    """The stocks and minutes the coach looks at."""
    lo, hi, step = C.HOURS[kind]; k = np.arange(day.c.shape[1]); return np.nonzero(day.q & (day.v > 0) & ((k >= lo) & (k < min(hi, end - 5)) & ((k - lo) % step == 0))[None])


def moments(a):
    kind, d = a; day = load(d)
    if not day.n: return None
    side = 1 if kind == "k3" else -1; end = 330 + cal.close_minute(d) - 5; flats = {"2R": min(450, end) if side > 0 else end, "none": end}
    i, t = times(kind, day, end)
    if not len(i): return None
    hf = half(day, i, t); dist = np.array([C.risk(day, a, b, side) for a, b in zip(i, t)]); out = dict(d=np.array([d] * len(i)), s=np.array([day.names[a] for a in i], "U5"), i=i.astype(np.int16), t=t.astype(np.int16), X=facts(d, day)[i, t],
        dist=dist, hf=hf, e=day.o[i, t])
    for x in C.EXITS:
        R = [C.outcome(day.A[a], b, side, z, x, flats[x]) for a, b, z in zip(i, t, dist)]; r, xm, px, st = map(np.array, zip(*R))
        worse = np.where(st, SMALL_STOP * px / (1 - side * SMALL_STOP) / day.o[i, t], 0)                         # the stop's slip, once more
        out["r " + x] = r - C.costs(side, hf); out["r2 " + x] = r - worse - C.costs(side, hf, 2); out["x " + x] = xm.astype(np.int16); out["px " + x] = px; out["st " + x] = st
    return out


def played(a):
    """One day of one version: go through its moments in order, then the account's limits. Returns the trades at normal and at double costs."""
    kind, d, x, need, lo, hi = a; D, S = W["D"], W["S"][x]; side = 1 if kind == "k3" else -1; at = {(int(D["t"][n]), int(D["i"][n])): n for n in range(lo, hi) if S[n] > need}
    if not at: return [], []
    day = load(d); bars = {s: day.A[i] for i, s in enumerate(day.names)}; res = []
    for c in ("", "2"):
        def go(i, t):
            n = at[(t, i)]; z = float(D["dist"][n]); e = float(D["e"][n]); w = min(lab.RISK / z, FL.MAX_SHARE)
            return dict(day=d, s=str(D["s"][n]), k=t, x=int(D["x " + x][n]), side=side, e=e, px=float(D["px " + x][n]), stop=e * (1 - side * z), dist=z, w=w, cost=float(C.costs(side, D["hf"][n], 2 if c else 1)), r=float(w * D["r%s %s" % (c, x)][n]), stopped=bool(D["st " + x][n]), why="", score=float(S[n]))
        T = C.choose([(t, i, float(S[n])) for (t, i), n in at.items()], need, go); res.append(account(T, bars) if T else [])
    return res


def random_moments(a):
    kind, d, rows = a; day = load(d); side = 1 if kind == "k3" else -1; end = 330 + cal.close_minute(d) - 5; res = np.zeros(RUNS)
    for run, i, t, hf, dist, x, w in rows: res[run] += w * (C.outcome(day.A[i], t, side, dist, x, min(450, end) if x == "2R" and side > 0 else end)[0] - C.costs(side, hf))
    return res


# ---- K1 and K2: flush candles, from the prints
def candles(a):
    d, slip = a; p = "%s/prints/%s.pkl" % (lab.DATA, d); day = load(d); P = W.get("new prints", {}).get(d)
    if not day.n or (P is None and not os.path.exists(p)): return []
    P = P if P is not None else pickle.load(open(p, "rb")); X = facts(d, day); out = []; n = {}
    for i, j, _, _ in sorted(day.candles(), key=lambda c: c[1]):
        pr = P.get((day.names[i], j))
        if pr is None or not len(pr[0]): continue
        g = FL.play(day, i, j, pr, slip, float(half(day, [i], [j])[0]))
        if g is None: continue
        lev = max(day.l[i, j - 1], day.e9[i, j - 1]); g.update(day=d, i=i, X=np.concatenate([X[i, j], [g["ms"] / 1000, (g["stop"] + 0.01) / lev - 1, g["dist"], g["e"] / lev - 1, g["support"], g["leader"], g["shares"] / max(day.v[i, max(j - 10, 0):j].mean(), 1), n.get(i, 0)]]).astype(np.float32)); n[i] = n.get(i, 0) + 1; out.append(g)
    return out


def flush_trades(G, x, keep, c=""):
    """The trades of one version: up to 3 tries a stock, one position a stock at a time, then the account's limits."""
    by = {}; out = []
    for g in G:
        if keep(g): by.setdefault(g["day"], []).append(g)
    for d, L in by.items():
        def go(i, t): g = at[(t, i)]; o = g["out"][x]; w = FL.weight(g); return dict(day=d, s=g["s"], k=t, x=o["x"], side=1, e=g["e"], px=o["sold"][-1][1], stop=g["stop"], dist=g["dist"], w=w, cost=0.0, r=w * o["r" + c], stopped=o["sold"][-1][2].startswith("stop"), why=" + ".join(p[2] for p in o["sold"]), tg=x)
        at = {(g["t"], g["i"]): g for g in L}; out += account(C.choose([(t, i, 1.0) for t, i in at], 0.0, go))
    return out


def random_flush(a):
    d, rows, slip = a; day = load(d); end = min(FL.FLAT, 330 + cal.close_minute(d) - 5); res = np.zeros(RUNS)
    for run, i, t, hf, dist, x, w in rows:
        o = day.o[i, t]; e = o * (1 + hf); g = dict(e=e, trig=o, stop=e * (1 - dist)); sold, _ = FL.later(day.A[i], t - 1, g, x, [], 1.0, g["stop"], slip, end, hf); res[run] += w * FL.result(g, sold)
    return res


def watched(d):
    """Every minute K1 was waiting for a flush candle in: (day, stock, minute, half the spread)."""
    day = load(d)
    if not day.n: return []
    i, t = np.nonzero(day.trend & (day.v > 0)); k = (t >= FL.OPEN_AT) & (t < FL.NO_NEW); i, t = i[k], t[k]; return [(d, int(a), int(b), float(h)) for a, b, h in zip(i, t, half(day, i, t))] if len(i) else []


def draws(wf, pool_of, exit_of, seed=1):
    """Every real trade replaced by a random moment of the same year that the idea was watching, with the same stop distance, exit and size. {day: rows}"""
    rng = np.random.default_rng(seed); by = {}
    for t in wf:
        U = pool_of(t["day"][:4])
        for run, u in enumerate(rng.integers(0, len(U), RUNS).tolist()): d, i, k, h = U[u]; by.setdefault(d, []).append((run, i, k, h, t["dist"], exit_of(t), t["w"]))
    return by


def report(kind, R, R2, days, rand, notes=""):
    print("%s, tuning data %s to %s, %d sessions%s\n\nEVERY VERSION, %s-2024" % (kind.upper(), days[0], days[-1], len(days), notes, days[0][:4]))
    each = lambda T: "  average trade %+.2f%% of the money put in" % (100 * np.mean([t["r"] / t["w"] for t in T])) if T else ""
    for v in R: print(lab.line(" ".join(v), lab.metrics(lab.compound(R[v]), days)) + each(R[v]))
    wf, picks = lab.walk_forward(R, days); wfd = [d for d in days if d >= "2019"]
    print("\nWALK-FORWARD picks:", {y: " ".join(p) if p else None for y, p in picks.items()}); print(lab.line("walk-forward 2019-2024", lab.metrics(lab.compound(wf), wfd)) + each(wf))
    for y in lab.WF_YEARS: print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in wf if t["day"][:4] == str(y)]), [d for d in wfd if d[:4] == str(y)])))
    dbl = [t for y, p in picks.items() if p for t in R2[p] if t["day"][:4] == str(y)]; pct = float("nan")
    if wf: tot = rand(wf, picks); real = sum(t["r"] for t in wf); pct = 100 * float((tot < real).mean()); print("\nRANDOM ENTRIES (%d runs): real sum of returns %+.1f%%, random mean %+.1f%%, 95th percentile %+.1f%%, real beats %.1f%%" % (RUNS, 100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), pct))
    if wf: print("\nTWO-WEEK STRETCHES: %.0f%% of %d runs of 10 sessions ended in profit, typical %+.2f%%, worst %+.1f%% (after an average edge of zero it would be about half)" % ((lambda s: (100 * s[0], s[3], 100 * s[1], 100 * s[2]))(lab.stretches(wf, wfd))))
    print("\nPASS RULES")
    for name, v, ok in lab.grade(wf, R, wfd, days, dbl, pct, MIN_T): print("  %-34s %-18s %s" % (name, v, "PASS" if ok else "FAIL"))
    pickle.dump(dict(R=R, wf=wf, picks=picks), open(os.path.join(lab.DATA, kind + ".pkl"), "wb"))


def groups(name, s, r, year):
    """Did higher scores do better in years the model had never seen? Results after costs, as % of the money put in."""
    k = (year >= FIRST) & np.isfinite(s) & np.isfinite(r); s, r, y = s[k], r[k], year[k]; rank = np.zeros(len(s))
    for u in np.unique(y): m = y == u; rank[m] = s[m].argsort().argsort() / m.sum()
    out = ["%s, scores on unseen years: rank correlation %.3f" % (name, np.corrcoef(rank, r.argsort().argsort())[0, 1])]
    for a, b in ((0, .5), (.5, .9), (.9, .98), (.98, .995), (.995, 1.01)): m = (rank >= a) & (rank < b); out.append("  %5.1f%% to %5.1f%%  n=%7d  expected %+6.2f%%  got %+6.2f%%" % (100 * a, min(100 * b, 100), m.sum(), 100 * s[m].mean(), 100 * r[m].mean()))
    return "\n".join(out)


def score_by_year(X, Y, year, train, leaf):
    """Each year scored by models that saw only earlier years."""
    out = np.full(len(year), np.nan)
    for y in range(2017, 2025):
        te = year == y; tr = train & (year < y)
        if te.any(): out[te] = C.expect(C.learn(X[tr], Y[tr], leaf), X[te]); print("  model for %d: learned from %d moments" % (y, tr.sum()), file=sys.stderr, flush=True)
    return out


def run_moments(kind):
    days = sessions(); t0 = time.time()
    with Pool(CPUS, init) as P: L = [x for x in P.imap(moments, [(kind, d) for d in days], chunksize=8) if x]
    D = {k: np.concatenate([x[k] for x in L]) for k in L[0]}; del L; year = np.array([int(d[:4]) for d in D["d"]]); print("  %d moments, %.0f s" % (len(year), time.time() - t0), file=sys.stderr, flush=True)
    thin = (D["t"] % 3 == 0) if kind == "k3" else np.ones(len(year), bool); W["S"] = {x: score_by_year(D["X"], D["r " + x], year, thin, 200) for x in C.EXITS}; W["D"] = {k: v for k, v in D.items() if k != "X"}; init()
    cutd = np.concatenate([[0], np.nonzero(D["d"][1:] != D["d"][:-1])[0] + 1, [len(year)]]); parts = [(str(D["d"][a]), int(a), int(b)) for a, b in zip(cutd[:-1], cutd[1:])]; dev = [d for d in days if d >= str(FIRST)]; R, R2 = {}, {}
    with Pool(CPUS) as P:
        for v in C.GRID:
            rule, x = v; need = {y: C.bars_for(rule, W["S"][x][year == y - 1]) for y in range(FIRST, 2025)}; res = P.map(played, [(kind, d, x, need[int(d[:4])], a, b) for d, a, b in parts if d >= str(FIRST)], chunksize=16)
            R[v], R2[v] = [t for r in res for t in r[0]], [t for r in res for t in r[1]]
        def rand(wf, picks):
            ix = {y: np.nonzero(year == y)[0] for y in lab.WF_YEARS}; U = {str(y): [(str(D["d"][n]), int(D["i"][n]), int(D["t"][n]), float(D["hf"][n])) for n in np.random.default_rng(y).choice(ix[y], min(len(ix[y]), 60000), replace=False)] for y in ix}
            by = draws(wf, U.get, lambda t: picks[int(t["day"][:4])][1]); return sum(P.map(random_moments, [(kind, d, r) for d, r in by.items()], chunksize=8))
        report(kind, R, R2, dev, rand, ", %d moments scored" % (year >= FIRST).sum() + "".join("\n" + groups(x, W["S"][x], D["r " + x], year) for x in C.EXITS))
    pickle.dump(dict(S=W["S"], D=W["D"]), open(os.path.join(lab.DATA, kind + "_scores.pkl"), "wb"))


def flush_candles(days, P):
    """All signals, with stops after the entry minute filled worse by the average slip seen on real prints."""
    G = [g for L in P.imap(candles, [(d, SMALL_STOP) for d in days], chunksize=8) for g in L]; S = [1 - p[1] / p[3] for g in G for p in g["out"]["2R"]["sold"] if p[2] == "stop" and g["out"]["2R"]["x"] < g["j"] + 1]; slip = float(np.mean(S))
    return [g for L in P.imap(candles, [(d, slip) for d in days], chunksize=8) for g in L], slip, S


def run_flush(kind):
    days = sessions(); init()
    with Pool(CPUS) as P:
        G, slip, S = flush_candles(days, P); buy = np.array([g["e"] / g["trig"] - 1 for g in G]); notes = ", %d signals\nreal prints: buys filled %.2f%% over the signal price on average, stops sold %.2f%% under the stop (%d stops)" % (len(G), 100 * buy.mean(), 100 * slip, len(S)); R, R2 = {}, {}
        if kind == "k1":
            dev = days
            for v in FL.GRID: keep = lambda g: (v[0] == "any" or g["support"]) and (v[1] == "all" or g["leader"]); R[v], R2[v] = flush_trades(G, v[2], keep), flush_trades(G, v[2], keep, "2")
        else:
            X = np.stack([g["X"] for g in G]); year = np.array([int(g["day"][:4]) for g in G]); dev = [d for d in days if d >= str(FIRST)]
            for x in ("2R", "pieces"):
                sc = score_by_year(X, np.array([g["out"][x]["r"] for g in G]), year, np.ones(len(G), bool), 50)
                notes += "\n" + groups(x, sc, np.array([g["out"][x]["r"] for g in G]), year)
                for rule in ("profit", "top 2%"):
                    need = {y: C.bars_for(rule, sc[year == y - 1]) for y in range(FIRST, 2025)}; ok = {id(g) for g, s, y in zip(G, sc, year) if y >= FIRST and s > need[y]}; keep = lambda g: id(g) in ok; R[(rule, x)], R2[(rule, x)] = flush_trades(G, x, keep), flush_trades(G, x, keep, "2")
        def rand(wf, picks):
            U = {}
            for L in P.imap(watched, [d for d in days if d >= "2019"], chunksize=16):
                for u in L: U.setdefault(u[0][:4], []).append(u)
            by = draws(wf, U.get, lambda t: t["tg"]); return sum(P.map(random_flush, [(d, r, slip) for d, r in by.items()], chunksize=8))
        report(kind, R, R2, dev, rand, notes)
    pickle.dump(dict(G=G, slip=slip), open(os.path.join(lab.DATA, kind + "_signals.pkl"), "wb"))


# ---- K5: bids that are already waiting when the flush comes
def bids(d):
    """{version: trades of the day at normal costs}, {version: at double costs}."""
    day = load(d); end = 330 + cal.close_minute(d) - 5; h = lambda i, t: half(day, [i], [t])[0]; A, B = {}, {}
    for v in RS.GRID: T = RS.trades(day, v, end, h); A[v] = account(T) if T else []; B[v] = account([dict(t, r=t["r2"]) for t in T]) if T else []
    return A, B


def waiting(a):
    """The minutes in which a version had an order out: (day, stock, minute, half the spread)."""
    d, v = a; day = load(d)
    if not day.n: return []
    L, _ = RS.orders(day, v[0], v[1]); i, t = np.nonzero(~np.isnan(L) & (day.v > 0)); k = t < 330 + cal.close_minute(d) - 6; i, t = i[k], t[k]; return [(d, int(x), int(y), float(h)) for x, y, h in zip(i, t, half(day, i, t))] if len(i) else []


def random_bids(a):
    d, rows = a; day = load(d); end = 330 + cal.close_minute(d) - 5; res = np.zeros(RUNS)
    for run, i, t, hf, dist, up, w in rows: e = float(day.o[i, t]) * (1 + hf); res[run] += w * (RS.outcome(day.A[i], t, e, e * (1 - dist), e * (1 + up), end, hf, waited=False)[0] / e - 1)
    return res


def run_resting(kind):
    days = sessions(); init(); R, R2 = {v: [] for v in RS.GRID}, {v: [] for v in RS.GRID}
    with Pool(CPUS) as P:
        for A, B in P.imap(bids, days, chunksize=8):
            for v in RS.GRID: R[v] += A[v]; R2[v] += B[v]
        def rand(wf, picks):
            U = {}
            for L in P.imap(waiting, [(d, picks[int(d[:4])]) for d in days if d >= "2019" and picks[int(d[:4])]], chunksize=16):
                for u in L: U.setdefault(u[0][:4], []).append(u)
            by = draws(wf, U.get, lambda t: t["up"]); return sum(P.map(random_bids, list(by.items()), chunksize=8))
        why = lambda T: ", ".join("%s %.0f%%" % (x, 100 * np.mean([t["why"] == x for t in T])) for x in ("target", "stop", "time"))
        report(kind, {tuple(map(str, v)): T for v, T in R.items()}, {tuple(map(str, v)): T for v, T in R2.items()}, days, lambda wf, picks: rand(wf, {y: next((v for v in RS.GRID if tuple(map(str, v)) == p), None) for y, p in picks.items()}), "\nhow the trades end: " + "; ".join("%s: %s" % (" ".join(map(str, v)), why(T)) for v, T in R.items() if T))


# ---- K6: the coach places the bids
def bids_out(d):
    """Every minute in which a K5 bid could wait, what the coach may see then, and how it would have ended if it was hit."""
    day = load(d); end = 330 + cal.close_minute(d) - 5
    if not day.n: return None
    O = {k: RS.orders(day, k, "any") for k in RS.DEPTHS}; k = np.arange(day.c.shape[1]) < end - 1; i, t = np.nonzero(np.any([~np.isnan(L) for L, _ in O.values()], 0) & k)
    if not len(i): return None
    hf = half(day, i, t); out = dict(d=np.array([d] * len(i)), s=np.array([day.names[a] for a in i], "U5"), i=i.astype(np.int16), t=t.astype(np.int16), hf=hf, X=facts(d, day)[i, t])
    for z, (L, C_) in O.items():
        e = L[i, t]; D = C_[i, t] - e; hit = RS.fills(day, L)[i, t] & ~np.isnan(e); out["depth %s" % z] = (D / C_[i, t]).astype(np.float32); out["w %s" % z] = np.minimum(lab.RISK / (D / e), FL.MAX_SHARE).astype(np.float32); out["hit %s" % z] = hit
        for b in RS.BACKS:
            r, r2, x, st = (np.full(len(i), np.nan, np.float32) for _ in range(4))
            for n in np.nonzero(hit)[0]: g = RS.one(day, i[n], t[n], float(e[n]), float(D[n]), b, end, float(hf[n])); r[n], r2[n], x[n], st[n] = g["r"] / g["w"], g["r2"] / g["w"], g["x"], g["stopped"]
            for name, v in (("r", r), ("r2", r2), ("x", x), ("st", st)): out["%s %s %s" % (name, z, b)] = v
    return out


def coached(a):
    """One day of one K6 version, at normal and at double costs."""
    d, z, b, need, lo, hi = a; D, S = W["D"], W["S"][(z, b)][lo:hi]; g = lambda k: D[k][lo:hi]; v = "%s %s" % (z, b)
    if not (S > need).any(): return [], []
    hit, x, st, i, t, w = g("hit %s" % z), g("x " + v), g("st " + v), g("i"), g("t"), g("w %s" % z); n = RS.placed([(int(t[m]), int(i[m]), float(S[m]), float(w[m]), int(x[m]) if hit[m] else None, bool(st[m] == 1)) for m in range(hi - lo)], need); day = load(d); end = 330 + cal.close_minute(d) - 5
    L, C_ = RS.orders(day, z, "any"); T = [dict(RS.one(day, int(i[m]), int(t[m]), float(L[i[m], t[m]]), float(C_[i[m], t[m]] - L[i[m], t[m]]), b, end, float(g("hf")[m])), score=float(S[m])) for m in n]
    return account(T) if T else [], account([dict(q, r=q["r2"]) for q in T]) if T else []


def run_coached(kind):
    days = sessions(); t0 = time.time()
    with Pool(CPUS, init) as P: L = [x for x in P.imap(bids_out, days, chunksize=8) if x]
    D = {k: np.concatenate([x.pop(k) for x in L]) for k in list(L[0])}; del L; X = D.pop("X"); year = np.array([int(d[:4]) for d in D["d"]]); print("  %d bids, %d hit, %.0f s" % (len(year), sum(D["hit %s" % z].sum() for z in RS.DEPTHS), time.time() - t0), file=sys.stderr, flush=True)
    S, notes = {}, ", %d waiting bids scored" % (year >= FIRST).sum()
    for z in RS.DEPTHS:
        A = np.concatenate([X, D["depth %s" % z][:, None]], 1); real = np.isfinite(A[:, -1])
        for b in RS.BACKS: y = D["r %s %s" % (z, b)]; s = np.full(len(year), np.nan); s[real] = score_by_year(A[real], y[real], year[real], np.isfinite(y[real]), 200); S[(z, b)] = s; notes += "\n" + groups("%s down, %s back, bids that were hit" % (z, b), s, y, year)
        del A
    W["S"], W["D"] = S, D; init(); cutd = np.concatenate([[0], np.nonzero(D["d"][1:] != D["d"][:-1])[0] + 1, [len(year)]]); parts = [(str(D["d"][a]), int(a), int(b)) for a, b in zip(cutd[:-1], cutd[1:])]; R, R2 = {}, {}
    with Pool(CPUS) as P:
        for z in RS.DEPTHS:
            for b in RS.BACKS:
                for rule in ("profit", "top 2%"):
                    last = lambda y: (lambda s: s[np.isfinite(s)])(S[(z, b)][year == y - 1]); need = {y: C.bars_for(rule, last(y)) for y in range(FIRST, 2025)}; res = P.map(coached, [(d, z, b, need[int(d[:4])], lo, hi) for d, lo, hi in parts if d >= str(FIRST)], chunksize=16)
                    v = (str(z), str(b), rule); R[v], R2[v] = [t for r in res for t in r[0]], [t for r in res for t in r[1]]
        def rand(wf, picks):
            U = {}
            for L in P.imap(waiting, [(d, (float(picks[int(d[:4])][0]), "any", 1.0)) for d in days if d >= "2019" and picks[int(d[:4])]], chunksize=16):
                for u in L: U.setdefault(u[0][:4], []).append(u)
            by = draws(wf, U.get, lambda t: t["up"]); return sum(P.map(random_bids, list(by.items()), chunksize=8))
        report(kind, R, R2, [d for d in days if d >= str(FIRST)], rand, notes)
    pickle.dump(dict(S=S, D=D), open(os.path.join(lab.DATA, kind + "_scores.pkl"), "wb"))


if __name__ == "__main__": (run_flush if sys.argv[1] in ("k1", "k2") else run_resting if sys.argv[1] == "k5" else run_coached if sys.argv[1] == "k6" else run_moments)(sys.argv[1])
