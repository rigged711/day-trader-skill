"""Round 7, M4 and M5 on 2016-2024 (rules in PROTOCOL.md): F1's and K6's models again, with Momentum's signs as extra facts and scored in units of risk. Never loads the holdout.
  python3 run_round7.py m4        the best shorts, second edition (needs signs.py past, fails.py build and regsho.py fetch first)
  python3 run_round7.py m5        the waiting bids, second edition
  python3 run_round7.py real      M4's trades again, with the real trades of every entry and exit (downloads, needs ALPACA_HDR)
  python3 run_round7.py tape      M5's version with the best Sharpe as its paper account trades it: a buy counts only when the exchange tape shows it was filled (downloads)"""
import itertools, os, pickle, sys, time, warnings
from multiprocessing import Pool
import numpy as np
import articles as AR, coach as C, flush as FL, lab, late_reports as LR, market_calendar as cal, resting as RS, run_round3 as R, run_round4 as R4, signs as SG
warnings.simplefilter("ignore")
MIN_T, CUT, TOPS = 3.0, 3.0, (1, 2, 4); C.HOURS["m4"] = (260, 660, 5)                 # every fifth minute from 8:20 to 15:00
UNITS, FROM = ("percent", "risk"), {"from 9:30": 330, "from 8:20": 260}; GRID4 = list(itertools.product(UNITS, FROM, ["top %d%%" % t for t in TOPS])); LAST = 420
DEPTHS = (2.5, 4.0); GRID5 = list(itertools.product(map(str, DEPTHS), map(str, RS.BACKS), ["top %d%%" % t for t in TOPS])); W = {}


def init():
    """Everything the facts need: round 3's files, each mover's own past, and undelivered shares."""
    R.init(); W["past"] = {}
    for y in range(2016, 2025): W["past"].update(pickle.load(open("%s/facts/past_%d.pkl" % (lab.DATA, y), "rb")))
    W["fails"] = pickle.load(open(lab.DATA + "/sec/fails.pkl", "rb")); AR.lists()


def signs(d, day): return SG.signs(day, d, W["past"].get(d), {s: (np.nan, W["fails"].get(s)) for s in day.names}, R.W["b"])


def in_risk(r, dist):
    """A result (share of the money put in) in units of what the account risks on a trade, cut at 3 times the risk either way. Divided by 6, so the coach's own cut at half a unit leaves it alone."""
    return np.clip(r * np.minimum(lab.RISK / dist, FL.MAX_SHARE) / lab.RISK, -CUT, CUT) / (2 * CUT)


def shorts(d):
    """K4's moments of a day plus those before the open, with his signs next to the coach's facts, and whether the stock could be shorted."""
    m = R.moments(("m4", d))
    if m is None: return None
    m["X"] = np.concatenate([m["X"], signs(d, R.load(d))[m["i"], m["t"]]], 1); m["block"] = R4.blocked_day((d, m["s"], m["t"])); return m


def bids(d):
    m = R.bids_out(d)
    if m is None: return None
    m["X"] = np.concatenate([m["X"], signs(d, R.load(d))[m["i"], m["t"]]], 1); return m


def together(one, days):
    """All days in one table. The facts apart, because they are big."""
    with Pool(R.CPUS) as P: L = [x for x in P.imap(one, days, chunksize=8) if x]
    D = {k: np.concatenate([x.pop(k) for x in L]) for k in list(L[0])}; X = D.pop("X"); cut = np.concatenate([[0], np.nonzero(D["d"][1:] != D["d"][:-1])[0] + 1, [len(D["d"])]])
    return D, X, np.array([int(d[:4]) for d in D["d"]]), [(str(D["d"][a]), int(a), int(b)) for a, b in zip(cut[:-1], cut[1:])]


def bar(s, year, y, top):
    """The score a moment of year y needs: the best `top` percent of the year before."""
    a = s[year == y - 1]; return float(np.percentile(a[np.isfinite(a)], 100 - top))


def percent_of(v): return int(v[-1][4:-1])


def m4():
    days = R.sessions(); t0 = time.time(); init(); dev = [d for d in days if d >= str(R.FIRST)]; D, X, year, parts = together(shorts, days); ok = D["block"] == 0; print("  %d moments, %.0f s" % (len(year), time.time() - t0), file=sys.stderr, flush=True)
    Y = dict(percent=D["r 2R"], risk=in_risk(D["r 2R"], D["dist"])); S = {u: R.score_by_year(X, Y[u], year, np.ones(len(year), bool), 200) for u in UNITS}; del X; R.W["D"], R.W["S"] = D, {}; need, live = {}, year >= R.FIRST; T1, T2 = {}, {}
    pickle.dump(dict(S=S, D=D), open(lab.DATA + "/m4_scores.pkl", "wb")); print("  scored, %.0f s" % (time.time() - t0), file=sys.stderr, flush=True)
    for u, h in itertools.product(UNITS, FROM):
        k = u + " " + h; seen = D["t"] >= FROM[h]; R.W["S"][k] = np.where(seen & ok & (D["t"] < LAST), S[u], -np.inf)
        for f in ("r", "r2", "x", "px", "st"): D["%s %s" % (f, k)] = D[f + " 2R"]
        for v in GRID4:
            if v[:2] == (u, h): need[v] = {y: bar(np.where(seen, S[u], np.nan), year, y, percent_of(v)) for y in range(R.FIRST, 2025)}
    with Pool(R.CPUS) as P:
        for v in GRID4: res = P.map(R.played, [("m4", d, v[0] + " " + v[1], need[v][int(d[:4])], a, b) for d, a, b in parts if d >= str(R.FIRST)], chunksize=16); T1[v], T2[v] = [t for r in res for t in r[0]], [t for r in res for t in r[1]]
        def rand(wf, picks):
            U = {}
            for y, v in picks.items():
                if v: ix = np.nonzero((year == y) & ok & (D["t"] < LAST) & (D["t"] >= FROM[v[1]]))[0]; U[str(y)] = [(str(D["d"][n]), int(D["i"][n]), int(D["t"][n]), float(D["hf"][n])) for n in np.random.default_rng(y).choice(ix, min(len(ix), 60000), replace=False)]
            return sum(P.map(R.random_moments, [("m4", d, r) for d, r in R.draws(wf, U.get, lambda t: "2R").items()], chunksize=8))
        R.MIN_T = MIN_T; R.report("m4", T1, T2, dev, rand, ", %d moments scored, %d of them before the open" % (live.sum(), (live & (D["t"] < 330)).sum()) + sorting(D, S, year))
    R4.extra(T1, dev); beside_f1(dev)


def sorting(D, S, year):
    """How well each score sorts the moments of years it had never seen, next to F1's on the same moments."""
    Q = pickle.load(open(lab.DATA + "/k4_scores.pkl", "rb")); K = {k: n for n, k in enumerate(zip(Q["D"]["d"].tolist(), Q["D"]["s"].tolist(), Q["D"]["t"].tolist()))}; at = np.array([K.get(k, -1) for k in zip(D["d"].tolist(), D["s"].tolist(), D["t"].tolist())]); both = at >= 0
    out = "\n%d moments are F1's too" % both.sum(); r = D["r 2R"][both]; same = abs(r - Q["D"]["r 2R"][at[both]]) < 1e-6; out += ", %.1f%% of them with the same result" % (100 * same.mean())
    return out + "".join("\n" + R.groups(n, s, r, year[both]) for n, s in (("F1's score", Q["S"]["2R"][at[both]]), ("with his signs, in percent", S["percent"][both]), ("with his signs, in units of risk", S["risk"][both])))


def beside_f1(dev):
    Q = pickle.load(open(lab.DATA + "/f1.pkl", "rb")); wfd = [d for d in dev if d >= "2019"]; print("\nF1 ON THE SAME YEARS\n" + lab.line("walk-forward 2019-2024", lab.metrics(lab.compound(Q["wf"]), wfd))); v = R4.best(Q["R"], dev); print(lab.line(" ".join(v), lab.metrics(lab.compound(Q["R"][v]), dev)))


def m5():
    days = R.sessions(); t0 = time.time(); RS.DEPTHS = DEPTHS; init(); dev = [d for d in days if d >= str(R.FIRST)]; D, X, year, parts = together(bids, days); print("  %d minutes with a bid, %s hit, %.0f s" % (len(year), [int(D["hit %s" % z].sum()) for z in DEPTHS], time.time() - t0), file=sys.stderr, flush=True)
    S, notes = {}, ", %d waiting bids scored" % (year >= R.FIRST).sum(); T1, T2 = {}, {}
    for z in DEPTHS:
        A = np.concatenate([X, D["depth %s" % z][:, None]], 1); real = np.isfinite(A[:, -1]); A = A[real]
        for b in RS.BACKS:
            y = D["r %s %s" % (z, b)]; u = in_risk(y, D["depth %s" % z] / (1 - D["depth %s" % z])); s = np.full(len(year), np.nan); s[real] = R.score_by_year(A, u[real], year[real], np.isfinite(y[real]), 200); S[(z, b)] = s; notes += "\n" + R.groups("%s down, %s back, bids that were hit" % (z, b), s, y, year)
        del A
    del X; R.W["S"], R.W["D"] = S, D; pickle.dump(dict(S=S, D=D), open(lab.DATA + "/m5_scores.pkl", "wb")); print("  scored, %.0f s" % (time.time() - t0), file=sys.stderr, flush=True)
    with Pool(R.CPUS) as P:
        for v in GRID5: k = (float(v[0]), float(v[1])); need = {y: bar(S[k], year, y, percent_of(v)) for y in range(R.FIRST, 2025)}; res = P.map(R.coached, [(d,) + k + (need[int(d[:4])], a, b) for d, a, b in parts if d >= str(R.FIRST)], chunksize=16); T1[v], T2[v] = [t for r in res for t in r[0]], [t for r in res for t in r[1]]
        def rand(wf, picks):
            U = {}
            for L in P.imap(R.waiting, [(d, (float(picks[int(d[:4])][0]), "any", 1.0)) for d in days if d >= "2019" and picks[int(d[:4])]], chunksize=16):
                for u in L: U.setdefault(u[0][:4], []).append(u)
            return sum(P.map(R.random_bids, list(R.draws(wf, U.get, lambda t: t["up"]).items()), chunksize=8))
        R.MIN_T = MIN_T; R.report("m5", T1, T2, dev, rand, notes)


def real():
    """Rule 7, for the walk-forward trades and for the version with the best Sharpe."""
    Q = pickle.load(open(lab.DATA + "/m4.pkl", "rb")); dev = [d for d in R.sessions() if d >= str(R.FIRST)]; v = R4.best(Q["R"], dev); N = {}
    for name, T, days in (("walk-forward 2019-2024", Q["wf"], [d for d in dev if d >= "2019"]), (" ".join(v), Q["R"][v], dev)): N[name] = R4.copied(T, "2R", days, name); print()
    pickle.dump(N, open(lab.DATA + "/m4_real.pkl", "wb"))


def span(t): return max(t["x"], t["k"] + LR.HOLD)


def on_tape(d, z, b, need, get, lo=0, hi=None):
    """One day of M5 on the trades really made on exchanges. Each buy is checked on the tape, the earliest first: one that nobody filled there never happened, so its money stays free for the next one, and the others end as the tape says.
    get(trade): the tape from the minute of the buy on. Needs R.W["D"] and R.W["S"] like run_round3.coached."""
    D, S = R.W["D"], R.W["S"][(z, b)][lo:hi]; v = "%s %s" % (z, b); g = lambda k: D[k][lo:hi]; hit, x, st, i, t, w, hf = g("hit %s" % z).copy(), g("x " + v).copy(), g("st " + v).copy(), g("i"), g("t"), g("w %s" % z), g("hf"); done = {}
    if not (S > need).any(): return []
    day = R.load(d); end = 330 + cal.close_minute(d) - 5; L, C_ = RS.orders(day, z, "any")
    while True:
        n = RS.placed([(int(t[m]), int(i[m]), float(S[m]), float(w[m]), int(x[m]) if hit[m] else None, bool(st[m] == 1)) for m in range(len(S))], need); new = [m for m in n if m not in done]
        if not new: break
        m = min(new, key=lambda m: t[m]); e = float(L[i[m], t[m]]); q = RS.one(day, int(i[m]), int(t[m]), e, float(C_[i[m], t[m]]) - e, b, end, float(hf[m])); r = LR.replay_bid(q, get(q))
        if r is None: hit[m] = False; continue
        r.pop("lost", None); done[m] = dict(r, score=float(S[m]), stopped=r["why"] == "stop"); x[m], st[m] = r["x"], r["why"] == "stop"
    return R.account([done[m] for m in n]) if n else []


def tape():
    Q, Z_ = pickle.load(open(lab.DATA + "/m5.pkl", "rb")), pickle.load(open(lab.DATA + "/m5_scores.pkl", "rb")); D, S = Z_["D"], Z_["S"]; dev = [d for d in R.sessions() if d >= str(R.FIRST)]; v = R4.best(Q["R"], dev); z, b = float(v[0]), float(v[1]); R.init(); R.W["D"], R.W["S"] = D, S
    year = np.array([int(d[:4]) for d in D["d"]]); need = {y: bar(S[(z, b)], year, y, percent_of(v)) for y in range(R.FIRST, 2025)}; cut = np.concatenate([[0], np.nonzero(D["d"][1:] != D["d"][:-1])[0] + 1, [len(year)]]); N = []
    LR.tapes("m5", Q["R"][v], span); p = lab.DATA + "/m5_tapes.pkl"; have = pickle.load(open(p, "rb")); n0 = len(have)
    def get(t):
        k = (t["s"], t["day"], t["k"], span(t))
        if k not in have: have[k] = LR.tape(*k)
        return have[k]
    for a, c in zip(cut[:-1], cut[1:]):
        d = str(D["d"][a])
        if d >= str(R.FIRST): N += on_tape(d, z, b, need[int(d[:4])], get, a, c)
    pickle.dump(have, open(p, "wb")); pickle.dump(N, open(lab.DATA + "/m5_tape.pkl", "wb")); print("M5, %s, every buy checked on the exchange tape while trading (%d tapes were new)" % (" ".join(v), len(have) - n0)); print(lab.line("as tested, on candles", lab.metrics(lab.compound(Q["R"][v]), dev))); print(lab.line("as the paper account trades", lab.metrics(lab.compound(N), dev)))
    for y in range(R.FIRST, 2025): print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in N if t["day"][:4] == str(y)]), [d for d in dev if d[:4] == str(y)])))


if __name__ == "__main__": globals()[sys.argv[1]]()
