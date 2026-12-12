"""Grid over the 1-minute stock-day table (m1rows.json from m1test.py). Pick on 2024-25, read 2026 once.
Note: 'pre' entries are judged only on stocks that went on to open >= 10% up, which flatters them (hindsight);
if they lose anyway the answer is clear."""
import json, collections, itertools, math, numpy as np
C = 0.003; CP = 0.006
rows = json.load(open("m1rows.json"))
byday = collections.defaultdict(list)
for r in rows: byday[r["d"]].append(r)
days = sorted(byday)
RANK = {"pre-mkt $ volume": lambda r: -r["pmdv"], "pre-mkt rel volume": lambda r: -r["pmrv"], "biggest gap": lambda r: -r["gap"],
        "smallest float": lambda r: r["sh"]}
def sim(entry, exit_, G, PDV, PRV, FLT, rank, K):
    tr = []
    for d in days:
        lst = [r for r in byday[d] if entry in r["R"] and exit_ in r["R"][entry]]
        if entry == "pre": lst = [r for r in lst if r["pre_dv"] >= PDV]
        else: lst = [r for r in lst if r["gap"] >= G and r["pmdv"] >= PDV and r["pmrv"] >= PRV]
        if FLT: lst = [r for r in lst if r["sh"] < 20e6]
        if entry == "pre" and rank != "smallest float": key = lambda r: -r["pre_dv"]
        else: key = RANK[rank]
        for r in sorted(lst, key=key)[:K]:
            cost = (CP + (CP if exit_ == "9:31 open" else C)) if entry == "pre" else 2 * C
            tr.append((d, r["s"], r["R"][entry][exit_] - cost))
    return tr
def st(tr):
    if len(tr) < 25: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
res = []
EXITS = ("2R", "3R", "trail", "half 2R + trail", "30 min", "close", "9:31 open")
for key in itertools.product(("pmh", "orb5", "micro", "vwap", "pre"), EXITS, (0.10, 0.20, 0.40), (0, 5e5, 2e6), (0, 0.3, 1.0),
                             (False, True), tuple(RANK), (1, 2)):
    e, x, G, PDV, PRV, FLT, rank, K = key
    if (x == "9:31 open") != False and e != "pre": continue
    if e == "pre" and (G != 0.10 or PRV != 0 or rank not in ("pre-mkt $ volume", "smallest float")): continue
    tr = sim(*key); a = st([t for t in tr if t[0] < "2026"]); b = st([t for t in tr if t[0] >= "2026"])
    if a and b: res.append((key, a, b, tr))
res.sort(key=lambda z: -z[1]["t"])
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
lab = lambda k: "%-5s %-15s gap>=%2d%% pm$>=%-4s pmRV>=%.1f %-6s %-18s %d" % (k[0], k[1], k[2] * 100, "%gM" % (k[3] / 1e6), k[4], "flt<20M" if k[5] else "-", k[6], k[7])
print("%d versions with >=25 trades in each period. Top 25 by 2024-25 t:" % len(res))
for z in res[:25]: print(lab(z[0]), "|", f(z[1]), "|", f(z[2]))
print("\nPRE-COMMITTED:", lab(res[0][0])); print("  2024-25", f(res[0][1])); print("  2026   ", f(res[0][2]))
print("top-10 profitable in 2026: %d/10; top-50: %d/50" % (sum(z[2]["avg"] > 0 for z in res[:10]), sum(z[2]["avg"] > 0 for z in res[:50])))
print("positive in both: %d/%d" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res)))
for i, name in ((0, "entry"), (1, "exit"), (2, "gap"), (3, "pre-mkt $vol"), (4, "pre-mkt rel vol"), (5, "float<20M"), (6, "rank"), (7, "per day")):
    print("\nby %s:" % name)
    for v in sorted({z[0][i] for z in res}, key=str):
        sub = [z for z in res if z[0][i] == v]
        print("  %-20s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0: %d/%d" % (v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
json.dump([{"key": list(map(str, z[0])), "a": z[1], "b": z[2], "trades": z[3]} for z in res[:300]], open("m1grid.json", "w"), default=float)
