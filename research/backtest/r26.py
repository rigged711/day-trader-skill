"""Round 26: the overnight long. Buy Momentum's screener picks at the close of the screen day, sell at the next
open (raw daily bars, point-in-time lists). Returns from split-adjusted bars (raw bars only pick the stocks). Costs 0.3% a side. Per year, 2022-2026."""
import json, collections, numpy as np
RAW = {}
for f in ("alp/daily_raw_old.json", "alp/daily_raw.json"):
    for s, R in json.load(open(f)).items():
        for r in R: RAW[(s, r[0])] = r
ADJ = {}
for f in ("alp/daily_old.json", "alp/daily.json"):
    for s_, R in json.load(open(f)).items():
        for r in R: ADJ[(s_, r[0])] = r
P = json.load(open("pit_old_picks.json")) + json.load(open("pit_picks.json"))
by = collections.defaultdict(list)
for p in P:
    a, b = RAW.get((p["sym"], p["screen_day"])), RAW.get((p["sym"], p["d"]))
    A, B = ADJ.get((p["sym"], p["screen_day"])), ADJ.get((p["sym"], p["d"]))
    if a and b and A and B: by[p["d"]].append(dict(p, c=A[4], o=B[1], h=B[2], l=B[3], cl=B[4], hi0=A[2], v=a[5]))   # returns from split-adjusted bars
C = 0.003
def show(nm, tr):
    s = []; pos = 0
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([r for d, r in tr if d[:4] == y]); m = a.mean() if len(a) else 0; pos += m > 0
        s.append("%s %4d %+5.1f%% w%2.0f" % (y, len(a), 100 * m, 100 * np.mean(a > 0) if len(a) else 0))
    a = np.array([r for d, r in tr])
    print("%-36s %s | all %4d %+5.2f%% t %4.1f | up %d%s" % (nm, " | ".join(s), len(a), 100 * a.mean(), a.mean() / a.std() * len(a) ** .5, pos, " <==" if pos >= 4 else ""))
on = lambda x: x["o"] / x["c"] - 1 - 2 * C
for nm, sel in (("every pick", lambda L: L), ("top pick", lambda L: L[:1]), ("top 3", lambda L: L[:3]),
                ("close within 5% of high", lambda L: [x for x in L if x["c"] >= 0.95 * x["hi0"]]),
                ("close at the high (rp >= 0.95)", lambda L: [x for x in L if x["rp"] >= 0.95])):
    show("overnight, " + nm, [(d, on(x)) for d in sorted(by) for x in sel(sorted(by[d], key=lambda x: -x["rp"]))])
show("next day open to close, every pick", [(d, x["cl"] / x["o"] - 1 - 2 * C) for d in sorted(by) for x in by[d]])
show("close to next close, every pick", [(d, x["cl"] / x["c"] - 1 - 2 * C) for d in sorted(by) for x in by[d]])
