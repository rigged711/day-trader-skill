"""Round 20: the gap-up short on higher-priced stocks too. Same rule as now (60%+ gap, open $3+, under the pre-market
high at 10:00, short the break of the 9:55-10:00 low, stop above the high of day (3-25%), 2R or 15:25, 1 a day by
pre-market dollars, 0.3% a side + 1% borrow). Pools: prior close $1-20 (current), $20 and up only, or both.
2024-25 vs 2026."""
import json, os, glob, collections, math
import numpy as np
src = open("r11.py").read(); exec(src[:src.index("rows = []")])
def cand(fdir, lo, hi):
    out = collections.defaultdict(list)
    for fpath in sorted(glob.glob(fdir + "/*.json")):
        d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath))
        for s, b in M.items():
            if (s, d) not in dinfo: continue
            pc, op = dinfo[(s, d)]
            if not (lo <= pc < hi) or op < pc * 1.6 or op < 3: continue
            A1 = ff(grid(b, d))
            if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
            pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else op
            pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
            if not A1[O + 30, 3] < pmh: continue
            lo5 = np.nanmin(A1[O + 25:O + 30, 2])
            for m in range(O + 30, O + 90):
                if A1[m, 2] < lo5:
                    e = min(A1[m, 0], lo5); st = min(max(np.nanmax(A1[O:m, 1]), e * 1.03), e * 1.25)
                    out[d].append((pmdv, s, float(run_exit(A1, m, e, st, "2R")) - 2 * C - BORROW, pc)); break
    return out
low = cand("alp/m1", 1, 20); high = cand("alp/m1x", 20, 1e9)
def pick(pools):
    tr = []
    for d in sorted(set().union(*pools)):
        c = sorted([x for p in pools for x in p.get(d, [])], reverse=True)
        if c: tr.append((d, c[0][1], c[0][2], c[0][3]))
    return tr
for nm, tr in (("$1-20 (current)", pick([low])), ("$20 and up only", pick([high])), ("both pools", pick([low, high]))):
    a = [t[2] for t in tr if t[0] < "2026"]; b = [t[2] for t in tr if t[0] >= "2026"]
    print("%-16s 2024-25 n=%3d avg %+6.2f%% win %2.0f%% | 2026 n=%3d avg %+6.2f%% win %2.0f%%" % (nm, len(a), 100 * np.mean(a), 100 * np.mean(np.array(a) > 0), len(b), 100 * np.mean(b), 100 * np.mean(np.array(b) > 0)))
json.dump({"both": pick([low, high]), "high": pick([high])}, open("r20.json", "w"))
