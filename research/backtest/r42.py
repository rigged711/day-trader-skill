"""Round 42: the market backdrop, known before 9:30, for both legs of the best version.
  hot: stocks (prior close $1-20) opening 30%+ up today, divided by the median of the 60 days before
       (relative, so the thinner 2022-23 universe compares fairly);
  spy20 / iwm20: prior close above the 20-day average; iwm1: IWM's prior-day return.
Long: A+ with the VWAP rule (r34). Short: the 10:00 short (r37). Splits are reported for every period."""
import json, pickle, bisect, numpy as np, collections
raw = {}
for f in ("alp/daily_raw_old.json", "alp/daily_raw.json"):
    for s, R in json.load(open(f)).items(): raw.setdefault(s, {}).update({r[0]: r for r in R})
cnt = collections.Counter()
for s, R in raw.items():
    ds = sorted(R)
    for a, b in zip(ds, ds[1:]):
        pc, op = R[a][4], R[b][1]
        if 1 <= pc < 20 and op >= 1.3 * pc: cnt[b] += 1
days = sorted(d for d in raw["SPY"])
hot = {}
for i, d in enumerate(days):
    prev = [cnt[x] for x in days[max(0, i - 60):i]]
    if len(prev) >= 20: hot[d] = cnt[d] / max(np.median(prev), 1)
def trend(sym):
    R = raw[sym]; ds = sorted(R); out = {}
    for i in range(21, len(ds)):
        c = [R[x][4] for x in ds[i - 20:i]]; out[ds[i]] = (R[ds[i - 1]][4] > np.mean(c), R[ds[i - 1]][4] / R[ds[i - 2]][4] - 1)
    return out
spy, iwm = trend("SPY"), trend("IWM")
L = [t for t in pickle.load(open("r34.pkl", "rb")) if t["i"] == 0 and t["gap"] >= 1.6 and t["vw"] > 1.10]
S = pickle.load(open("r37.pkl", "rb"))
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
F = {"hot >= 1.5x": lambda d: hot.get(d, 1) >= 1.5, "hot < 1.5x": lambda d: hot.get(d, 1) < 1.5,
     "hot >= 1x": lambda d: hot.get(d, 1) >= 1, "hot < 1x": lambda d: hot.get(d, 1) < 1,
     "SPY > 20d": lambda d: spy.get(d, (True, 0))[0], "SPY < 20d": lambda d: not spy.get(d, (True, 0))[0],
     "IWM > 20d": lambda d: iwm.get(d, (True, 0))[0], "IWM < 20d": lambda d: not iwm.get(d, (True, 0))[0],
     "IWM up yesterday": lambda d: iwm.get(d, (0, 0))[1] > 0, "IWM down yesterday": lambda d: iwm.get(d, (0, 0))[1] <= 0}
for leg, ts, key, unit in (("LONG (R)", L, "R1.5", 1), ("SHORT (%)", S, "r", 100)):
    print("\n" + leg)
    for fn, f in [("all", lambda d: True)] + list(F.items()):
        s = []
        for nm, lo, hi in P:
            a = np.array([t[key] for t in ts if lo <= t["d"] < hi and f(t["d"])])
            s.append("%s n=%3d %+6.2f t%4.1f" % (nm, len(a), unit * a.mean(), a.mean() / a.std() * len(a) ** .5) if len(a) > 2 else "%s n=%d" % (nm, len(a)))
        print("  %-20s %s" % (fn, " | ".join(s)))
