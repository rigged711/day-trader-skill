"""Round 2 of Momentum selective: skip bad trades with filters known before entry.
Filters (all known by the entry time): market regime (IWM above its 20-day average the night before),
stock was green on the screen day, closed near its high, next-day gap size, entry window.
Exits add a trailing stop under the prior hourly low. 1 trade a day max, often 0.
Pick on DEV 2024-25; 2026 is read once as the holdout."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import itertools, sys
sys.argv = ["x"]
src = open(_os.path.join(HERE, "mom_hourly.py")).read().split("res = []")[0]
exec(src)
IW = {r[0]: r[4] for r in D["IWM"]}; dates = sorted(IW)
iwm_ok = {}
for i in range(20, len(dates)):
    iwm_ok[dates[i]] = IW[dates[i - 1]] > np.mean([IW[d] for d in dates[i - 20:i]])  # night-before regime
def trade2(b, entry, exit_):
    o0, h0, l0, c0 = b[0][:4]
    if entry.startswith("1h-high break"):
        last = 3 if entry.endswith("by 12:30") else 6
        e = k0 = None
        for k in range(1, last):
            if b[k][1] > h0: e, k0 = max(b[k][0], h0), k; break
        if e is None: return None
        stop, intrabar = l0, True
    else:  # held gap 10:30
        if not c0 > o0: return None
        e, k0, stop, intrabar = c0, 1, l0, False
    if stop >= e: return None
    risk = e - stop; tgt = e + 2 * risk if exit_ == "2R" else None
    for k in range(k0, 7):
        o, h, l, c = b[k][:4]
        if k == k0 and intrabar:
            if c <= stop: return stop / e - 1 - 2 * COST
            if exit_ == "trail": stop = max(stop, l)
            continue
        if l <= stop: return min(stop, o) / e - 1 - 2 * COST
        if tgt and h >= tgt: return max(tgt, o) / e - 1 - 2 * COST
        if exit_ == "trail": stop = max(stop, l)       # next hour's stop: under this hour's low
    return b[6][3] / e - 1 - 2 * COST
def sim2(entry, exit_, regime, green, nearhigh, gapf):
    tr = []
    for d, lst in byday.items():
        if regime and not iwm_ok.get(d, False): continue
        for s, x in sorted(lst, key=lambda t: -t[1]["dayret"]):
            if green and x["dayret"] <= 0: continue
            if nearhigh and x["range_pos"] < 0.7: continue
            g = x["gap"]
            if gapf == "0 to 15%" and not (0 <= g <= 0.15): continue
            if gapf == "no gap-down" and g < 0: continue
            r = trade2(x["bars"], entry, exit_)
            if r is None: continue
            tr.append((d, s, r)); break
    return tr
res = []
for key in itertools.product(("1h-high break", "1h-high break by 12:30", "held gap 10:30"), ("close", "trail", "2R"),
                             (False, True), (False, True), (False, True), ("any", "no gap-down", "0 to 15%")):
    tr = sim2(*key)
    a = st([t for t in tr if t[0] < "2026"]); b = st([t for t in tr if t[0] >= "2026"])
    if a and b: res.append((key, a, b, tr))
res.sort(key=lambda z: -z[1]["t"])
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
lab = lambda k: "%s|%s|%s|%s|%s|%s" % (k[0], k[1], "IWM>20d" if k[2] else "-", "green" if k[3] else "-", "nearHi" if k[4] else "-", k[5])
print("%d variants (cost %d bps a side), ranked by DEV t:" % (len(res), COST * 1e4))
for z in res[:15]: print("%-62s | %s | %s" % (lab(z[0]), f(z[1]), f(z[2])))
print("\nPRE-COMMITTED (best DEV t):", lab(res[0][0])); print("  DEV ", f(res[0][1])); print("  2026", f(res[0][2]))
print("top-10 DEV profitable in 2026: %d/10" % sum(z[2]["avg"] > 0 for z in res[:10]))
print("positive in both: %d/%d" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res)))
# effect of each filter, averaged over all other choices (a cleaner read than picking one winner)
for i, name in ((2, "IWM regime"), (3, "green day"), (4, "near high")):
    for v in (False, True):
        sub = [z for z in res if z[0][i] == v]
        print("%-10s %-5s  DEV avg %+.2f%%  2026 avg %+.2f%%" % (name, v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub])))
for v in ("any", "no gap-down", "0 to 15%"):
    sub = [z for z in res if z[0][5] == v]
    print("gap %-12s DEV avg %+.2f%%  2026 avg %+.2f%%" % (v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub])))
json.dump([{"key": list(z[0]), "dev": {k: float(v) for k, v in z[1].items()}, "hold": {k: float(v) for k, v in z[2].items()}, "trades": [[t[0], t[1], float(t[2])] for t in z[3]]} for z in res], open("mom2.json", "w"))
