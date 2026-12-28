"""The one look at the holdout (January 2025 to December 24, 2026) for an S1 version.
  python3 final_s1.py --final "1.0 QQQ long 60"
Every use is logged in results/holdout_log.jsonl; a different version is refused after the first."""
import json, os, sys, warnings
import numpy as np
import lab, s1_noise as s1
warnings.simplefilter("ignore")


def spy(days):
    """Buy and hold SPY with dividends over the same sessions."""
    R = json.load(open(os.path.join(lab.DATA, "spy_tr.json"))); c = {r[0]: r[4] for r in R}; d = [r[0] for r in R]; i = d.index(days[0]); assert i > 0, "no prior close"
    p = np.array([c[d[i - 1]]] + [c[x] for x in days]); r = np.diff(p) / p[:-1]; pk = np.maximum.accumulate(p)
    return dict(ret=p[-1] / p[0] - 1, cagr=(p[-1] / p[0]) ** (252 / len(r)) - 1, sharpe=r.mean() / r.std(ddof=1) * 252 ** .5, maxdd=(p / pk - 1).min(), daily=r)


def main():
    if len(sys.argv) != 3 or sys.argv[1] != "--final": sys.exit(__doc__)
    a = sys.argv[2].split(); v = (float(a[0]), a[1], a[2], int(a[3])); assert v in s1.GRID; lab.open_holdout("S1 " + sys.argv[2])
    days, B = s1.load(v[1], final=True); P = s1.prepare(B); start = int(np.argmax(days >= lab.HOLDOUT)); H = [str(x) for x in days[start:]]
    T = s1.run(days, B, P, v, start=start); T2 = s1.run(days, B, P, v, 2 * s1.COST, 2 * s1.STOP_EXTRA, start)
    print("HOLDOUT %s to %s, %d sessions, version %s" % (H[0], H[-1], len(H), sys.argv[2])); m = lab.metrics(lab.compound(T), H); print(lab.line("bot, after costs", m))
    print(lab.line("bot, double costs", lab.metrics(lab.compound(T2), H)))
    for y in ("2025", "2026"): print(lab.line("  " + y, lab.metrics(lab.compound([t for t in T if t["day"][:4] == y]), [d for d in H if d[:4] == y])))
    print(lab.line("bot without its 5 best trades", lab.metrics(lab.compound(sorted(T, key=lambda t: -t["r"])[5:]), H)))
    b = spy(H); print("buy and hold SPY with dividends     %+.1f%% (%+.1f%%/yr), Sharpe %+.2f, worst drop %.1f%%" % (100 * b["ret"], 100 * b["cagr"], b["sharpe"], 100 * b["maxdd"]))
    ok = slice(start, None); tot = s1.random_runs(T, days[ok], B[ok], {k: x[ok] for k, x in P.items()}); real = sum(t["r"] for t in T)
    print("random entries (1,000 runs): bot %+.2f%%, random mean %+.2f%%, 95th percentile %+.2f%%, bot beats %.1f%%" % (100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), 100 * (tot < real).mean()))
    r = np.array([t["r"] for t in T]); rng = np.random.default_rng(0); bs = rng.choice(r, (10000, len(r))).sum(1)
    print("95%% range for the true total, by resampling trades: %+.1f%% to %+.1f%%; chance the edge is zero or less: %.0f%%" % (*(100 * np.percentile(bs, [2.5, 97.5])), 100 * (bs <= 0).mean()))


if __name__ == "__main__": main()
