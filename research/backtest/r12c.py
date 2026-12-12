"""Round 12c: playbook with Momentum's VWAP/EMA filter on the long (above the 9:30 VWAP and 5-min 9 > 20 > 50 at 10:30,
chosen as the best of 5 filter variants on 2024-25). Re-pick sizing on 2024-25 only. Writes best_rules3.json."""
import json, collections, itertools
import numpy as np
exec(open("r12b.py").read().split("\nout = {}")[0])
fn = dict(F["long"])["above VWAP and 9 > 20 > 50"]
LF = [t for t in L if (lambda x: x and fn(x))(state(t[1], t[0], 390))]
json.dump({"long": LF, "short": S}, open("best_rules3.json", "w"))
def sim(parts, lo, hi):
    by = collections.defaultdict(float)
    for fr, tr in parts:
        for t in tr:
            if lo <= t[0] < hi: by[t[0]] += fr * t[2]
    eq = 1.0; peak = 1.0; dd = 0
    for d in sorted(by): eq *= 1 + by[d]; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd
G = []
for fl, fs in itertools.product((0.2, 0.25, 0.3, 0.4, 0.5, 0.6), (0.05, 0.1, 0.15, 0.2, 0.25, 0.3)):
    G.append(((fl, fs), sim([(fl, LF), (fs, S)], "2024", "2026"), sim([(fl, LF), (fs, S)], "2026", "2027"), sim([(fl, LF), (fs, S)], "2024-02-14", "2027")))
best = max([g for g in G if g[1][1] > -0.30], key=lambda g: g[1][0])
print("filtered long trades:", len(LF), " sizing picked on 2024-25: long %d%% short %d%%" % (100 * best[0][0], 100 * best[0][1]))
print("  2024-25 x%.2f dd %.0f%% | 2026 x%.2f dd %.0f%% | Feb 2024-Dec 2026: $25k -> $%.0f dd %.0f%%" % (best[1][0], 100 * best[1][1], best[2][0], 100 * best[2][1], 25000 * best[3][0], 100 * best[3][1]))
for k in ((0.3, 0.2), (0.4, 0.2), (0.5, 0.2)):
    g = [x for x in G if x[0] == k][0]; print("  at long %d%% short %d%%: $25k -> $%.0f dd %.0f%%" % (100 * k[0], 100 * k[1], 25000 * g[3][0], 100 * g[3][1]))
json.dump({"pick": best[0]}, open("r12c.json", "w"))
