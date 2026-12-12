"""Round 32 analysis: day rules. Trades one at a time in trigger order. 'stop when green': quit for the day once the
day's result is above zero; also quit after L losses. Chosen on 2024-25: highest green-day rate among versions whose
average day is positive; checked once on 2026 (and 2022-23). Results in R after costs (1R = the risk on a trade)."""
import pickle, numpy as np
D = pickle.load(open("r32.pkl", "rb")); O = 330
def run_day(trades, rule, L):
    t_end = -1; tot = 0.0; losses = 0; n = 0
    for k, m, r, pct, s in sorted(trades):
        if k <= t_end: continue
        tot += r; n += 1; t_end = m
        if r <= 0: losses += 1
        if rule == "green" and tot > 0: break
        if losses >= L: break
    return tot, n
def stats(days, lo, hi):
    rs = [r for d, r in days if lo <= d < hi]
    if not rs: return None
    a = np.array(rs); g = a > 0; best = cur = 0
    for x in g: cur = cur + 1 if x else 0; best = max(best, cur)
    eq = np.cumsum(a); dd = float(np.min(eq - np.maximum.accumulate(eq)))
    return dict(n=len(a), green=g.mean(), streak=best, avg=a.mean(), tot=a.sum(), dd=dd, worst=a.min())
res = []
for (t0, gm, tg), dd_ in D.items():
    for rule, L in [("all", 99)] + [("green", L) for L in (1, 2, 3, 5, 99)]:
        days = [(d, run_day(tr, rule, L)[0]) for d, tr in sorted(dd_.items())]
        res.append(((t0, gm, tg, rule, L), days))
rows = []
for key, days in res:
    s = stats(days, "2024", "2026")
    if s and s["avg"] > 0: rows.append((s["green"], key, days))
rows.sort(key=lambda x: -x[0])
fmt = lambda s: "days %3d green %2.0f%% streak %2d avg %+5.2fR total %+6.1fR worst day %+5.1fR maxDD %+5.1fR" % (s["n"], 100 * s["green"], s["streak"], s["avg"], s["tot"], s["worst"], s["dd"])
for i, (g, key, days) in enumerate(rows[:10]):
    t0, gm, tg, rule, L = key
    print("%s %s gap %d%%+ target %.1fR %s" % ("PICK" if i == 0 else "    ", "7:00-10:30" if t0 == O - 150 else "9:30-10:30", 100 * (gm - 1), tg,
          "all trades" if rule == "all" else "stop when green, max %s losses" % (L if L < 99 else "no")))
    for nm, lo, hi in (("2024-25", "2024", "2026"), ("2026   ", "2026", "2027"), ("2022-23", "2022", "2024")):
        s = stats(days, lo, hi); print("      %s %s" % (nm, fmt(s) if s else "none"))
pickle.dump(rows[0], open("r32_pick.pkl", "wb"))
