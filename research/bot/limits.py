"""Sets the pass marks for the paper test from the backtest, before the test starts: python3 limits.py  (writes paper_limits.json)
It replays the books of paper_config.json on 2016-2024, then draws thousands of made-up paper tests of the length RULES.md asks for, whole
days at a time. 'Edge' keeps the backtest's results; 'no edge' takes the average profit out. The marks sit where a working bot nearly always
passes and the table says how often a bot with no edge would too. The two marks against the replay come from
results/iex_check.txt: about 1 stretch in 100 of a healthy bot on the free feed falls below them."""
import json, os, warnings
import numpy as np
import lab, s1_noise as s1
from paper import load_config
warnings.simplefilter("ignore")
N, RUNS = 100, 20000


def books(cfg):
    """{day: [% results of every trade that day, all books]} on the tuning data, days without a trade included."""
    out = {}
    for b in cfg["books"]:
        days, B = s1.load(b["symbol"]); P = s1.prepare(B)
        for d in days[s1.LOOKBACK + 1:]: out.setdefault(str(d), [])
        for t in s1.run(days, B, P, (b["band"], b["symbol"], b["sides"], b["every"])): out[t["day"]].append(100 * t["r"])
    return out


def draw(D, rng, runs=RUNS):
    """[runs, 5]: total, profit factor, total without the best 5, worst drop, sessions needed for N trades"""
    out = np.zeros((runs, 5)); L = [np.array(x) for x in D]
    for i in range(runs):
        r = []; k = 0
        while len(r) < N: x = L[rng.integers(len(L))]; r.extend(x); k += 1
        r = np.array(r); c = np.concatenate([[0], np.cumsum(r)]); w, l = r[r > 0].sum(), -r[r < 0].sum()
        out[i] = r.sum(), w / l if l else 9, r.sum() - np.sort(r)[-5:].sum(), (c - np.maximum.accumulate(c)).min(), k
    return out


def main():
    cfg = load_config(); D = books(cfg); days = [np.array(x) for _, x in sorted(D.items())]; a = np.concatenate(days); rng = np.random.default_rng(0); m = a.mean()
    print("books: %s\n%d trades in %d sessions, %.2f a week, average %+.4f%% of the account a trade" % (", ".join("%s (%s %s %s %d)" % (b["name"], b["band"], b["symbol"], b["sides"], b["every"]) for b in cfg["books"]), len(a), len(days), 5 * len(a) / len(days), m))
    E, Z = draw(days, rng), draw([x - m for x in days], rng); q = lambda X, j, p: float(np.percentile(X[:, j], p))
    print("\nmade-up %d-trade tests         5th pct   middle   95th pct" % N)
    for n, X in (("edge", E), ("no edge", Z)):
        for j, l in enumerate(("total %", "profit factor", "without best 5 %", "worst drop %", "sessions")): print("  %-8s %-18s %8.2f %8.2f %8.2f" % (n, l, q(X, j, 5), q(X, j, 50), q(X, j, 95)))
    lim = dict(min_trades=N, min_weeks=6, min_live=80, min_match=75, max_lag=0.015, max_drop=round(min(q(E, 3, 1), q(Z, 3, 5)) - 0.05, 1), min_total=0.0, min_pf=1.0, min_without_best5=round(q(E, 2, 10), 1))
    ok = lambda X: 100 * ((X[:, 0] >= lim["min_total"]) & (X[:, 1] >= lim["min_pf"]) & (X[:, 2] >= lim["min_without_best5"]) & (X[:, 3] >= lim["max_drop"])).mean(); e, z = ok(E), ok(Z); need = int(np.ceil((2.8 * a.std() / m) ** 2)) if m > 0 else 0
    lim["pass_means"] = "But %d trades can't prove an edge: a bot with none would pass about %.0f%% of the time, and one as good as 2016-2024 about %.0f%%. On 2025-2026 this bot made almost nothing, so don't use real money." % (N, z, e)
    print("\nchance to pass: backtest-size edge %.0f%%, no edge %.0f%%; trades needed to tell the two apart reliably (80%% power, 5%% level): about %d" % (e, z, need)); print(json.dumps(lim, indent=1))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_limits.json"), "w") as f: json.dump(lim, f, indent=1); f.write("\n")


if __name__ == "__main__": main()
