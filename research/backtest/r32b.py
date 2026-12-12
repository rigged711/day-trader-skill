"""Rolling 90-calendar-day results: the share of 90-day stretches that ended up, and the last 90 days."""
import pickle, datetime, numpy as np
exec(open("r32a.py").read().split("res = []")[0])
V = {"A+ setup, every trade, 1.5R": ((O, 1.6, 1.5), "all", 99), "A+ setup, stop when green, 0.5R, max 2 losses": ((O, 1.6, 0.5), "green", 2),
     "A+ setup, stop when green, 1.5R, max 2 losses": ((O, 1.6, 1.5), "green", 2)}
D2 = {}
for nm, (cfg, rule, L) in V.items():
    days = [(d, run_day(tr, rule, L)[0]) for d, tr in sorted(D[cfg].items())]
    dt = [datetime.date.fromisoformat(d) for d, _ in days]; r = np.array([x for _, x in days])
    print(nm)
    for lo, hi in (("2024", "2026"), ("2026", "2027")):
        ends = [i for i, (d, _) in enumerate(days) if lo <= d < hi and dt[i] - datetime.timedelta(days=90) >= datetime.date(2024, 1, 1)]
        up = [r[[j for j in range(i + 1) if (dt[i] - dt[j]).days < 90]].sum() > 0 for i in ends]
        print("   %s-%s: %3.0f%% of 90-day stretches ended up" % (lo, int(hi) - 1, 100 * np.mean(up)))
    for end in ("2026-12-04", "2026-12-11"):
        e = datetime.date.fromisoformat(end); sel = [i for i in range(len(days)) if 0 <= (e - dt[i]).days < 90]
        print("   90 days to %s: %+5.1fR over %d trading days with setups, %d green" % (end, r[sel].sum(), len(sel), (r[sel] > 0).sum()))
