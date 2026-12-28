"""Round 21: the final rules re-run on point-in-time stock lists (unadjusted prices, volumes and SEC share counts as of
each day: what the bot sees live). pit.py builds the lists; 1-minute bars come from alp/m1, alp/m1x and alp/m1p.
LONG  top pick by close near high with a green first hour; hot filter (own last 10 signals net positive); VWAP/EMA rule
      at 10:25; buy 10:31, stop first-hour low (<= 20%), half at +20%, trail under the last 15-min low, flat 15:25.
      With and without the round 19 add (half a position more on a break of the 10:30 high of day, stop >= breakeven).
SHORT gap 60%+, raw prior close >= $1 (and, as a variant, < $20), raw open >= $3, under the pre-market high at 10:00,
      short the break of the 9:55-10:00 low, stop above the high of day (3-25%), 2R or 15:25, 1 a day by pre-market $.
Writes best_rules_pit.json (long returns include the add, in units of the base position)."""
import json, os, collections
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])            # grid, ff, bars, ema, O, C
exec(open("r19.py").read().split("R = collections")[0].split("L = json.load")[0])
src = open("r19.py").read(); exec(src[src.index("def ind_ok"):src.index("R = collections")])   # ind_ok, sim (with add)
r11 = open("r11.py").read(); exec(r11[r11.index("def run_exit"):r11.index("EXITS =")])           # run_exit for the short
BORROW = 0.01
def day(d):
    M = {}
    for dr in ("alp/m1", "alp/m1x", "alp/m1p"):
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    return M
picks = collections.defaultdict(list)
for p in json.load(open("pit_picks.json")): picks[p["d"]].append(p)
shorts = collections.defaultdict(list)
for p in json.load(open("pit_short.json")): shorts[p["d"]].append(p)
LS, SS, SS20 = [], [], []
for d in sorted(set(picks) | set(shorts)):
    M = day(d)
    for p in sorted(picks.get(d, []), key=lambda p: -p["rp"]):
        if p["sym"] not in M: continue
        A = ff(grid(M[p["sym"]], d))
        if np.isnan(A[O, 0]) or np.isnan(A[685, 3]) or np.isnan(A[O + 59, 3]) or not A[O + 59, 3] > A[O, 0]: continue
        e = A[O + 60, 0]
        if not e > max(np.nanmin(A[O:O + 60, 2]), e * 0.8): continue
        base, _ = sim(A); b2, add = sim(A, "HOD")
        LS.append((d, p["sym"], float(base), float(b2) + float(0.5 * add if add is not None else 0), ind_ok(A))); break
    best = None
    for p in shorts.get(d, []):
        if p["sym"] not in M: continue
        A1 = ff(grid(M[p["sym"]], d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else A1[O, 0]
        pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
        if not A1[O + 29, 3] < pmh: continue
        lo5 = np.nanmin(A1[O + 25:O + 30, 2])
        for m in range(O + 30, O + 90):
            if A1[m, 2] < lo5:
                e = min(A1[m, 0], lo5); st = min(max(np.nanmax(A1[O:m, 1]), e * 1.03), e * 1.25)
                r = float(run_exit(A1, m, e, st, "2R")) - 2 * C - BORROW
                break
        else: r = None                                             # never triggered: still that day's stock, so no trade
        if best is None or pmdv > best[0]: best = (pmdv, p["sym"], r)
    if best and best[2] is not None: SS.append((d, best[1], best[2]))
# the < $20 variant: re-pick among candidates with raw prior close < $20
def short_pick(maxpc):
    out = []
    for d in sorted(shorts):
        M = day(d); best = None
        for p in shorts[d]:
            if p["pc_raw"] >= maxpc or p["sym"] not in M: continue
            A1 = ff(grid(M[p["sym"]], d))
            if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
            pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else A1[O, 0]
            pmdv = float(np.nansum(np.nan_to_num(A1[:O - 2, 3]) * A1[:O - 2, 4]))
            if not A1[O + 29, 3] < pmh: continue
            lo5 = np.nanmin(A1[O + 25:O + 30, 2])
            for m in range(O + 30, O + 90):
                if A1[m, 2] < lo5:
                    e = min(A1[m, 0], lo5); st = min(max(np.nanmax(A1[O:m, 1]), e * 1.03), e * 1.25)
                    r = float(run_exit(A1, m, e, st, "2R")) - 2 * C - BORROW; break
            else: r = None                                         # picked at 10:00 by pre-market dollars, triggered or not
            if best is None or pmdv > best[0]: best = (pmdv, p["sym"], r)
        if best and best[2] is not None: out.append((d, best[1], best[2]))
    return out
SS20 = short_pick(20)
def hot(stream):
    out = []; hist = []
    for t in stream:
        if len(hist) >= 10 and sum(hist[-10:]) > 0: out.append(t)
        hist.append(t[2])
    return out
H = hot(LS)
def show(nm, tr, k=2):
    a = [t[k] for t in tr if t[0] < "2026"]; b = [t[k] for t in tr if t[0] >= "2026"]
    print("%-46s 2024-25 n=%3d avg %+6.2f%% win %2.0f%% | 2026 n=%3d avg %+6.2f%% win %2.0f%%" % (nm, len(a), 100 * np.mean(a), 100 * np.mean(np.array(a) > 0), len(b), 100 * np.mean(b), 100 * np.mean(np.array(b) > 0)))
show("long: every 10:30 signal", LS)
show("long: + hot filter", H)
show("long: + hot filter + VWAP/EMA rule", [t for t in H if t[4]])
show("long: + hot + VWAP/EMA + add on HOD break", [t for t in H if t[4]], 3)
show("long: hot, FAILS the VWAP/EMA rule", [t for t in H if not t[4]])
show("short: raw prior close >= $1", SS)
show("short: raw prior close $1-20", SS20)
json.dump({"long": [[t[0], t[1], t[3], 0] for t in H if t[4]], "long_noadd": [[t[0], t[1], t[2], 0] for t in H if t[4]],
           "short": [list(t) for t in SS], "short20": [list(t) for t in SS20]}, open("best_rules_pit.json", "w"))
