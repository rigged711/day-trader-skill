"""Round 2: backtest C1 to C4 (small-cap stocks) or C5 (the S1 rule on IWM) on 2016-2024. Round 5: N1, the night plan. Round 8: N2, his evening plan. Never loads the holdout.
  python3 run_small.py c1|c2|c3|c4|c5|n1|n2"""
import os, pickle, sys, warnings
from multiprocessing import Pool
import numpy as np
import lab, market_calendar as cal, s1_noise as s1, smallcaps as C, stocks as S
warnings.simplefilter("ignore")
W = {}; RUNS = 1000; MIN_T = dict(n1=3.0, n2=3.0)               # 2.0 for round 2, 3.0 for rounds 5 and 8
GRID5 = [(m, "IWM", sides, every) for m in (0.75, 1.0, 1.25) for sides in ("both", "long") for every in (30, 60)]


def load(kind, d):
    """The day's stocks this idea could trade, minutes with no trades filled with the last price."""
    if d >= lab.HOLDOUT: raise lab.HoldoutLocked(d)
    end = S.O4 + cal.close_minute(d); p = "%s/%s/%s.pkl" % (lab.DATA, "gap" if kind == "c1" else "small", d)
    if not os.path.exists(p): return []
    X = pickle.load(open(p, "rb"))
    if kind == "c1":
        R = {s: x["row"] for s, x in X.items()}
        return [dict(s=s, pc=float(r["pc"]), A=S.ff(X[s]["bars"][:end])) for s, r in R.items() if r["rawpc"] <= 20 and r["dv14"] < 1e8 and r["n"] >= 10 and r["av14"] > 0 and not r["etf"]]     # av14 0: a placeholder price from before an IPO
    return [dict(p, A=S.ff(X[p["s"]][:end])) for p in W["choices"].get(d, {}).get(C.STOCKS.get(kind, kind), []) if p["s"] in X]


def init(kind):
    W["kind"] = kind
    if kind == "c5": d, B = s1.load("IWM"); W["iwm"] = d, B, s1.prepare(B)
    elif kind != "c1": W["choices"] = pickle.load(open(lab.DATA + "/small_choices.pkl", "rb"))


def day(d):
    k = W["kind"]; X = load(k, d); flat = cal.close_minute(d) - 5; out = {}; Q = {v: [] for v in C.GRID[k]}
    if X:
        for v in C.GRID[k]:
            for c in (1, 2): out[(v, c)] = [dict(t, day=d) for t in C.FN[k](X, v, flat, c, Q[v] if c == 1 else None)]
    return d, len(X), out, Q


def index(a):
    v, c = a; return a, s1.run(*W["iwm"], v, s1.COST * c, s1.STOP_EXTRA * c)


def draws(wf, setups, picks, n=RUNS, seed=1):
    """Random entries: every real trade is replaced by a random stock that qualified that year (whether or not it triggered), at a random minute from when it
    qualified. Same side, stop distance, target, size and costs. Returns {day: rows of (run, stock, minute, side, distance, target, size)}."""
    rng = np.random.default_rng(seed); by = {}
    for y, p in picks.items():
        L = [t for t in wf if t["day"][:4] == str(y)]; U = [u for u in setups.get(p, []) if u[0][:4] == str(y)]
        for t in L:
            d = abs(t["e"] - t["stop"]) / t["e"]; f = rng.random(n)
            for run, u in enumerate(rng.integers(0, len(U), n).tolist()): dd, s, w0, w1 = U[u]; by.setdefault(dd, []).append((run, s, w0 + int(f[run] * max(w1 - w0, 1)), t["side"], d, t["tg"], t["w"]))
    return by


def rnd(a):
    if W["kind"] == "c5": T, seed, n = a; return s1.random_runs(T, *W["iwm"], n, seed)
    res = np.zeros(RUNS)
    for d, rows in a:
        X = {x["s"]: x["A"] for x in load(W["kind"], d)}; flat = S.O4 + cal.close_minute(d) - 5
        for run, st, k, s, dist, tg, w in rows:
            A = X[st]; k = min(k, flat - 1); e = A[k, 0]
            if not e >= C.MIN_PRICE: continue
            px = S.ride(A, k, s, e, e * (1 - s * dist), flat, e * (1 + s * tg) if tg else None, S.SMALL_STOP)[1]; res[run] += w * (s * (px / e - 1) - C.cost(e) - (S.BORROW if s < 0 else 0))
    return res


if __name__ == "__main__":
    kind = sys.argv[1]; grid = GRID5 if kind == "c5" else C.GRID[kind]; days = [str(x) for x in np.load(os.path.join(lab.DATA, "idx", "SPY.npz"))["days"]]; days = [d for d in days if d < lab.HOLDOUT]
    with Pool(int(os.environ.get("BOT_CPUS", 4)), init, (kind,)) as pool:
        R = {v: [] for v in grid}; R2 = {v: [] for v in grid}; Q = {v: [] for v in grid}; n = 0
        if kind == "c5":
            for (v, c), T in pool.imap_unordered(index, [(v, c) for v in grid for c in (1, 2)]): (R if c == 1 else R2)[v] = T
        else:
            for d, k, out, q in pool.imap(day, days, chunksize=16):
                n += k
                for v, u in q.items(): Q[v].extend((d,) + x for x in u)
                for (v, c), T in out.items(): (R if c == 1 else R2)[v].extend(T)
        print("%s, tuning data %s to %s, %d sessions, %d stock-days\n\nEVERY VERSION, 2016-2024" % (kind.upper(), days[0], days[-1], len(days), n))
        for v in grid: print(lab.line(" ".join(map(str, v)), lab.metrics(lab.compound(R[v]), days)))
        wf, picks = lab.walk_forward(R, days); wfd = [d for d in days if d >= "2019"]
        print("\nWALK-FORWARD picks:", {y: " ".join(map(str, p)) if p else None for y, p in picks.items()})
        print(lab.line("walk-forward 2019-2024", lab.metrics(lab.compound(wf), wfd)))
        for y in lab.WF_YEARS: print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in wf if t["day"][:4] == str(y)]), [d for d in wfd if d[:4] == str(y)])))
        dbl = [t for y, p in picks.items() if p for t in R2[p] if t["day"][:4] == str(y)]
        parts = [(wf, i, RUNS // 4) for i in range(4)] if kind == "c5" else [c for c in (lambda L: [L[i::16] for i in range(16)])(list(draws(wf, Q, picks).items())) if c]
        res = pool.map(rnd, parts); tot = np.concatenate(res) if kind == "c5" else sum(res); real = sum(t["r"] for t in wf); pct = 100 * float((tot < real).mean())
        print("\nRANDOM ENTRIES (%d runs): real sum of returns %+.1f%%, random mean %+.1f%%, 95th percentile %+.1f%%, real beats %.1f%%" % (RUNS, 100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), pct))
        print("\nPASS RULES")
        for name, v, ok in lab.grade(wf, R, wfd, days, dbl, pct, MIN_T.get(kind, 2.0)): print("  %-34s %-18s %s" % (name, v, "PASS" if ok else "FAIL"))
        pickle.dump(dict(R=R, wf=wf, picks=picks), open(os.path.join(lab.DATA, kind + ".pkl"), "wb"))
