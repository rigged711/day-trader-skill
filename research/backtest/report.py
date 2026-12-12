import json, sys, os, collections, math
import numpy as np
B = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(B + "/trades_%s.json" % (sys.argv[1] if len(sys.argv) > 1 else "base")))
cut = D["cut"]

def stats(tr):
    if not tr: return None
    r = np.array([t[2] for t in tr])
    byday = collections.defaultdict(list)
    for t in tr: byday[t[0]].append(t[2])
    dr = np.array([np.mean(v) for _, v in sorted(byday.items())])
    sh = dr.mean() / dr.std() * math.sqrt(252) if len(dr) > 2 and dr.std() > 0 else 0
    # t-stat clustered by day (trades same day are correlated)
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return dict(n=len(r), days=len(dr), bps=r.mean() * 1e4, win=(r > 0).mean() * 100,
                day_bps=dr.mean() * 1e4, sharpe=sh, t=t, total=np.prod(1 + dr) - 1)

rows = []
for name, tr in D["trades"].items():
    a = stats([t for t in tr if t[0] < cut]); b = stats([t for t in tr if t[0] >= cut])
    if a and b: rows.append((name, a, b))
rows.sort(key=lambda x: -x[1]["t"])
fmt = "%-48s | %5d %6.1f %4.0f%% %5.1f %5.2f | %5d %6.1f %4.0f%% %5.1f %5.2f %7.1f%%"
print("%-48s | %5s %6s %5s %5s %5s | %5s %6s %5s %5s %5s %8s" % ("strategy (cost %.0f bps/side)" % (D["cost"] * 1e4), "n", "bps", "win", "t", "Shrp", "n", "bps", "win", "t", "Shrp", "test $"))
print("%-48s | %-31s | %s" % ("", "TRAIN (first half)", "TEST (second half, unseen)"))
for name, a, b in rows[: int(os.environ.get("TOP", 25))]:
    print(fmt % (name[:48], a["n"], a["bps"], a["win"], a["t"], a["sharpe"], b["n"], b["bps"], b["win"], b["t"], b["sharpe"], b["total"] * 100))
print("...")
for name, a, b in rows[-5:]:
    print(fmt % (name[:48], a["n"], a["bps"], a["win"], a["t"], a["sharpe"], b["n"], b["bps"], b["win"], b["t"], b["sharpe"], b["total"] * 100))
# honesty check: how well does train rank predict test?
ta = np.array([r[1]["t"] for r in rows]); tb = np.array([r[2]["t"] for r in rows])
print("\nconfigs:", len(rows), " corr(train t, test t) = %.2f" % np.corrcoef(ta, tb)[0, 1])
sel = [r for r in rows if r[1]["t"] > 2 and r[1]["n"] >= 200]
print("passed train (t>2, n>=200):", len(sel), " of those positive in test:", sum(r[2]["bps"] > 0 for r in sel),
      " significant in test (t>2):", sum(r[2]["t"] > 2 for r in sel))
