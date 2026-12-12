"""Round 7 on 1-minute Alpaca bars (2024-2026).
A) Momentum's 3 setups on the day after his screener fires (2,257 picks), on 5-minute bars built from 1-minute,
   orders filled on the 1-minute bars inside (buy-stop, stop checked first).
B) Shorting small-cap gap-ups (the side that keeps winning when buying loses): costs 0.3% a side plus a
   borrow/locate charge per trade of 1% or 2% (low floats are hard to borrow). Pick on 2024-25, read 2026 once."""
import json, os, glob, collections, itertools, math
import numpy as np
exec(open("m1test.py").read().split("def entries")[0])   # grid, ff, shares_on, daily, O
C = 0.003
picks = json.load(open("screener_picks.json"))
dinfo = {}
for s, R in daily.items():
    for i in range(21, len(R)):
        dinfo[(s, R[i][0])] = dict(pc=R[i - 1][4], op=R[i][1], pdh=R[i - 1][2], avgv=np.mean([r[5] for r in R[i - 21:i - 1]]),
                                   d1=R[i - 1][4] / R[i - 2][4] - 1, rv=R[i - 1][5] / max(1, np.mean([r[5] for r in R[i - 22:i - 2]])))
def five(A1):
    B = np.full((78, 5), np.nan)
    for j in range(78):
        seg = A1[O + 5 * j:O + 5 * j + 5]
        if np.all(np.isnan(seg[:, 3])): continue
        B[j] = (seg[0, 0], np.nanmax(seg[:, 1]), np.nanmin(seg[:, 2]), seg[-1, 3], np.nansum(seg[:, 4]))
    return B
def fill_long(A1, j0, trig, stop, exits, B):
    """buy-stop at trig during 5-min bar j0 and after (up to 3 bars); then manage on 1-min bars"""
    k = None
    for m in range(O + 5 * j0, min(O + 5 * (j0 + 3), 685)):
        if A1[m, 1] >= trig: k = m; e = max(A1[m, 0], trig); break
    if k is None or not (stop < e): return None
    stop = max(stop, e * 0.85); risk = e - stop; out = {}
    for ex in exits:
        st = stop; half = None; tgt = {"2R": e + 2 * risk, "3R": e + 3 * risk}.get(ex); r = None
        for m in range(k + 1, 686):
            o, h, l, c, v = A1[m]
            if np.isnan(c): continue
            if l <= st: x = min(st, o) / e - 1; r = x if half is None else 0.5 * half + 0.5 * x; break
            if tgt and h >= tgt: r = max(tgt, o) / e - 1; break
            if ex == "half 2R + trail" and half is None and h >= e + 2 * risk: half = 2 * risk / e; st = max(st, e)
            if ex in ("trail", "half 2R + trail") and (m - O) % 5 == 4 and m - k >= 5:   # at each 5-min close
                jb = (m - O) // 5
                if jb >= 1 and B[jb, 3] < B[jb - 1, 2]: x = c / e - 1; r = x if half is None else 0.5 * half + 0.5 * x; break
        if r is None: x = A1[685, 3] / e - 1; r = x if half is None else 0.5 * half + 0.5 * x
        out[ex] = float(r) - 2 * C
    return out
EXL = ("2R", "3R", "trail", "half 2R + trail", "close")
def setups(A1, info):
    B = five(A1); res = {}
    if np.isnan(B[0, 0]): return res
    c = B[:, 3]; v = np.nan_to_num(B[:, 4]); pv = np.cumsum(np.nan_to_num(c) * v); vv = np.cumsum(v); vw = pv / np.maximum(vv, 1)
    e9 = np.copy(c)
    for j in range(1, 78): e9[j] = e9[j - 1] if np.isnan(c[j]) else (2 / 10) * c[j] + (8 / 10) * e9[j - 1]
    avgv = np.nanmean(v[:12]) if np.nanmean(v[:12]) > 0 else 1
    for last, tag in ((18, "by 11:00"), (66, "by 2:30")):
        # 1) VWAP reclaim: a strong candle closes back above VWAP; the next dip holds VWAP/9EMA; buy its high break
        state = 0; key = "vwap reclaim " + tag
        for j in range(2, last):
            o, h, l, cl = B[j, :4]
            if np.isnan(cl): continue
            if state == 0 and cl < vw[j]: state = 1
            elif state == 1 and cl > vw[j] and o < vw[j] and (cl - o) >= 0.6 * (h - l): state = 2
            elif state == 2 and l <= max(vw[j], e9[j]) * 1.005 and cl > vw[j]:
                r = fill_long(A1, j + 1, h, min(l, vw[j]) * 0.998, EXL, B)
                if r: res[key] = r
                break
            elif state == 2 and cl < vw[j]: state = 1
        # 2) supply to demand: break of yesterday's high on volume, retest holds with a long lower wick; buy its high break
        lvl = info["pdh"]; broke = None; key = "supply->demand " + tag
        for j in range(1, last):
            o, h, l, cl = B[j, :4]
            if np.isnan(cl): continue
            if broke is None and cl > lvl and v[j] >= 1.5 * avgv and B[0, 0] < lvl * 1.02: broke = j
            elif broke is not None and j > broke and l <= lvl * 1.01 and cl > lvl and (min(o, cl) - l) >= 0.5 * (h - l):
                r = fill_long(A1, j + 1, h, l * 0.998, EXL, B)
                if r: res[key] = r
                break
            elif broke is not None and cl < lvl * 0.97: broke = None
        # 3) coiled breakout: 6 bars in a <=4% range under the high of day on fading volume, then a break on volume
        key = "coiled breakout " + tag
        for j in range(8, last):
            win = B[j - 6:j]
            if np.any(np.isnan(win[:, 3])): continue
            hi, lo = np.max(win[:, 1]), np.min(win[:, 2]); hod = np.nanmax(B[:j, 1])
            if (hi - lo) / lo <= 0.04 and hi >= hod * 0.97 and np.mean(v[j - 3:j]) < np.mean(v[j - 6:j - 3]):
                r = fill_long(A1, j, hi * 1.001, lo * 0.998, EXL, B)
                if r: res[key] = r
                break
    return res
# ---------- A) Momentum's setups on screener picks
mrows = []
mcache = {}
def m1(d):
    if d not in mcache:
        f = "alp/m1/%s.json" % d; mcache.clear(); mcache[d] = json.load(open(f)) if os.path.exists(f) else {}
    return mcache[d]
for p in sorted(picks, key=lambda p: p["d"]):
    M = m1(p["d"]); s = p["sym"]
    if s not in M or (s, p["d"]) not in dinfo: continue
    A1 = ff(grid(M[s], p["d"]))
    if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
    info = dinfo[(s, p["d"])]
    mrows.append(dict(s=s, d=p["d"], d1=info["d1"], rv=info["rv"], gap=info["op"] / info["pc"] - 1, R=setups(A1, info)))
print("A) screener picks with 1-minute bars next day:", len(mrows), " with a setup:", sum(1 for r in mrows if r["R"]))
def stt(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
by = collections.defaultdict(list)
for r in mrows: by[r["d"]].append(r)
RK = {"biggest day-1 gain": lambda r: -r["d1"], "highest rel volume": lambda r: -r["rv"], "gap up first": lambda r: -r["gap"]}
resA = []
names = sorted({k for r in mrows for k in r["R"]})
for su, ex, rk, K in itertools.product(names + ["any setup by 11:00", "any setup by 2:30"], EXL, RK, (1, 2)):
    tr = []
    for d in sorted(by):
        lst = sorted(by[d], key=RK[rk]); n = 0
        for r in lst:
            if n >= K: break
            ks = [k for k in r["R"] if (k.endswith(su[-8:]) if su.startswith("any") else k == su)]
            if not ks: continue
            tr.append((d, r["s"], np.mean([r["R"][k][ex] for k in ks[:1]]))); n += 1
    a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
    if a and b: resA.append(((su, ex, rk, K), a, b, tr))
resA.sort(key=lambda z: -z[1]["t"])
print("%d versions. Top 15 by 2024-25 t:" % len(resA))
for z in resA[:15]: print("%-26s %-15s %-19s %d" % z[0], "|", f(z[1]), "|", f(z[2]))
print("PRE-COMMITTED:", resA[0][0], "\n  2024-25", f(resA[0][1]), "\n  2026   ", f(resA[0][2]))
print("top-10 profitable in 2026: %d/10; positive in both: %d/%d" % (sum(z[2]["avg"] > 0 for z in resA[:10]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in resA), len(resA)))
for i, nm in ((0, "setup"), (1, "exit")):
    for vv_ in sorted({z[0][i] for z in resA}):
        sub = [z for z in resA if z[0][i] == vv_]
        print("  %-26s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %d/%d" % (vv_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
# ---------- B) shorting gap-ups
srows = []
for fpath in sorted(glob.glob("alp/m1/*.json")):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath))
    for s, b in M.items():
        if (s, d) not in dinfo: continue
        info = dinfo[(s, d)]; pc, op = info["pc"], info["op"]
        if not (1 <= pc < 20) or op < pc * 1.2: continue
        A1 = ff(grid(b, d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else op
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        E = {}
        # entries: short the open; short the break of the first 5-min low; short a failed pre-market high (under it at 9:45, break of 9:40-9:45 low)
        E["open"] = (O, A1[O, 0], max(pmh, A1[O, 0] * 1.15))
        l5 = np.nanmin(A1[O:O + 5, 2]); h5 = np.nanmax(A1[O:O + 5, 1])
        for m in range(O + 5, O + 60):
            if A1[m, 2] < l5: E["first 5-min low break"] = (m, min(A1[m, 0], l5), h5); break
        if A1[O + 15, 3] < pmh:
            lo = np.nanmin(A1[O + 10:O + 15, 2]); hi = np.nanmax(A1[O:O + 15, 1])
            for m in range(O + 15, O + 90):
                if A1[m, 2] < lo: E["failed pre-mkt high"] = (m, min(A1[m, 0], lo), hi); break
        R = {}
        for nm, (k, e, stop) in E.items():
            stop = min(max(stop, e * 1.03), e * 1.25); risk = stop - e; out = {}
            for ex in ("2R", "trail", "close"):
                st = stop; tgt = e - 2 * risk if ex == "2R" else None; r = None
                for m in range(k + 1, 686):
                    o, h, l, c, v = A1[m]
                    if h >= st: r = e / max(st, o) - 1 if False else (e - max(st, o)) / e; break
                    if tgt and l <= tgt: r = (e - min(tgt, o)) / e; break
                    if ex == "trail" and m - k >= 5: st = min(st, np.nanmax(A1[m - 5:m, 1]))
                if r is None: r = (e - A1[685, 3]) / e
                out[ex] = float(r) - 2 * C
            R[nm] = out
        srows.append(dict(s=s, d=d, gap=op / pc - 1, pmdv=pmdv, sh=shares_on(s, d) or 9e9, R=R))
print("\nB) gap-ups >= 20%% with 1-minute bars: %d" % len(srows))
bys = collections.defaultdict(list)
for r in srows: bys[r["d"]].append(r)
resB = []
for en, ex, G, rk, K, borrow in itertools.product(("open", "first 5-min low break", "failed pre-mkt high"), ("2R", "trail", "close"), (0.2, 0.4, 0.8),
                                                  ("biggest gap", "most pre-mkt $"), (1, 2), (0.01, 0.02)):
    tr = []
    for d in sorted(bys):
        lst = [r for r in bys[d] if r["gap"] >= G and en in r["R"]]
        lst.sort(key=(lambda r: -r["gap"]) if rk == "biggest gap" else (lambda r: -r["pmdv"]))
        for r in lst[:K]: tr.append((d, r["s"], r["R"][en][ex] - borrow))
    a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
    if a and b: resB.append(((en, ex, G, rk, K, borrow), a, b, tr))
resB.sort(key=lambda z: -z[1]["t"])
print("%d versions. Top 15 by 2024-25 t:" % len(resB))
for z in resB[:15]: print("%-22s %-6s gap>=%2d%% %-15s %d borrow %d%%" % (z[0][0], z[0][1], z[0][2] * 100, z[0][3], z[0][4], z[0][5] * 100), "|", f(z[1]), "|", f(z[2]))
print("PRE-COMMITTED:", resB[0][0], "\n  2024-25", f(resB[0][1]), "\n  2026   ", f(resB[0][2]))
print("top-10 profitable in 2026: %d/10; positive in both: %d/%d" % (sum(z[2]["avg"] > 0 for z in resB[:10]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in resB), len(resB)))
for i, nm in ((0, "entry"), (1, "exit"), (2, "gap"), (5, "borrow")):
    for vv_ in sorted({z[0][i] for z in resB}, key=str):
        sub = [z for z in resB if z[0][i] == vv_]
        print("  %-22s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %d/%d" % (vv_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
json.dump({"A": [{"key": list(map(str, z[0])), "a": z[1], "b": z[2], "trades": z[3]} for z in resA],
           "B": [{"key": list(map(str, z[0])), "a": z[1], "b": z[2], "trades": z[3]} for z in resB]}, open("m1more.json", "w"), default=float)
