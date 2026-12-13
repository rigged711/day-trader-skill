"""Round 43: the short at other times. For T = 10:00 (now), 10:15, 10:30, 11:00, 11:30: candidates (60%+ gap, open
$3+, prior close $1-20) under their pre-market high at T, short the break of the low of the 5 minutes before T
within an hour, stop above the high of day (3-25%), cover at 2R or 15:25. Most pre-market dollar volume first.
Costs 0.3% a side plus 1% borrow. Also: a second short at a later time, on a day the 10:00 short traded or not."""
import json, os, pickle, collections, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r12.py").read().split("def one_day")[0])
r11 = open("r11.py").read(); exec(r11[r11.index("def run_exit"):r11.index("EXITS =")])
C = 0.003
def day(d, dirs):
    M = {}
    for dr in dirs:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
TS = (30, 45, 60, 90, 120)
R = collections.defaultdict(dict)
for lst, dirs in (("pit_old_short.json", ("alp/m1o",)), ("pit_short.json", ("alp/m1", "alp/m1x", "alp/m1p"))):
    byd = collections.defaultdict(list)
    for p in json.load(open(lst)): byd[p["d"]].append(p)
    for d, ps in sorted(byd.items()):
        M = day(d, dirs); cands = []
        for p in ps:
            if p["sym"] not in M or not (p["open_raw"] >= 3 and p["open_raw"] >= 1.6 * p["pc_raw"] and 1 <= p["pc_raw"] < 20): continue
            A = ff(grid(M[p["sym"]], d))
            if np.isnan(A[O, 0]) or np.isnan(A[685, 3]): continue
            pmh = np.nanmax(A[:O, 1]) if np.any(~np.isnan(A[:O, 1])) else A[O, 0]
            pmdv = float(np.nansum(np.nan_to_num(A[:O - 2, 3]) * A[:O - 2, 4])); cands.append((pmdv, p["sym"], A, pmh))
        cands.sort(key=lambda x: -x[0])
        for T in TS:
            for pmdv, s, A, pmh in cands:
                if not A[O + T, 3] < pmh: continue
                lo5 = np.nanmin(A[O + T - 5:O + T, 2]); got = None
                for m in range(O + T, min(O + T + 60, 686)):
                    if A[m, 2] < lo5:
                        e = min(A[m, 0], lo5); st = min(max(np.nanmax(A[O:m, 1]), e * 1.03), e * 1.25)
                        got = dict(sym=s, m=m, r=float(run_exit(A, m, e, st, "2R")) - 2 * C - 0.01); break
                if got: R[T][d] = got; break
pickle.dump(dict(R), open("r43.pkl", "wb"))
P = (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024"))
def show(nm, rs):
    print("  %-38s" % nm + " | ".join("%s n=%3d %+5.2f%% t%4.1f" % (p, len(a), 100 * a.mean(), a.mean() / a.std() * len(a) ** .5) if len(a) > 2 else p
                                       for p, lo, hi in P for a in [np.array([r for d, r in rs if lo <= d < hi])]))
for T in TS: show("short at %d:%02d" % (9 + (30 + T) // 60, (30 + T) % 60), [(d, x["r"]) for d, x in R[T].items()])
for T in TS[1:]:
    show("extra at %d:%02d, after a 10:00 short" % (9 + (30 + T) // 60, (30 + T) % 60), [(d, x["r"]) for d, x in R[T].items() if d in R[30] and R[30][d]["m"] < x["m"]])
    show("extra at %d:%02d, no 10:00 short" % (9 + (30 + T) // 60, (30 + T) % 60), [(d, x["r"]) for d, x in R[T].items() if d not in R[30]])
