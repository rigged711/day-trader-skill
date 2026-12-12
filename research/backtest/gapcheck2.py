import json, numpy as np, sys
sys.path.insert(0, ".")
from events import load
D = json.load(open("daily3y.json"))
# hourly-derived picks over the overlap window, compare open/close against 5m bars
by = {}
for s, rows in D.items():
    for i in range(21, len(rows)):
        d = rows[i][0]
        if d < "2026-09-18": continue
        pc = rows[i - 1][4]
        if pc < 10: continue
        by.setdefault(d, []).append((rows[i][1] / pc - 1, s, rows[i][1], rows[i][4], pc))
cmp = []
cache = {}
for d, rr in sorted(by.items()):
    rr.sort(reverse=True)
    for g, s, o_h, c_h, pc in rr[:20]:
        if s not in cache:
            x = None
            for folder in ("data", "small"):
                try: x = load("%s/%s.json" % (folder, s)); break
                except FileNotFoundError: pass
            cache[s] = x
        x = cache[s]
        if not x: continue
        dates, A, P = x
        ds = [t.isoformat() for t in dates]
        if d not in ds: continue
        j = ds.index(d)
        cmp.append((s, d, g, o_h, A[j, 0, 0], c_h, A[j, 77, 3]))
cmp.sort(key=lambda r: -abs(r[3] / r[4] - 1))
print("hourly vs 5m on the same picks: n=%d" % len(cmp))
print("median |hourly open / 5m open - 1| = %.2f%%" % (100 * np.median([abs(r[3] / r[4] - 1) for r in cmp])))
print("short open->close using HOURLY prices: %+.1f bps   using 5m prices: %+.1f bps" % (
    np.mean([-(r[5] / r[3] - 1) for r in cmp]) * 1e4, np.mean([-(r[6] / r[4] - 1) for r in cmp]) * 1e4))
print("largest disagreements (sym, date, gap by hourly, hourly open, 5m open, hourly close, 5m close):")
for r in cmp[:8]: print("  ", r[0], r[1], "%+.0f%%" % (r[2] * 100), *("%.2f" % v for v in r[3:]))
