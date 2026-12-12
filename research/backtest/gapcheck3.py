import json, numpy as np, sys, collections, os
sys.path.insert(0, ".")
from events import load
D = json.load(open("daily3y.json"))
picks = collections.defaultdict(list)
for s, rows in D.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    for i in range(21, len(rows)):
        d = rows[i][0]
        if d < "2026-09-18": continue
        pc = rows[i - 1][4]
        adv = np.mean([r[4] * r[5] for r in rows[i - 20:i]])
        if pc < 10 or adv < 2e7: continue
        picks[d].append((rows[i][1] / pc - 1, s, adv))
cache = {}
def bars(s):
    if s not in cache:
        cache[s] = None
        for folder in ("data", "small"):
            if os.path.exists("%s/%s.json" % (folder, s)): cache[s] = load("%s/%s.json" % (folder, s)); break
    return cache[s]
seg = collections.defaultdict(list); info = []
for d, rr in sorted(picks.items()):
    rr.sort(reverse=True)
    for g, s, adv in rr[:20]:
        x = bars(s)
        if not x: seg["missing"].append(1); continue
        dates, A, P = x; ds = [t.isoformat() for t in dates]
        if d not in ds: seg["missing"].append(1); continue
        j = ds.index(d); o = A[j, 0, 0]
        pts = {"9:35": A[j, 0, 3], "9:45": A[j, 2, 3], "10:00": A[j, 5, 3], "11:00": A[j, 17, 3], "close": A[j, 77, 3]}
        prev = o
        for k, v in pts.items():
            seg[k].append(-(v / prev - 1)); prev = v
        info.append((s, d, g, adv, -(A[j, 77, 3] / o - 1), (A[j, 0, 1] - A[j, 0, 2]) / o))
print("picks %d (missing 5m data: %d)" % (len(info), len(seg["missing"])))
print("SHORT P&L by segment, avg bps:", ", ".join("%s %+.1f" % (k, np.mean(v) * 1e4) for k, v in seg.items() if k != "missing"))
tot = np.array([i[4] for i in info])
print("open->close: mean %+.1f bps, median %+.1f, win %.0f%%" % (tot.mean() * 1e4, np.median(tot) * 1e4, (tot > 0).mean() * 100))
advs = np.array([i[3] for i in info]); g = np.array([i[2] for i in info])
for lo, hi in ((2e7, 5e7), (5e7, 2e8), (2e8, 1e13)):
    m = (advs >= lo) & (advs < hi)
    print("  avg $vol %4.0fM-%5.0fM: n=%3d  short %+6.1f bps" % (lo / 1e6, min(hi, 99999e6) / 1e6, m.sum(), tot[m].mean() * 1e4))
for lo, hi in ((0, .03), (.03, .06), (.06, .15), (.15, 9)):
    m = (g >= lo) & (g < hi)
    print("  gap %3.0f%%-%3.0f%%: n=%3d  short %+6.1f bps" % (lo * 100, hi * 100, m.sum(), tot[m].mean() * 1e4))
print("  first 5-min bar range (high-low)/open: median %.2f%%" % (np.median([i[5] for i in info]) * 100))
print("top contributors:", sorted(info, key=lambda i: -i[4])[:5])
print("worst:", sorted(info, key=lambda i: i[4])[:3])
