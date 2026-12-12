"""Momentum's screener, traded SELECTIVELY the next day on hourly bars (3 years).
Picks: the 5-filter nightly screen (screener_picks.json, from screener.py).
Next day, take only the top K picks by a ranking rule, and only on a confirmation entry.
Hourly bars: 9:30, 10:30, ... 15:30. Stop checked before target inside a bar (worst case).
Pick rules on DEV = 2024-2025; 2026 is the holdout, read once."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import os, json, glob, math, collections, datetime, itertools, sys
import numpy as np
sys.path.insert(0, ".")
exec(open("h1test.py").read().split("def snapshots")[0].split("import numpy as np")[1].replace('B = os.path.dirname(os.path.abspath(__file__))\n', ''))
COST = float(os.environ.get("COST", "0.003"))
P = json.load(open("screener_picks.json"))
D = json.load(open("daily3y.json"))
def bars(sym):
    d = json.load(open("h1/%s.json" % sym)); days = collections.defaultdict(dict)
    for i, ts in enumerate(d["t"]):
        if i >= len(d["c"]) or d["c"][i] is None or d["o"][i] is None: continue
        loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
        k = SLOTS.get((loc.hour, loc.minute))
        if k is not None: days[loc.date().isoformat()][k] = (d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0)
    return days
# per pick: the info known the night before (rank keys) + next-day hourly bars
info = {}
for s in {p["sym"] for p in P}:
    R = D[s]; idx = {r[0]: i for i, r in enumerate(R)}; B = bars(s)
    for p in [p for p in P if p["sym"] == s]:
        i = idx.get(p["d"])
        if i is None or i < 21 or len(B.get(p["d"], {})) < 7: continue
        prev = R[i - 1]; avgv = np.mean([r[5] for r in R[i - 21:i - 1]])
        info[(s, p["d"])] = dict(rvol=prev[5] / avgv, dayret=p["dayret"], vol=prev[5], close=prev[4],
                                 range_pos=(prev[4] - prev[7]) / max(1e-9, prev[6] - prev[7]),
                                 gap=p["gap"], bars=[B[p["d"]][k] for k in range(7)])
print("picks with hourly bars:", len(info))
def run_trade(b, entry, exit_):
    o0, h0, l0, c0 = b[0][:4]
    if entry == "open":                     # buy the open, stop under first-hour low is unknown yet -> stop -10%
        e, k0, stop = o0, 0, o0 * 0.90
    elif entry == "1h-high break":          # buy-stop at the first hour's high, stop at its low
        e = k0 = None
        for k in range(1, 6):
            if b[k][1] > h0: e, k0 = max(b[k][0], h0), k; break
        if e is None: return None
        stop = l0
    elif entry == "held gap 10:30":         # first hour closed green and above the open: buy at 10:30
        if not c0 > o0: return None
        e, k0, stop = c0, 1, l0
    elif entry == "1h red, reclaim open":    # first hour red, later hour trades back above the open
        if not c0 < o0: return None
        e = k0 = None
        for k in range(1, 6):
            if b[k][1] > o0: e, k0 = max(b[k][0], o0), k; break
        if e is None: return None
        stop = min(x[2] for x in b[:k0 + 1])
    if stop >= e: return None
    risk = e - stop
    tgt = {"2R": e + 2 * risk, "+10%": e * 1.1, "+20%": e * 1.2, "close": None}[exit_]
    start = k0 if entry in ("1h-high break", "1h red, reclaim open") else k0
    for k in range(start, 7):
        o, h, l, c = b[k][:4]
        if k == start and entry != "open" and entry != "held gap 10:30":
            # entered intrabar: only count the stop if the bar closed under it
            if c <= stop: return stop / e - 1 - 2 * COST
            continue
        if l <= stop: return min(stop, o) / e - 1 - 2 * COST
        if tgt and h >= tgt: return max(tgt, o) / e - 1 - 2 * COST
    return b[6][3] / e - 1 - 2 * COST
RANKS = {"highest rvol": lambda x: -x["rvol"], "biggest day-1 gain": lambda x: -x["dayret"],
         "smallest day-1 gain": lambda x: x["dayret"], "closed near high": lambda x: -x["range_pos"],
         "most shares traded": lambda x: -x["vol"], "random": None}
byday = collections.defaultdict(list)
for (s, d), x in info.items(): byday[d].append((s, x))
rng = np.random.default_rng(7)
def sim(entry, exit_, rank, K):
    tr = []
    for d, lst in byday.items():
        if RANKS[rank] is None: lst = [lst[i] for i in rng.permutation(len(lst))]
        else: lst = sorted(lst, key=lambda t: RANKS[rank](t[1]))
        taken = 0
        for s, x in lst:                     # walk down the ranked list until K trades trigger
            if taken >= K: break
            r = run_trade(x["bars"], entry, exit_)
            if r is None: continue
            tr.append((d, s, r)); taken += 1
    return tr
def st(tr):
    if len(tr) < 15: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()])
    tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 else 0
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
res = []
for entry, exit_, rank, K in itertools.product(("open", "1h-high break", "held gap 10:30", "1h red, reclaim open"),
                                               ("2R", "+10%", "+20%", "close"), list(RANKS), (1, 2)):
    tr = sim(entry, exit_, rank, K)
    a = st([t for t in tr if t[0] < "2026"]); b = st([t for t in tr if t[0] >= "2026"])
    if a and b: res.append((entry, exit_, rank, K, a, b, tr))
res.sort(key=lambda z: -z[4]["t"])
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
print("cost %d bps a side. %d variants. Ranked by DEV (2024-25) t-stat:" % (COST * 1e4, len(res)))
print("%-21s %-5s %-20s K | %-47s | %s" % ("entry", "exit", "rank", "DEV 2024-25", "HOLDOUT 2026"))
for z in res[:15]:
    print("%-21s %-5s %-20s %d | %s | %s" % (z[0], z[1], z[2], z[3], f(z[4]), f(z[5])))
best = res[0]
print("\nPRE-COMMITTED PICK (best DEV t-stat): %s / %s / %s / %d a day" % best[:4])
print("   DEV  %s\n   2026 %s" % (f(best[4]), f(best[5])))
top10 = res[:10]
print("top-10 DEV variants profitable in 2026: %d / 10" % sum(1 for z in top10 if z[5]["avg"] > 0))
print("all variants positive in both: %d / %d" % (sum(1 for z in res if z[4]["avg"] > 0 and z[5]["avg"] > 0), len(res)))
json.dump({"best": list(best[:4]), "trades": best[6], "variants": [{"key": list(z[:4]), "dev": {k: float(v) for k, v in z[4].items()}, "hold": {k: float(v) for k, v in z[5].items()}, "trades": [[t[0], t[1], float(t[2])] for t in z[6]]} for z in res]}, open("mom_hourly_best.json", "w"))
