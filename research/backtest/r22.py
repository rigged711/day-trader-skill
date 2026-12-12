"""Round 22: cache every candidate's outcome on the point-in-time lists, so variants can be compared fast.
Env PICKS, SHORTS (lists from pit.py or pit_old.py), DIRS (1-minute folders, comma-separated), OUT (cache file).
Long, per day: every screener pick in rank order with green first hour, VWAP/EMA verdict, base return.
Short, per day: every candidate with pre-market $, entry minute, stop distance and the return of each exit."""
import json, os, collections, pickle
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
src = open("r19.py").read(); exec(src[src.index("def ind_ok"):src.index("R = collections")])
r11 = open("r11.py").read(); exec(r11[r11.index("def run_exit"):r11.index("EXITS =")])
EXITS = ("1.5R", "2R", "3R", "close", "half 2R, rest close")
DIRS = os.environ.get("DIRS", "alp/m1,alp/m1x,alp/m1p").split(",")
def day(d):
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
picks = collections.defaultdict(list)
for p in json.load(open(os.environ.get("PICKS", "pit_picks.json"))): picks[p["d"]].append(p)
shorts = collections.defaultdict(list)
for p in json.load(open(os.environ.get("SHORTS", "pit_short.json"))): shorts[p["d"]].append(p)
CL, CS = {}, {}
for d in sorted(set(picks) | set(shorts)):
    M = day(d); L = []
    for p in sorted(picks.get(d, []), key=lambda p: -p["rp"]):
        if p["sym"] not in M: continue
        A = ff(grid(M[p["sym"]], d))
        if np.isnan(A[O, 0]) or np.isnan(A[685, 3]) or np.isnan(A[O + 59, 3]): continue
        green = bool(A[O + 59, 3] > A[O, 0]); e = A[O + 60, 0]
        ok = green and e > max(np.nanmin(A[O:O + 60, 2]), e * 0.8)
        L.append(dict(sym=p["sym"], rp=p["rp"], green=green, ok=bool(ok), vw=ind_ok(A) if ok else None,
                      ret=float(sim(A)[0]) if ok else None, gap=float(A[O, 0] / p.get("pc", A[O, 0]) - 1) if "pc" in p else None))
    CL[d] = L; S = []
    for p in shorts.get(d, []):
        if p["sym"] not in M: continue
        A1 = ff(grid(M[p["sym"]], d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else A1[O, 0]
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        under = bool(A1[O + 30, 3] < pmh); lo5 = np.nanmin(A1[O + 25:O + 30, 2]); r = None
        for m in range(O + 30, O + 90):
            if A1[m, 2] < lo5:
                e = min(A1[m, 0], lo5); st = min(max(np.nanmax(A1[O:m, 1]), e * 1.03), e * 1.25)
                r = dict(m=m, risk=float(st / e - 1), **{x: float(run_exit(A1, m, e, st, x)) - 2 * C - 0.01 for x in EXITS}); break
        S.append(dict(sym=p["sym"], pc=p["pc_raw"], op=p["open_raw"], pmdv=pmdv, under=under, vwap_above=None, tr=r))
    CS[d] = S
pickle.dump((CL, CS), open(os.environ.get("OUT", "cache22.pkl"), "wb")); print("cached", len(CL), "days")
