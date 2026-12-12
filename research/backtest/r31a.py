"""Round 31 analysis: pick on 2024-25 by t-statistic (at least 100 trades), check once on 2026 and 2022-23."""
import pickle, itertools, collections, numpy as np
EXITS = ("1R", "1.5R", "2R", "3R", "half 1R, rest 3R", "half 2R, trail", "close")
T = pickle.load(open("r31.pkl", "rb")); O = 330
WIN = {"7:00-10:30": lambda t: t["t0"] == O - 150, "pre-market 7:00-9:30": lambda t: t["t0"] == O - 150 and t["j"] < O, "open 9:30-10:30": lambda t: t["t0"] == O}
G = collections.defaultdict(list)
for t in T:
    for w, f in WIN.items():
        if f(t):
            for n in (1, 3):
                if t["i"] < n: G[(t["trend"], t["entry"], w, t["gap"], n)].append(t)
def stat(ts, ex, lo, hi):
    a = np.array([t[ex] for t in ts if lo <= t["d"] < hi]); r = np.array([t[ex + " R"] - 2 * t["cost"] / t["risk"] for t in ts if lo <= t["d"] < hi])
    if len(a) < 3: return len(a), 0, 0, 0, 0
    return len(a), a.mean(), a.mean() / a.std() * len(a) ** .5, r.mean(), np.mean(a > 0)
res = []
for key, ts in G.items():
    for ex in EXITS:
        n, m, t, rr, w = stat(ts, ex, "2024", "2026")
        if n >= 100: res.append((t, key, ex))
res.sort(key=lambda x: -x[0])
print("versions:", len(res))
for i, (t, key, ex) in enumerate(res[:12]):
    ts = G[key]; s = []
    for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024")):
        n, m, tt, rr, w = stat(ts, ex, lo, hi); s.append("%s n=%4d %+5.2f%% %+5.2fR w%2.0f t%4.1f" % (nm, n, 100 * m, rr, 100 * w, tt))
    print("%s trend>%s %-7s %-20s gap%2.0f%%+ %d/stock %-16s | %s" % ("PICK" if i == 0 else "    ", key[0], key[1], key[2], 100 * (key[3] - 1), key[4], ex, " | ".join(s)))
