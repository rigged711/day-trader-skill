"""Backtest S2, S3, S4 or S5 on the tuning data: every version, walk-forward, random entries, pass rules. Never loads the holdout.
  python3 run_stocks.py s2|s3|s4|s5"""
import os, pickle, sys, warnings
from multiprocessing import Pool
import numpy as np
import lab, market_calendar as cal, stocks as S
warnings.simplefilter("ignore")
W = {}
FN = dict(s2=(S.s2, S.GRID2), s3=(S.s3, S.GRID3), s4=(S.s4, S.GRID4), s5=(S.s5, S.GRID5))
def load(kind, d):
    p = "%s/%s/%s.pkl" % (lab.DATA, "gap" if kind in ("s3", "s4") else "picks", d)
    if not os.path.exists(p): return None
    X = pickle.load(open(p, "rb")); end = cal.close_minute(d)
    if kind in ("s3", "s4"):
        out = {}
        for s, x in X.items():
            r = {k: float(x["row"][k]) for k in ("o", "pc", "rawpc")}
            if x["row"]["av14"] == 0 or (kind == "s3" and r["o"] < 1.4 * r["pc"]): continue      # av14 0: a placeholder price from before an IPO
            A = S.ff(x["bars"][:S.O4 + end]); out[s] = dict(row=r, ff=A)
            if kind == "s4": out[s]["aplus"] = S.s4_setups(A, r["pc"])
        return out
    return {s: S.ff(A[:end]) for s, A in X.items() if not np.isnan(A[:5, 3]).all()}       # opened by 9:35, known before any entry
def init(kind):
    W["kind"] = kind
    if kind in ("s2", "s5"): W["choices"] = pickle.load(open(lab.DATA + "/choices.pkl", "rb"))
def day(d):
    k = W["kind"]; X = load(k, d); fn, grid = FN[k]; flat = cal.close_minute(d) - 5; out = {}
    if not X: return d, {}
    head = (X,) if k in ("s3", "s4") else (W["choices"][d][0 if k == "s2" else 1], X)
    for v in grid:
        for c in (1, 2): out[(v, c)] = [dict(t, day=d) for t in fn(*head, v, flat, c)]
        if k == "s2": out[(v, "lenient")] = [dict(t, day=d) for t in fn(*head, v, flat, 1, True)]
    return d, out
def qualified(k, X, choices, v, flat):
    """Every stock this version was watching that day, whether or not it went on to trigger: (stock, side, first minute, last minute). Random entries draw from these."""
    if k == "s2": return [(p["s"], 0, 5, flat - 25) for p in choices[:v[0]] if p["s"] in X and p["c"] != p["o"] and not (p["c"] < p["o"] and v[2] == "long")]
    if k == "s3": b = S.s3_pick(X, v); return [(b[0], -1, S.O4 + 30, S.O4 + 90)] if b else []
    if k == "s4":
        out = []
        for s, x in X.items():
            ok = [j for j, trig, _, vw in x["aplus"] if trig >= v[0] * x["row"]["pc"] and trig >= v[1] * vw]
            if ok: out.append((s, 1, ok[0] + 1, S.O4 + 90))
        return out
    N, g, sides = v; lows = [p for p in choices if p["net"] <= -g][:N]; highs = [p for p in choices[::-1] if p["net"] >= g][:N] if sides == "both" else []
    return [(p["s"], 0, 5, flat - 25) for p in lows + highs if p["s"] in X and not np.isnan(X[p["s"]][5, 0])]
def pool_of(a):
    d, v = a; k = W["kind"]; X = load(k, d); ch = W["choices"][d][0 if k == "s2" else 1] if k in ("s2", "s5") else None
    return [(d,) + q for q in qualified(k, X, ch, v, cal.close_minute(d) - 5)] if X else []
def rnd(a):
    """Random entries on one part of the days. Each row: run, stock, minute, side, stop distance, target, size."""
    n, parts = a; res = np.zeros(n); small = W["kind"] in ("s3", "s4"); base = S.O4 if small else 0
    for d, rows in parts:
        X = load(W["kind"], d); flat = base + cal.close_minute(d) - 5
        for run, st, k, s, dist, tg, w in rows:
            A = X[st]["ff"] if small else X[st]; k = min(k, flat - 1); e = A[k, 0]
            if not e > 0: continue
            px = S.ride(A, k, s, e, e * (1 - s * dist), flat, e * (1 + s * tg) if tg else None, S.SMALL_STOP if small else 0.0005)[1]
            c = 2 * S.SMALL + (S.BORROW if W["kind"] == "s3" else 0) if small else 2 * S.big_cost(e); res[run] += w * (s * (px / e - 1) - c)
    return res
if __name__ == "__main__":
    kind = sys.argv[1]; grid = FN[kind][1]; days = [str(x) for x in np.load(os.path.join(lab.DATA, "idx", "SPY.npz"))["days"]]; days = [d for d in days if d < lab.HOLDOUT]
    with Pool(int(os.environ.get("BOT_CPUS", 4)), init, (kind,)) as pool:
        R = {v: [] for v in grid}; R2 = {v: [] for v in grid}; RL = {v: [] for v in grid}; miss = 0
        for d, out in pool.imap(day, days, chunksize=16):
            miss += not out
            for (v, c), T in out.items(): (R if c == 1 else R2 if c == 2 else RL)[v].extend(T)
        print("%s, tuning data %s to %s, %d sessions (%d without a candidate)\n\nEVERY VERSION, 2016-2024" % (kind.upper(), days[0], days[-1], len(days), miss)); full = days
        for v in grid: print(lab.line(" ".join(map(str, v)), lab.metrics(lab.compound(R[v]), full)))
        if kind == "s2":
            print("\nUpper bound: the same versions if the entry bar could never stop us out (too kind)")
            for v in grid: print(lab.line(" ".join(map(str, v)), lab.metrics(lab.compound(RL[v]), full)))
        wf, picks = lab.walk_forward(R, days); wfd = [d for d in days if d >= "2019"]
        print("\nWALK-FORWARD picks:", {y: " ".join(map(str, p)) if p else None for y, p in picks.items()})
        print(lab.line("walk-forward 2019-2024", lab.metrics(lab.compound(wf), wfd)))
        for y in lab.WF_YEARS: print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in wf if t["day"][:4] == str(y)]), [d for d in wfd if d[:4] == str(y)])))
        dbl = [t for y, p in picks.items() if p for t in R2[p] if t["day"][:4] == str(y)]
        def target(t, p):                                              # the version's own target, as a fraction of the entry price
            m = p[2] if kind == "s4" else 2 if kind == "s3" and p[2] == "2R" else None; return m * abs(t["e"] - t["stop"]) / t["e"] if m else None
        n = 1000 if len(wf) < 3000 else 200; rng = np.random.default_rng(1); by = {}
        for y, p in picks.items():
            L = [t for t in wf if t["day"][:4] == str(y)]; U = [q for x in pool.map(pool_of, [(d, p) for d in days if d[:4] == str(y)], chunksize=8) for q in x]; pl = np.mean([t["side"] > 0 for t in L]) if L else 0
            for t in L:
                f, z = rng.random(n), rng.random(n); dist = abs(t["e"] - t["stop"]) / t["e"]; tg = target(t, p)
                for run, u in enumerate(rng.integers(0, len(U), n).tolist()): d, st, sd, w0, w1 = U[u]; by.setdefault(d, []).append((run, st, w0 + int(f[run] * max(w1 - w0, 1)), sd or (1 if z[run] < pl else -1), dist, tg, t["w"]))
        L = list(by.items()); tot = sum(pool.map(rnd, [(n, c) for c in [L[i::16] for i in range(16)] if c])); real = sum(t["r"] for t in wf); pct = 100 * float((tot < real).mean())
        print("\nRANDOM ENTRIES (%d runs): real sum of returns %+.1f%%, random mean %+.1f%%, 95th percentile %+.1f%%, real beats %.1f%%" % (n, 100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), pct))
        print("\nPASS RULES")
        for n_, v, ok in lab.grade(wf, R, wfd, full, dbl, pct): print("  %-34s %-18s %s" % (n_, v, "PASS" if ok else "FAIL"))
        pickle.dump(dict(R=R, wf=wf, picks=picks), open(os.path.join(lab.DATA, kind + ".pkl"), "wb"))
