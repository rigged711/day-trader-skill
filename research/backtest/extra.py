import json, collections, numpy as np, glob, os, sys
sys.argv=['x']; from bt import load
D = json.load(open("trades_base.json")); cut = D["cut"]
# 1. cherry-pick: each (strategy, stock) combo's train P&L -> take top 100, see test
agg = collections.defaultdict(lambda: [[], []])
for name, tr in D["trades"].items():
    for d, s, r, R in tr: agg[(name, s)][d >= cut].append(r)
pairs = [(np.sum(v[0]), k, v) for k, v in agg.items() if len(v[0]) >= 5]
pairs.sort(key=lambda x: -x[0])
for top in (20, 100, 500):
    sel = pairs[:top]
    tr = [x for p in sel for x in p[2][0]]; te = [x for p in sel for x in p[2][1]]
    print("cherry-pick top %3d stock+strategy combos: train avg %+6.1f bps/trade (win %2.0f%%) -> test avg %+6.1f bps/trade (win %2.0f%%), test trades %d"
          % (top, np.mean(tr) * 1e4, np.mean(np.array(tr) > 0) * 100, np.mean(te) * 1e4, np.mean(np.array(te) > 0) * 100, len(te)))
print("  e.g. best combos:", [(k[1], k[0][:30], "%.0f%%" % (s * 100)) for s, k, v in pairs[:3]])
# 2. benchmarks
bh, intra, n = [], [], 0
for f in glob.glob("data/*.json"):
    x = load(f)
    if not x: continue
    dates, A = x
    j0 = [j for j, d in enumerate(dates) if d.isoformat() >= cut][0]
    bh.append(A[-1, 76, 3] / A[j0, 0, 0] - 1)
    intra.append(np.mean(A[j0:, 76, 3] / A[j0:, 0, 0] - 1))
print("test period %s -> %s: buy & hold every stock, equal weight: %+.1f%% (median %+.1f%%)" % (cut, "2026-12-11", np.mean(bh) * 100, np.median(bh) * 100))
print("buy every stock at the open, sell 15:55, every day: avg %+.1f bps/day gross" % (np.mean(intra) * 1e4))
