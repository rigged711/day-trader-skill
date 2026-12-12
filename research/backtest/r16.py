"""Round 16: last two ideas for the round 11 short (failed pre-market high at 10:00, gap 60%+, open $3+, 2R, 1 a day by
pre-market dollars). 1) its stop: above the high of day capped at 25% (current), capped at 15% / 10%, or skip the trade
when the high of day is more than 15% / 10% away. 2) a hot filter for the short: trade only while its own last N
signals were net positive (N = 0, 5, 10, 20). 20 versions, chosen by 2024-25 t-statistic; 2026 read once."""
import json, os, glob, collections, itertools, math
import numpy as np
src = open("r11.py").read()
exec(src[:src.index("rows = []")])
STOPS = {"cap 25% (current)": ("cap", 0.25), "cap 15%": ("cap", 0.15), "cap 10%": ("cap", 0.10), "skip if over 15%": ("skip", 0.15), "skip if over 10%": ("skip", 0.10)}
rows = []
for fpath in sorted(glob.glob("alp/m1/*.json")):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath))
    for s, b in M.items():
        if (s, d) not in dinfo: continue
        pc, op = dinfo[(s, d)]
        if not (1 <= pc < 20) or op < pc * 1.6 or op < 3: continue
        A1 = ff(grid(b, d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else op
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        if not A1[O + 30, 3] < pmh: continue
        lo = np.nanmin(A1[O + 25:O + 30, 2]); hit = None
        for m in range(O + 30, O + 90):
            if A1[m, 2] < lo: hit = (m, min(A1[m, 0], lo), np.nanmax(A1[O:m, 1])); break
        if not hit: continue
        k, e, hod = hit; R = {}
        for nm, (kind, x) in STOPS.items():
            st = max(hod, e * 1.03)
            if kind == "skip" and st > e * (1 + x): continue
            st = min(st, e * (1 + x))
            R[nm] = float(run_exit(A1, k, e, st, "2R")) - 2 * C - BORROW
        rows.append(dict(s=s, d=d, pmdv=pmdv, R=R))
by = collections.defaultdict(list)
for r in rows: by[r["d"]].append(r)
def stt(tr):
    r = np.array([t[2] for t in tr]); b = collections.defaultdict(list)
    for t in tr: b[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in b.values()])
    return dict(n=len(r), avg=float(r.mean()), win=float((r > 0).mean()), t=float(dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)))
res = []
for sn, N in itertools.product(STOPS, (0, 5, 10, 20)):
    sig = []
    for d in sorted(by):
        c = sorted([r for r in by[d] if sn in r["R"]], key=lambda r: -r["pmdv"])
        if c: sig.append((d, c[0]["s"], c[0]["R"][sn]))
    tr = []; hist = []
    for t in sig:
        if N == 0 or (len(hist) >= N and sum(hist[-N:]) > 0): tr.append(t)
        hist.append(t[2])
    a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
    res.append(((sn, N), a, b, tr))
    print("%-18s hot %2d | 2024-25 n=%3d avg %+6.2f%% win %2.0f%% t%+4.1f | 2026 n=%3d avg %+6.2f%% win %2.0f%% t%+4.1f" % (sn, N, a["n"], 100 * a["avg"], 100 * a["win"], a["t"], b["n"], 100 * b["avg"], 100 * b["win"], b["t"]))
pick = max(res, key=lambda z: z[1]["t"])
print("PRE-COMMITTED:", pick[0], "2024-25 %+.2f%% (t %.1f) -> 2026 %+.2f%% (t %.1f)" % (100 * pick[1]["avg"], pick[1]["t"], 100 * pick[2]["avg"], pick[2]["t"]))
json.dump({"res": [[list(map(str, z[0])), z[1], z[2]] for z in res], "pick": [list(map(str, pick[0])), pick[1], pick[2]], "trades": pick[3]}, open("r16.json", "w"))
