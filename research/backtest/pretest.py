"""Fair pre-market test on 1-minute bars (Alpaca SIP, 2024-2026). Universe: every stock with a prior close of $1-20
that traded >= 10% above that close before 9:25, whether or not it held into the open.
Entry: the first 1-minute break of the running pre-market high between 8:00 and 9:25 at a moment when the stock is
already >= G above the prior close AND its pre-market dollar volume so far is >= X. Nothing after the entry is used to choose.
Exits: 9:31 open, 9:45, 10:00, 2R, trailing (prior 3-minute low), 15:55. Stop under the last 10 minutes' low (capped 15%).
Costs: 0.6% for the pre-market side, 0.3% for a regular-session exit. Pick on 2024-25, read 2026 once."""
import json, os, glob, collections, itertools, math
import numpy as np
exec(open("m1test.py").read().split("def entries")[0])   # grid, ff, shares_on, daily, O
pc_of = {}
for s, R in daily.items():
    for i in range(1, len(R)): pc_of[(s, R[i][0])] = (R[i - 1][4], R[i][1])
EXP = ("9:31 open", "9:45", "10:00", "2R", "trail", "close")
def manage2(A, k, e, stop):
    if stop >= e * 0.99: stop = e * 0.99
    stop = max(stop, e * 0.85); risk = e - stop; out = {}
    for ex in EXP:
        st = stop; end = {"9:31 open": 331, "9:45": 345, "10:00": 360}.get(ex, 685); tgt = e + 2 * risk if ex == "2R" else None; r = None
        for m in range(k + 1, end + 1):
            o, h, l, c, v = A[m]
            if np.isnan(c) or (v == 0 and m < O): continue
            if l <= st: r = (min(st, o) / e - 1, m < O); break
            if tgt and h >= tgt: r = (max(tgt, o) / e - 1, m < O); break
            if ex == "trail" and m - k >= 3: st = max(st, np.nanmin(A[m - 3:m, 2]))
        if r is None: r = ((A[331, 0] if ex == "9:31 open" else A[end, 3]) / e - 1, False)
        out[ex] = (float(r[0]) - 0.006 - (0.006 if r[1] else 0.003))
    return out
rows = []
for f in sorted(glob.glob("alp/pm5/*.json")):
    d = os.path.basename(f)[:-5]; movers = json.load(open(f))
    if not movers: continue
    M = json.load(open("alp/m1/%s.json" % d)) if os.path.exists("alp/m1/%s.json" % d) else {}
    for s in movers:
        if s not in M or (s, d) not in pc_of: continue
        pc, op = pc_of[(s, d)]
        A = ff(grid(M[s], d))
        if np.isnan(A[685, 3]) or np.isnan(A[331, 0]): continue
        pv = np.nancumsum(np.nan_to_num(A[:, 3]) * A[:, 4]); sh = shares_on(s, d) or 9e9
        out = {}
        for G, X in itertools.product((0.10, 0.20, 0.40), (0, 5e5, 2e6)):
            runh = np.nan
            for k in range(0, 325):
                h, v = A[k, 1], A[k, 4]
                if np.isnan(h) or v == 0: continue
                if k >= 240 and runh == runh and h > runh and max(A[k, 0], runh) >= pc * (1 + G) and pv[k - 1] >= X:
                    e = max(A[k, 0], runh)
                    out["%g|%g" % (G, X)] = dict(k=k, dv=float(pv[k - 1]), r=manage2(A, k, e, np.nanmin(A[max(0, k - 10):k + 1, 2])))
                    break
                runh = h if runh != runh else max(runh, h)
        if out: rows.append(dict(s=s, d=d, sh=sh, gap=op / pc - 1, E=out))
print("mover stock-days with an entry:", len(rows), "| of them opened >= +10%:", sum(r["gap"] >= 0.10 for r in rows))
byday = collections.defaultdict(list)
for r in rows: byday[r["d"]].append(r)
def sim(G, X, ex, rank, flt, K):
    key = "%g|%g" % (G, X); tr = []
    for d in sorted(byday):
        lst = [r for r in byday[d] if key in r["E"] and (not flt or r["sh"] < 20e6)]
        lst.sort(key=(lambda r: r["E"][key]["k"]) if rank == "first to trigger" else (lambda r: -r["E"][key]["dv"]) if rank == "most $ volume" else (lambda r: r["sh"]))
        # only trades whose entry time comes before the next one's is realistic for "first to trigger"; for the others,
        # the ranking uses pre-market volume at each one's own entry, an approximation
        for r in lst[:K]: tr.append((d, r["s"], r["E"][key]["r"][ex]))
    return tr
def st(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
res = []
for key in itertools.product((0.10, 0.20, 0.40), (0, 5e5, 2e6), EXP, ("first to trigger", "most $ volume", "smallest float"), (False, True), (1, 2)):
    tr = sim(*key); a = st([t for t in tr if t[0] < "2026"]); b = st([t for t in tr if t[0] >= "2026"])
    if a and b: res.append((key, a, b, tr))
res.sort(key=lambda z: -z[1]["t"])
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
lab = lambda k: "up>=%2d%% pm$>=%-4s %-9s %-16s %-7s %d" % (k[0] * 100, "%gM" % (k[1] / 1e6), k[2], k[3], "flt<20M" if k[4] else "-", k[5])
print("%d versions. Top 20 by 2024-25 t:" % len(res))
for z in res[:20]: print(lab(z[0]), "|", f(z[1]), "|", f(z[2]))
print("\nPRE-COMMITTED:", lab(res[0][0])); print("  2024-25", f(res[0][1])); print("  2026   ", f(res[0][2]))
print("top-10 profitable in 2026: %d/10; positive in both: %d/%d" % (sum(z[2]["avg"] > 0 for z in res[:10]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res)))
for i, name in ((0, "up%"), (1, "pre-mkt $vol"), (2, "exit"), (3, "rank"), (4, "float<20M")):
    print("by %s:" % name)
    for v in sorted({z[0][i] for z in res}, key=str):
        sub = [z for z in res if z[0][i] == v]
        print("  %-18s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0: %d/%d" % (v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
json.dump([{"key": list(map(str, z[0])), "a": z[1], "b": z[2], "trades": z[3]} for z in res], open("pretest.json", "w"), default=float)
