"""Round 17: more trades for the long that works. Momentum's filtered long (start of day green, above VWAP, 5-min
9 > 20 > 50 EMA) tried on a wider pool and at other times.
  stocks:  screener picks (current) / gap-ups 10%+ (prior close $1-20) / both
  time:    10:00, 10:30 (current), 11:00: the window from 9:30 must have closed green; buy the next minute's open,
           stop at the window's low (at most 20% away)
  rank:    close near the prior day's high (current) / biggest gap / most pre-market dollars
  select:  'first' = top-ranked green stock, skipped if it fails VWAP/EMA (current); 'walk' = first that passes all
  hot:     none / own last 10 signals net positive (current)
  exit:    half at +20% then trail under the last 15-min low (current) / all out at +20% / hold to 15:25
One trade a day. 0.3% a side. Chosen on 2024-25 by t-statistic; 2026 read once."""
import json, os, glob, collections, itertools, math
import numpy as np
from multiprocessing import Pool
exec(open("r12.py").read().split("def one_day")[0])   # grid, ff, bars, ema, picks, pc_op, daily, O, C
rp_of = {}
for s, R in daily.items():
    for i in range(1, len(R)):
        p = R[i - 1]; rp_of[(s, R[i][0])] = (p[4] - p[3]) / max(1e-9, p[2] - p[3])
TIMES = {"10:00": 360, "10:30": 390, "11:00": 420}
EXITS = ("half +20% then trail", "+20% all out", "hold to 15:25")
def exits(A, k, e, stop):
    out = {}
    for ex in EXITS:
        st = stop; half = None; armed = False; r = None
        for m in range(k, 686):
            o, h, l, c, v = A[m]
            if l <= st: x = min(st, o) / e - 1; r = x if half is None else 0.5 * half + 0.5 * x; break
            if ex == "+20% all out" and h >= e * 1.2: r = max(e * 1.2, o) / e - 1; break
            if ex == "half +20% then trail" and half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
            if armed and m >= k + 3: st = max(st, np.nanmin(A[m - 15:m, 2]))
        if r is None: x = A[685, 3] / e - 1; r = x if half is None else 0.5 * half + 0.5 * x
        out[ex] = float(r) - 2 * C
    return out
def one_day(fpath):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath)); rows = []
    for s, b in M.items():
        if (s, d) not in pc_op: continue
        pc, op = pc_op[(s, d)]
        ip = (s, d) in picks; ig = 1 <= pc < 20 and op >= 1.1 * pc
        if not (ip or ig): continue
        A = ff(grid(b, d))
        if np.isnan(A[O, 0]) or np.isnan(A[685, 3]): continue
        o, h, l, c, v = bars(A, 5); tp = (h + l + c) / 3; live = np.arange(len(c)) >= O // 5
        pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0))
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50)
        pmdv = float(np.nansum(np.nan_to_num(A[:O - 2, 3]) * A[:O - 2, 4]))
        T = {}
        for tn, k in TIMES.items():
            if not A[k - 1, 3] > A[O, 0]: continue
            j = k // 5 - 1; ok = bool(c[j] > pv[j] / max(vv[j], 1e-9) and e9[j] > e20[j] > e50[j])
            e = A[k, 0]; lo = np.nanmin(A[O:k, 2]); stop = max(lo, e * 0.8)
            if not (e > stop): continue
            T[tn] = (ok, exits(A, k, e, stop))
        if T: rows.append(dict(s=s, d=d, ip=ip, ig=ig, rp=rp_of.get((s, d), 0), gap=op / pc - 1, pmdv=pmdv, T=T))
    return rows
def stt(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); b = collections.defaultdict(list)
    for t in tr: b[t[0]].append(t[2])
    dr = np.array([np.mean(x) for x in b.values()])
    return dict(n=len(r), avg=float(r.mean()), win=float((r > 0).mean()), t=float(dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)))
f = lambda s: "n=%3d avg %+6.2f%% win %2.0f%% t%+4.1f" % (s["n"], 100 * s["avg"], 100 * s["win"], s["t"])
if __name__ == "__main__":
    with Pool(4) as P: rows = [r for rs in P.imap(one_day, sorted(glob.glob("alp/m1/*.json")), chunksize=4) for r in rs]
    by = collections.defaultdict(list)
    for r in rows: by[r["d"]].append(r)
    RK = {"close near high": lambda r: -r["rp"], "biggest gap": lambda r: -r["gap"], "most pre-market $": lambda r: -r["pmdv"]}
    UNI = {"screener picks": lambda r: r["ip"], "gap-ups 10%+": lambda r: r["ig"], "both": lambda r: True}
    res = []
    for uni, tn, rk, sel, hot, ex in itertools.product(UNI, TIMES, RK, ("first", "walk"), (0, 10), EXITS):
        stream = []   # (d, s, ret, take)
        for d in sorted(by):
            c_ = sorted([r for r in by[d] if UNI[uni](r) and tn in r["T"]], key=RK[rk])
            if not c_: continue
            if sel == "first": x = c_[0]; stream.append((d, x["s"], x["T"][tn][1][ex], x["T"][tn][0]))
            else:
                w = [r for r in c_ if r["T"][tn][0]]
                if w: stream.append((d, w[0]["s"], w[0]["T"][tn][1][ex], True))
        tr = []; hist = []
        for t in stream:
            if t[3] and (hot == 0 or (len(hist) >= 10 and sum(hist[-10:]) > 0)): tr.append(t[:3])
            hist.append(t[2])
        a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
        if a and b: res.append(((uni, tn, rk, sel, hot, ex), a, b, tr))
    CUR = ("screener picks", "10:30", "close near high", "first", 10, "half +20% then trail")
    cur = [z for z in res if z[0] == CUR][0]
    print("current long:", f(cur[1]), "|", f(cur[2]))
    res.sort(key=lambda z: -z[1]["t"])
    print("%d versions. Top 15 by 2024-25 t:" % len(res))
    for z in res[:15]: print("%-14s %s %-17s %-5s hot%2d %-20s" % z[0], "|", f(z[1]), "|", f(z[2]))
    pick = res[0]
    print("PRE-COMMITTED:", pick[0], "|", f(pick[1]), "|", f(pick[2]))
    print("positive in both: %d/%d; top-10 profitable in 2026: %d/10" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res), sum(z[2]["avg"] > 0 for z in res[:10])))
    for i, nm in enumerate(("stocks", "time", "rank", "select", "hot", "exit")):
        for v_ in sorted({z[0][i] for z in res}, key=str):
            sub = [z for z in res if z[0][i] == v_]
            print("  %-7s %-20s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %3d/%d" % (nm, v_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
    json.dump({"n": len(res), "cur": [cur[1], cur[2]], "pick": [list(map(str, pick[0])), pick[1], pick[2], pick[3]],
               "top": [[list(map(str, z[0])), z[1], z[2], z[3]] for z in res[:30]]}, open("r17.json", "w"))
