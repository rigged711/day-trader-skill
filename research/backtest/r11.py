"""Round 11: make the gap-up short (the leg that held up best) more profitable, then size the two legs.
Every version is chosen on 2024-25 only; 2026 is read once for the pre-committed pick.
Costs 0.3% a side plus a 1% borrow charge a trade. 1-minute Alpaca bars."""
import json, os, glob, collections, itertools, math
import numpy as np
exec(open("m1test.py").read().split("def entries")[0])   # grid, ff, shares_on, daily, O
C, BORROW = 0.003, 0.01
dinfo = {}
for s, R in daily.items():
    for i in range(1, len(R)): dinfo[(s, R[i][0])] = (R[i - 1][4], R[i][1])

def run_exit(A1, k, e, stop, mode):
    """short from minute k at price e. returns gross return (before costs)"""
    risk = stop - e
    def leg(tgt, trail, st=stop):
        for m in range(k + 1, 686):
            o, h, l, c, v = A1[m]
            if h >= st: return (e - max(st, o)) / e
            if tgt and l <= tgt: return (e - min(tgt, o)) / e
            if trail and m - k >= 5: st = min(st, np.nanmax(A1[m - 5:m, 1]))
        return (e - A1[685, 3]) / e
    if mode == "1.5R": return leg(e - 1.5 * risk, False)
    if mode == "2R": return leg(e - 2 * risk, False)
    if mode == "3R": return leg(e - 3 * risk, False)
    if mode == "close": return leg(None, False)
    if mode == "half 1R, rest trail": return 0.5 * leg(e - risk, False) + 0.5 * leg(None, True)
    if mode == "half 2R, rest close": return 0.5 * leg(e - 2 * risk, False) + 0.5 * leg(None, False)
EXITS = ("1.5R", "2R", "3R", "close", "half 1R, rest trail", "half 2R, rest close")

rows = []
for fpath in sorted(glob.glob("alp/m1/*.json")):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath))
    for s, b in M.items():
        if (s, d) not in dinfo: continue
        pc, op = dinfo[(s, d)]
        if not (1 <= pc < 20) or op < pc * 1.3: continue
        A1 = ff(grid(b, d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else op
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        tp = (A1[:, 1] + A1[:, 2] + A1[:, 3]) / 3; vv = np.nan_to_num(A1[:, 4])
        cv = np.cumsum(np.where(np.arange(len(vv)) >= O, np.nan_to_num(tp) * vv, 0)); cw = np.cumsum(np.where(np.arange(len(vv)) >= O, vv, 0))
        E = {}
        for nm, chk in (("failed PMH 9:45", 15), ("failed PMH 10:00", 30)):
            if A1[O + chk - 1, 3] < pmh:
                lo = np.nanmin(A1[O + chk - 5:O + chk, 2])
                for m in range(O + chk, O + 90):
                    if A1[m, 2] < lo:
                        E[nm] = (m, min(A1[m, 0], lo), np.nanmax(A1[O:m, 1]))
                        if nm == "failed PMH 9:45" and cw[m - 1] > 0 and min(A1[m, 0], lo) < cv[m - 1] / cw[m - 1]:
                            E["failed PMH 9:45, under VWAP"] = E[nm]
                        break
        l5 = np.nanmin(A1[O:O + 5, 2]); h5 = np.nanmax(A1[O:O + 5, 1])
        for m in range(O + 5, O + 60):
            if A1[m, 2] < l5: E["first 5-min low break"] = (m, min(A1[m, 0], l5), h5); break
        R = {}
        for nm, (k, e, hod) in E.items():
            for sn, sp in (("HOD", hod), ("HOD +2%", hod * 1.02)):
                stop = min(max(sp, e * 1.03), e * 1.25)
                for ex in EXITS: R[(nm, sn, ex)] = float(run_exit(A1, k, e, stop, ex)) - 2 * C - BORROW
        rows.append(dict(s=s, d=d, gap=op / pc - 1, pmdv=pmdv, px=op, sh=shares_on(s, d) or 9e9, R=R))
print("gap-ups >= 30%%: %d" % len(rows))

def stt(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()])
    return dict(n=len(r), avg=r.mean(), med=float(np.median(r)), win=(r > 0).mean(), t=dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12))
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
bys = collections.defaultdict(list)
for r in rows: bys[r["d"]].append(r)
FILT = {"none": lambda r: True, "under 20M shares": lambda r: r["sh"] < 2e7, "price >= $3": lambda r: r["px"] >= 3}
ENTRIES = ("failed PMH 9:45", "failed PMH 10:00", "failed PMH 9:45, under VWAP", "first 5-min low break")
res = []
for en, sn, ex, G, rk, K, fl in itertools.product(ENTRIES, ("HOD", "HOD +2%"), EXITS, (0.3, 0.4, 0.6), ("most pre-mkt $", "biggest gap"), (1, 2), FILT):
    key = (en, sn, ex); tr = []
    for d in sorted(bys):
        lst = [r for r in bys[d] if r["gap"] >= G and key in r["R"] and FILT[fl](r)]
        lst.sort(key=(lambda r: -r["gap"]) if rk == "biggest gap" else (lambda r: -r["pmdv"]))
        for r in lst[:K]: tr.append((d, r["s"], r["R"][key]))
    a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
    if a and b: res.append(((en, sn, ex, G, rk, K, fl), a, b, tr))
BASE = ("failed PMH 9:45", "HOD", "2R", 0.4, "most pre-mkt $", 1, "none")
base = [z for z in res if z[0] == BASE][0]
print("current rule:", "\n  2024-25", f(base[1]), "\n  2026   ", f(base[2]))
# pick by 2024-25 t-statistic (consistency), not average: the average rewards one lucky trade
res.sort(key=lambda z: -z[1]["t"])
print("%d versions. Top 12 by 2024-25 t:" % len(res))
for z in res[:12]: print("%-27s %-7s %-19s gap>=%2d%% %-14s %d %-16s" % (z[0][0], z[0][1], z[0][2], z[0][3] * 100, z[0][4], z[0][5], z[0][6]), "|", f(z[1]), "|", f(z[2]))
pick = res[0]
print("PRE-COMMITTED:", pick[0], "\n  2024-25", f(pick[1]), "\n  2026   ", f(pick[2]))
print("top-10 by dev t profitable in 2026: %d/10; positive in both: %d/%d; beat the current rule in 2026: %d/10"
      % (sum(z[2]["avg"] > 0 for z in res[:10]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res), sum(z[2]["avg"] > base[2]["avg"] for z in res[:10])))
for i, nm in ((0, "entry"), (1, "stop"), (2, "exit"), (3, "gap"), (4, "rank"), (5, "per day"), (6, "filter")):
    for v_ in sorted({z[0][i] for z in res}, key=str):
        sub = [z for z in res if z[0][i] == v_]
        print("  %-8s %-27s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %3d/%d" % (nm, v_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))

# sizing: long leg (hot-filter 1-min rule) + short leg; fractions chosen on 2024-25 only (best return with worst drop under 30%)
L = json.load(open("best_rules.json"))["long"]
def sim(parts, lo, hi):
    by = collections.defaultdict(list)
    for fr, tr in parts:
        for t in tr:
            if lo <= t[0] < hi: by[t[0]].append((fr, t[2]))
    eq = 1.0; peak = 1.0; dd = 0
    for d in sorted(by):
        eq *= 1 + sum(fr * r for fr, r in by[d]); peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd
out = {}
for nm, S in (("current short", base[3]), ("new short", pick[3])):
    grid_ = []
    for fl_, fs_ in itertools.product((0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5), (0.05, 0.1, 0.15, 0.2, 0.25, 0.3)):
        a = sim([(fl_, L), (fs_, S)], "2024", "2026"); b = sim([(fl_, L), (fs_, S)], "2026", "2027"); c = sim([(fl_, L), (fs_, S)], "2024", "2027")
        grid_.append(((fl_, fs_), a, b, c))
    ok = [g for g in grid_ if g[1][1] > -0.30]; best = max(ok, key=lambda g: g[1][0])
    print("%s: sizing picked on 2024-25 = long %d%% short %d%% | 2024-25 x%.2f dd %.0f%% | 2026 x%.2f dd %.0f%% | 3y $25k -> $%.0f dd %.0f%%"
          % (nm, best[0][0] * 100, best[0][1] * 100, best[1][0], best[1][1] * 100, best[2][0], best[2][1] * 100, 25000 * best[3][0], best[3][1] * 100))
    cur = [g for g in grid_ if g[0] == (0.25, 0.1)][0]
    print("   at long 25%% short 10%%: 3y $25k -> $%.0f dd %.0f%% (2026 x%.2f)" % (25000 * cur[3][0], cur[3][1] * 100, cur[2][0]))
    out[nm] = dict(pick=best[0], dev=best[1], hold=best[2], all3=best[3], at_25_10=cur[3])
json.dump({"n_versions": len(res), "base": [base[1], base[2]], "pick": [list(map(str, pick[0])), pick[1], pick[2]],
           "top": [[list(map(str, z[0])), z[1], z[2]] for z in res[:30]], "sizing": out, "new_short_trades": pick[3]},
          open("r11.json", "w"), default=float)
