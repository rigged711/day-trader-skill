"""Round 19: get more out of the long's winners (its profit comes from a few runners).
On the 115 trades the current long takes (hot filter + VWAP/EMA rule, buy 10:31, stop first-hour low, half at +20%,
trail under the last 15-min low, flat 15:25):
  ADD  add half a position more when the trade is already working: at +10%, at +20%, or on a break of the day's high
       (as of 10:30); the add's stop is the trade's own stop but never below the first entry (breakeven); it exits
       when the rest of the trade exits. No new risk until the trade is in profit.
  2ND  a second long on the same day: the next screener pick (by close near high) with a green first hour that also
       passes the VWAP/EMA rule. Same exit.
Returns per trade are in units of the base position. 2024-25 vs 2026; account at 40% a position."""
import json, collections
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
L = json.load(open("best_rules.json"))["long"]
keep = {(t[0], t[1]) for t in json.load(open("best_rules3.json"))["long"]}
rp_of = {}
for s, R in daily.items():
    for i in range(1, len(R)):
        p = R[i - 1]; rp_of[(s, R[i][0])] = (p[4] - p[3]) / max(1e-9, p[2] - p[3])
def ind_ok(A):
    o, h, l, c, v = bars(A, 5); tp = (h + l + c) / 3; live = np.arange(len(c)) >= O // 5
    pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0)); j = 77
    e9, e20, e50 = ema(c, 9)[j], ema(c, 20)[j], ema(c, 50)[j]
    return bool(c[j] > pv[j] / max(vv[j], 1e-9) and e9 > e20 > e50)
def sim(A, add=None):
    """base trade, plus an optional add (trigger: '+10%', '+20%', 'HOD'). returns (base_ret, add_ret or None)"""
    k = O + 60; e = A[k, 0]; stop = max(np.nanmin(A[O:k, 2]), e * 0.8); st = stop; half = None; armed = False
    hod = np.nanmax(A[O:k, 1]); trig = {"+10%": e * 1.1, "+20%": e * 1.2, "HOD": max(hod, e * 1.005)}.get(add)
    ea = None; ra = None; rb = None
    for m in range(k, 686):
        o, h, l, c, v = A[m]
        if ea is not None and ra is None and l <= max(st, e): ra = min(max(st, e), o) / ea - 1
        if l <= st: x = min(st, o) / e - 1; rb = x if half is None else 0.5 * half + 0.5 * x; break
        if trig and ea is None and h >= trig and m > k: ea = max(trig, o)
        if half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
        if armed and m >= O + 63: st = max(st, np.nanmin(A[m - 15:m, 2]))
    if rb is None: x = A[685, 3] / e - 1; rb = x if half is None else 0.5 * half + 0.5 * x
    if ea is not None and ra is None: ra = A[685, 3] / ea - 1   # the add's stop is never below the base stop, so it is out first or holds to 15:25
    return rb - 2 * C, (None if ea is None else ra - 2 * C)
R = collections.defaultdict(list); cache = {}
def m1(d):
    if d not in cache: cache.clear(); cache[d] = json.load(open("alp/m1/%s.json" % d))
    return cache[d]
for d, s, ret, rp in L:
    if (d, s) not in keep: continue
    M = m1(d); A = ff(grid(M[s], d))
    base, _ = sim(A); R["base"].append((d, s, base))
    for add in ("+10%", "+20%", "HOD"):
        b, a = sim(A, add); R["add " + add].append((d, s, b + (0.5 * a if a is not None else 0)))
    # second long: next pick by close near high, green first hour, passes the rule
    cands = sorted([x for x in M if (x, d) in picks and x != s], key=lambda x: -rp_of.get((x, d), 0))
    for x in cands:
        B = ff(grid(M[x], d))
        if np.isnan(B[O, 0]) or np.isnan(B[685, 3]) or not B[O + 59, 3] > B[O, 0]: continue
        if not ind_ok(B): continue
        e = B[O + 60, 0]
        if not e > max(np.nanmin(B[O:O + 60, 2]), e * 0.8): continue
        R["second long"].append((d, x, sim(B)[0])); break
def show(nm, tr):
    a = [t[2] for t in tr if t[0] < "2026"]; b = [t[2] for t in tr if t[0] >= "2026"]
    print("%-22s 2024-25 n=%3d avg %+6.2f%% | 2026 n=%3d avg %+6.2f%%" % (nm, len(a), 100 * np.mean(a), len(b), 100 * np.mean(b)))
for k in R: show(k, R[k])
def grow(trs, f):
    by = collections.defaultdict(float)
    for tr, w in trs:
        for t in tr:
            if t[0] >= "2024-02-14": by[t[0]] += w * f * t[2]
    eq = 25000.; pk = eq; dd = 0
    for d in sorted(by): eq *= 1 + by[d]; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
    return eq, dd
for nm, trs in (("base 40%", [(R["base"], 1)]), ("base 60% (same peak size as an add)", [(R["base"], 1.5)]),
                ("base 40% + add at +10%", [(R["add +10%"], 1)]), ("base 40% + add at +20%", [(R["add +20%"], 1)]), ("base 40% + add on HOD break", [(R["add HOD"], 1)]),
                ("base 40% + second long 40%", [(R["base"], 1), (R["second long"], 1)]), ("base 40% + second long 20%", [(R["base"], 1), (R["second long"], 0.5)])):
    eq, dd = grow(trs, 0.40); print("  long only, %-38s $25k -> $%8.0f  worst drop %.0f%%" % (nm, eq, 100 * dd))
json.dump({k: v for k, v in R.items()}, open("r19.json", "w"), default=float)
