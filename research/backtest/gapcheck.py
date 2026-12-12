import json, glob, os, sys, collections, math
import numpy as np
sys.path.insert(0, ".")
from events import load
# 5m data (large + small) over the last 60 days: same selection rule, decompose the short's P&L
rows = []
for folder in ("data", "small"):
    for f in glob.glob(folder + "/*.json"):
        x = load(f)
        if not x: continue
        dates, A, P = x
        dv = np.nansum(A[:, :, 3] * A[:, :, 4], axis=1)
        for j in range(21, len(dates)):
            pc = A[j - 1, 77, 3]; op = A[j, 0, 0]
            if pc < 10 or np.mean(dv[j - 20:j]) < 2e7: continue
            rows.append((dates[j].isoformat(), os.path.basename(f)[:-5], op / pc - 1, op, A[j, 0, 3], A[j, 6, 3], A[j, 77, 3],
                         A[j, 0, 1], A[j, 0, 2], A[j, 0, 4], np.mean(A[j - 5:j, 0, 4])))
by = collections.defaultdict(list)
for r in rows: by[r[0]].append(r)
seen = set(); S = []
for d, rr in sorted(by.items()):
    rr = [r for r in rr if r[1] not in seen or True]
    rr.sort(key=lambda r: -r[2]); S += rr[:20]
S = np.array([[r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in S], dtype=float)
gap, op, c935, c1000, cl, h0, l0 = S.T
print("picks", len(S), " median gap %+.1f%%" % (np.median(gap) * 100))
seg = lambda a, b: -(b / a - 1) * 1e4
print("short P&L, average bps per trade (before costs):")
print("  9:30 open  -> 9:35   : %+7.1f" % np.mean(seg(op, c935)))
print("  9:35       -> 10:00  : %+7.1f" % np.mean(seg(c935, c1000)))
print("  10:00      -> close  : %+7.1f" % np.mean(seg(c1000, cl)))
print("  open -> close total  : %+7.1f   (median %+.1f)" % (np.mean(seg(op, cl)), np.median(seg(op, cl))))
print("  9:35 -> close        : %+7.1f   (median %+.1f)" % (np.mean(seg(c935, cl)), np.median(seg(c935, cl))))
print("first 5-min bar: open is the bar's HIGH in %.0f%% of picks; avg (high-low)/open %.2f%%" % (100 * np.mean(op >= h0 * 0.9995), 100 * np.mean((h0 - l0) / op)))
