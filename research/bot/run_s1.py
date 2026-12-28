"""Backtest S1 on the tuning data: all 24 versions, walk-forward, random entries, pass rules. Never loads the holdout."""
import json, os, pickle, sys, warnings
from multiprocessing import Pool
import numpy as np
import lab, s1_noise as s1
warnings.simplefilter("ignore")
W = {}
def init():
    for s in ("SPY", "QQQ"): d, B = s1.load(s); W[s] = (d, B, s1.prepare(B))
def job(a):
    v, c = a; d, B, P = W[v[1]]; return v, c, s1.run(d, B, P, v, s1.COST * c, s1.STOP_EXTRA * c)
def rnd(a):
    tr, seed = a; d, B, P = W[tr[0]["sym"]]; return s1.random_runs(tr, d, B, P, 250, seed)
if __name__ == "__main__":
    with Pool(4, init) as pool:
        res = pool.map(job, [(v, c) for c in (1, 2) for v in s1.GRID]); init()
        R = {v: t for v, c, t in res if c == 1}; R2 = {v: t for v, c, t in res if c == 2}
        days = [str(x) for x in W["SPY"][0]]; dev = days; print("tuning data %s to %s, %d sessions" % (days[0], days[-1], len(days)))
        print("\nEVERY VERSION, 2016-2024 (band width, symbol, sides, minutes between checks)")
        for v in s1.GRID: print(lab.line(" ".join(map(str, v)), lab.metrics(lab.compound(R[v]), dev)))
        wf, picks = lab.walk_forward(R, days); wfd = [d for d in days if d >= "2019"]
        print("\nWALK-FORWARD picks:", {y: " ".join(map(str, p)) for y, p in picks.items()})
        print(lab.line("walk-forward 2019-2024", lab.metrics(lab.compound(wf), wfd)))
        for y in lab.WF_YEARS:
            yd = [d for d in wfd if d[:4] == str(y)]; print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in wf if t["day"][:4] == str(y)]), yd)))
        dbl = [t for y, p in picks.items() for t in R2[p] if t["day"][:4] == str(y)]
        by = {s: [t for t in wf if t["sym"] == s] for s in ("SPY", "QQQ")}
        tot = np.zeros(1000)
        for s, tr in by.items():
            if tr: tot += np.concatenate(pool.map(rnd, [(tr, i) for i in range(4)]))
        real = sum(t["r"] for t in wf); pct = 100 * (tot < real).mean()
        print("\nRANDOM ENTRIES: real sum of returns %+.1f%%, random mean %+.1f%%, 95th percentile %+.1f%%, real beats %.1f%%" % (100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), pct))
        print("\nPASS RULES")
        for n, v, ok in lab.grade(wf, R, wfd, dev, dbl, pct): print("  %-34s %-18s %s" % (n, v, "PASS" if ok else "FAIL"))
        pickle.dump(dict(R=R, wf=wf, picks=picks), open(os.path.join(lab.DATA, "s1.pkl"), "wb"))
