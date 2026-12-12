"""Momentum's screener + 'held gap 10:30' on 1-minute bars, with exits, own-record filters, walk-forward selection
and sizing. Walk-forward: at the start of each quarter from 2025-Q1, pick the config with the best t-stat on all
earlier trades (>= 40 trades), then trade the next quarter with it. Only the stitched quarters are out-of-sample."""
import json, os, collections, itertools, math
import numpy as np
exec(open("m1test.py").read().split("def entries")[0])   # grid, ff, daily, O
C = 0.003
P = json.load(open("screener_picks.json"))
didx = {s: {r[0]: i for i, r in enumerate(R)} for s, R in daily.items()}
rows = []; cache = {}
def m1(d):
    if d not in cache: cache.clear(); f = "alp/m1/%s.json" % d; cache[d] = json.load(open(f)) if os.path.exists(f) else {}
    return cache[d]
for p in sorted(P, key=lambda p: p["d"]):
    s, d = p["sym"], p["d"]; R = daily.get(s)
    if not R or d not in didx[s]: continue
    i = didx[s][d]
    if i < 22: continue
    sd = R[i - 1]; rp = (sd[4] - sd[3]) / max(1e-9, sd[2] - sd[3]); rv = sd[5] / max(1, np.mean([r[5] for r in R[i - 21:i - 1]]))
    M = m1(d)
    if s not in M: continue
    A = ff(grid(M[s], d))
    if np.isnan(A[O, 0]) or np.isnan(A[685, 3]) or np.isnan(A[O + 59, 3]): continue
    o0 = A[O, 0]; c60 = A[O + 59, 3]; l60 = np.nanmin(A[O:O + 60, 2])
    rec = dict(s=s, d=d, rp=rp, d1=sd[4] / R[i - 2][4] - 1, rv=rv, R={})
    if c60 > o0:                     # first hour held green: buy 10:30 at the next minute's open
        e = A[O + 60, 0]; stop = l60
        if e > stop:
            stop = max(stop, e * 0.8); risk = e - stop; rec["riskpct"] = risk / e
            for ex in ("+10%", "+20%", "+30%", "2R", "3R", "trail after 1R", "half +20% then trail", "close"):
                st = stop; half = None; tgt = {"+10%": e * 1.1, "+20%": e * 1.2, "+30%": e * 1.3, "2R": e + 2 * risk, "3R": e + 3 * risk}.get(ex); r = None
                armed = False
                for m in range(O + 60, 686):
                    o, h, l, c, v = A[m]
                    if l <= st: x = min(st, o) / e - 1; r = x if half is None else 0.5 * half + 0.5 * x; break
                    if tgt and h >= tgt: r = max(tgt, o) / e - 1; break
                    if ex == "half +20% then trail" and half is None and h >= e * 1.2: half = 0.2; st = max(st, e); armed = True
                    if ex == "trail after 1R" and h >= e + risk: armed = True; st = max(st, e)
                    if armed and m >= O + 63: st = max(st, np.nanmin(A[m - 15:m, 2]))      # trail under the last 15 minutes' low
                if r is None: x = A[685, 3] / e - 1; r = x if half is None else 0.5 * half + 0.5 * x
                rec["R"][ex] = float(r) - 2 * C
    rows.append(rec)
print("screener picks with 1-minute bars:", len(rows), " first hour green:", sum(1 for r in rows if r["R"]))
by = collections.defaultdict(list)
for r in rows: by[r["d"]].append(r)
RK = {"close near high": lambda r: -r["rp"], "biggest day-1 gain": lambda r: -r["d1"], "highest rel volume": lambda r: -r["rv"]}
EXS = ("+10%", "+20%", "+30%", "2R", "3R", "trail after 1R", "half +20% then trail", "close")
def signals(ex, rk):
    """one signal a day: the top-ranked pick whose first hour was green"""
    out = []
    for d in sorted(by):
        lst = [r for r in sorted(by[d], key=RK[rk]) if r["R"]]
        if lst: out.append((d, lst[0]["s"], lst[0]["R"][ex], lst[0]["riskpct"]))
    return out
def own(sig, n):
    if n == 0: return sig
    out = []; hist = []
    for t in sig:
        if len(hist) >= n and sum(hist[-n:]) > 0: out.append(t)
        hist.append(t[2])
    return out
CFG = list(itertools.product(EXS, RK, (0, 5, 10, 20)))
TR = {c: own(signals(c[0], c[1]), c[2]) for c in CFG}
def tstat(tr):
    r = np.array([t[2] for t in tr]); return r.mean() / (r.std(ddof=1) / math.sqrt(len(r)) + 1e-12) if len(r) > 2 else -9
f = lambda r: "n=%3d avg %+6.2f%% med %+6.2f%% win %3.0f%%" % (len(r), 100 * np.mean(r), 100 * np.median(r), 100 * np.mean(np.array(r) > 0))
print("\nfixed configs, 2024 | 2025 | 2026 (average trade):")
tab = []
for c in CFG:
    tr = TR[c]; y = {Y: [t[2] for t in tr if t[0].startswith(Y)] for Y in ("2024", "2025", "2026")}
    if min(len(v) for v in y.values()) >= 10: tab.append((c, y))
tab.sort(key=lambda z: -min(np.mean(v) for v in z[1].values()))
for c, y in tab[:12]: print("  %-22s %-19s own%-2d | %s | %s | %s" % (c + (f(y["2024"]), f(y["2025"]), f(y["2026"]))))
print("configs profitable in all 3 years: %d / %d" % (sum(1 for c, y in tab if all(np.mean(v) > 0 for v in y.values())), len(tab)))
# walk-forward
quarters = sorted({d[:4] + "Q%d" % ((int(d[5:7]) - 1) // 3 + 1) for d in by if d >= "2025-01"})
q_of = lambda d: d[:4] + "Q%d" % ((int(d[5:7]) - 1) // 3 + 1)
oos = []; picks_log = []
for q in quarters:
    start = min(d for d in by if q_of(d) == q)
    best = max(CFG, key=lambda c: tstat([t for t in TR[c] if t[0] < start]) if len([t for t in TR[c] if t[0] < start]) >= 40 else -9)
    got = [t for t in TR[best] if q_of(t[0]) == q]; oos += got; picks_log.append((q, best, len(got), np.mean([t[2] for t in got]) if got else 0))
print("\nWALK-FORWARD (each quarter traded with the config chosen on all earlier data):")
for q, c, n, a in picks_log: print("  %s  %-22s %-19s own%-2d  trades %3d  avg %+6.2f%%" % (q, c[0], c[1], c[2], n, 100 * a))
r = [t[2] for t in oos]; print("  OUT-OF-SAMPLE 2025-2026:", f(r), " t %+.1f" % tstat(oos))
def sim(tr, mode, x):
    eq = 25000.; peak = eq; dd = 0
    for d, s, ret, rk in tr:
        frac = x if mode == "notional" else min(0.5, x / max(rk, 0.01))   # risk x of equity to the stop, at most 50% of equity in one trade
        eq *= 1 + frac * ret; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd
print("\nsizing on the walk-forward trades ($25k start, Jan 2025 - Dec 2026):")
for mode, x in (("notional", 0.25), ("notional", 0.5), ("risk", 0.01), ("risk", 0.02), ("risk", 0.03)):
    eq, dd = sim(oos, mode, x); print("  %-8s %4.0f%%: $%8.0f  worst drop %4.0f%%" % (mode, 100 * x, eq, 100 * dd))
json.dump({"oos": oos, "log": [(q, list(c), n, a) for q, c, n, a in picks_log], "fixed": [(list(c), {k: list(v) for k, v in y.items()}) for c, y in tab[:40]]}, open("mom1m.json", "w"), default=float)
