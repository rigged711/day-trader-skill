"""Hot-market filters on Momentum's screener trades. Each filter uses only what is known before the trade:
 g5/g10   : $1-20 gap-ups of 20%+ over the last 5 / 10 trading days closed above their open on average
 run50/75 : today's count of $1-20 stocks opening 20%+ up is above the median / 75th percentile of the prior 60 days
 own5/10  : this version's own last 5 / 10 trades (before today) were net profitable
 iwm      : IWM closed above its 20-day average yesterday
 busy     : yesterday's screener produced at least the median number of picks of the prior 60 days
Every single filter and every pair is applied to every version (192 hourly over 3 years, 210 on 1-minute bars).
Pick on 2024-25, read 2026 once."""
import json, collections, itertools, math, bisect
import numpy as np
daily = json.load(open("alp/daily.json")); D3 = json.load(open("daily3y.json"))
days = sorted({r[0] for R in daily.values() for r in R if r[0] >= "2023-12-01"})
oc = collections.defaultdict(list); cnt = collections.Counter()
for s, R in daily.items():
    for i in range(1, len(R)):
        pc, o, c = R[i - 1][4], R[i][1], R[i][4]
        if 1 <= pc < 20 and o >= 1.2 * pc: oc[R[i][0]].append(c / o - 1); cnt[R[i][0]] += 1
di = {d: i for i, d in enumerate(days)}
def prior(d, n): i = di.get(d); return days[max(0, i - n):i] if i is not None else []
IW = {r[0]: r[4] for r in D3["IWM"]}; iw_d = sorted(IW)
picks = collections.Counter(p["d"] for p in json.load(open("screener_picks.json")))   # trade day d: picks screened the day before
REG = {}
for d in days:
    if d < "2024-01-02": continue
    p5, p10, p60 = prior(d, 5), prior(d, 10), prior(d, 60)
    g = lambda P: np.mean([x for q in P for x in oc[q]]) if any(oc[q] for q in P) else 0
    c60 = [cnt[q] for q in p60]
    j = bisect.bisect_left(iw_d, d)
    pk60 = [picks[q] for q in p60]
    REG[d] = dict(g5=g(p5) > 0, g10=g(p10) > 0, run50=cnt[d] >= np.median(c60), run75=cnt[d] >= np.percentile(c60, 75),
                  iwm=j >= 21 and IW[iw_d[j - 1]] > np.mean([IW[q] for q in iw_d[j - 21:j - 1]]),
                  busy=picks[d] >= np.median(pk60) if pk60 else False)
NAMES = ["g5", "g10", "run50", "run75", "own5", "own10", "iwm", "busy"]
FILTERS = [()] + [(a,) for a in NAMES] + list(itertools.combinations(NAMES, 2))
def apply(trades, flt):
    out = []; hist = []
    by = collections.defaultdict(list)
    for t in sorted(trades): by[t[0]].append(t)
    for d in sorted(by):
        reg = REG.get(d)
        ok = reg is not None
        for f in flt:
            if not ok: break
            if f == "own5": ok = len(hist) >= 5 and sum(hist[-5:]) > 0
            elif f == "own10": ok = len(hist) >= 10 and sum(hist[-10:]) > 0
            else: ok = reg[f]
        if ok: out += by[d]
        hist += [t[2] for t in by[d]]          # the version's own record counts every signal, taken or not
    return out
def st(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
V = []
for v in json.load(open("mom_hourly_best.json"))["variants"]:
    V.append(("hourly", " / ".join(map(str, v["key"])), [tuple(t) for t in v["trades"] if t[0] >= "2024-01-02"]))
for v in json.load(open("m1more.json"))["A"]:
    V.append(("1-min", " / ".join(v["key"]), [tuple(t) for t in v["trades"]]))
print("versions:", len(V), "filters:", len(FILTERS))
res = []
for src, key, tr in V:
    for flt in FILTERS:
        x = apply(tr, flt); a = st([t for t in x if t[0] < "2026"]); b = st([t for t in x if t[0] >= "2026"])
        if a and b: res.append((src, key, flt, a, b, x))
res.sort(key=lambda z: -z[3]["t"])
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
print("%d combinations with >= 20 trades in each period. Top 20 by 2024-25 t:" % len(res))
for z in res[:20]: print("%-6s %-58s %-16s | %s | %s" % (z[0], z[1][:58], "+".join(z[2]) or "none", f(z[3]), f(z[4])))
pc = res[0]
print("\nPRE-COMMITTED:", pc[0], pc[1], "+".join(pc[2]) or "none"); print("  2024-25", f(pc[3])); print("  2026   ", f(pc[4]))
print("top-10 profitable in 2026: %d/10; top-50: %d/50; positive in both: %d/%d" % (sum(z[4]["avg"] > 0 for z in res[:10]), sum(z[4]["avg"] > 0 for z in res[:50]), sum(z[3]["avg"] > 0 and z[4]["avg"] > 0 for z in res), len(res)))
# does each filter help the SAME version? paired comparison against no filter
base = {(z[0], z[1]): z for z in res if z[2] == ()}
print("\nfilter effect, same version with vs without (average trade, mean over versions):")
for flt in FILTERS[1:]:
    pr = [(z, base[(z[0], z[1])]) for z in res if z[2] == flt and (z[0], z[1]) in base]
    if not pr: continue
    d1 = np.mean([z[3]["avg"] - b[3]["avg"] for z, b in pr]); d2 = np.mean([z[4]["avg"] - b[4]["avg"] for z, b in pr])
    h1 = np.mean([z[3]["avg"] > b[3]["avg"] for z, b in pr]); h2 = np.mean([z[4]["avg"] > b[4]["avg"] for z, b in pr])
    print("  %-14s 2024-25 %+5.2f%% (helps %3.0f%%)  2026 %+5.2f%% (helps %3.0f%%)  versions %d" % ("+".join(flt), 100 * d1, 100 * h1, 100 * d2, 100 * h2, len(pr)))
json.dump([{"src": z[0], "key": z[1], "flt": list(z[2]), "a": z[3], "b": z[4], "trades": z[5]} for z in res[:500]], open("hot.json", "w"), default=float)
