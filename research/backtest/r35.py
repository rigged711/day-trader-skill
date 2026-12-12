"""Round 35: the best version as one account, Jan 2024 - Dec 2026, from $25,000.
Long: the A+ setup with the 10%-above-VWAP rule (r34c), 1% or 2% risk a trade, at most 40% of the account.
Short: the 10:00 short (best_rules4.json, point-in-time), 20% of the account. Both can run the same day."""
import json, pickle, collections, numpy as np
T = pickle.load(open("r34.pkl", "rb"))
L = [t for t in T if t["i"] == 0 and t["gap"] >= 1.6 and t["vw"] > 1.10 and t["d"] >= "2024"]
S = json.load(open("best_rules4.json"))["short"]
ev = collections.defaultdict(list)
for t in L: ev[t["d"]].append(("L", t))
for d, s, r in S: ev[d].append(("S", r))
def run(lrisk, use_l=True, use_s=True):
    eq = peak = 25000.0; dd = 0; yr = {}; n = collections.Counter(); daysg = []
    for d in sorted(ev):
        start = eq; pnl = 0
        for kind, x in ev[d]:
            if kind == "L" and use_l: pnl += min(lrisk * start / x["risk"], 0.4 * start) * x["risk"] * x["R1.5"]; n["L"] += 1
            if kind == "S" and use_s: pnl += 0.2 * start * x; n["S"] += 1
        if pnl: daysg.append(pnl > 0)
        eq += pnl; peak = max(peak, eq); dd = min(dd, eq / peak - 1); yr[d[:4]] = round(eq)
    return eq, dd, yr, dict(n), np.mean(daysg)
for nm, a in (("long only, 1% risk", (0.01, True, False)), ("long only, 2% risk", (0.02, True, False)), ("short only, 20%", (0.01, False, True)),
              ("long 1% + short", (0.01, True, True)), ("long 2% + short", (0.02, True, True))):
    eq, dd, yr, n, g = run(*a); print("%-20s $%9.0f worst drop %4.0f%% green days %2.0f%% trades %s by year %s" % (nm, eq, 100 * dd, 100 * g, n, yr))
