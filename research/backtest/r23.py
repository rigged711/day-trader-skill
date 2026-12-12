"""Round 23: later shorts on 60%+ gappers. (a) the current short with its entry window to 11:30 or 12:00;
(b) gappers the current short skips (above the pre-market high at 10:00): short once a 1-minute close is under
VWAP (from 9:30), on the break of the last 5-minute low, stop above the high of day (3-25%), by 12:00.
Env PICKS/SHORTS/DIRS as in r22.py. Writes OUT (default cache23.pkl)."""
import json, os, collections, pickle
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
r11 = open("r11.py").read(); exec(r11[r11.index("def run_exit"):r11.index("EXITS =")])
DIRS = os.environ.get("DIRS", "alp/m1,alp/m1x,alp/m1p").split(",")
def day(d):
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
shorts = collections.defaultdict(list)
for p in json.load(open(os.environ.get("SHORTS", "pit_short.json"))): shorts[p["d"]].append(p)
def trade(A1, m, e):
    st = min(max(np.nanmax(A1[O:m, 1]), e * 1.03), e * 1.25)
    return float(run_exit(A1, m, e, st, "2R")) - 2 * C - 0.01
CS = {}
for d in sorted(shorts):
    M = day(d); S = []
    for p in shorts[d]:
        if p["sym"] not in M or not (1 <= p["pc_raw"] < 20): continue
        A1 = ff(grid(M[p["sym"]], d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else A1[O, 0]
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        under = bool(A1[O + 30, 3] < pmh); x = dict(sym=p["sym"], pmdv=pmdv, under=under, gap=p["open_raw"] / p["pc_raw"])
        if under:
            lo5 = np.nanmin(A1[O + 25:O + 30, 2])
            for m in range(O + 30, O + 150):
                if A1[m, 2] < lo5:
                    e = min(A1[m, 0], lo5); x["cur"] = (m, trade(A1, m, e)); break
        else:
            tp = (A1[:, 1] + A1[:, 2] + A1[:, 3]) / 3; v = np.nan_to_num(A1[:, 4])
            vw = np.cumsum(np.where(np.arange(len(v)) >= O, np.nan_to_num(tp) * v, 0)) / np.maximum(np.cumsum(np.where(np.arange(len(v)) >= O, v, 0)), 1e-9)
            for m in range(O + 30, O + 150):
                if A1[m, 3] < vw[m]:
                    lo5 = np.nanmin(A1[m - 4:m + 1, 2])
                    for k in range(m + 1, O + 150):
                        if A1[k, 2] < lo5: x["vw"] = (k, trade(A1, k, min(A1[k, 0], lo5))); break
                    break
        S.append(x)
    CS[d] = S
pickle.dump(CS, open(os.environ.get("OUT", "cache23.pkl"), "wb"))
