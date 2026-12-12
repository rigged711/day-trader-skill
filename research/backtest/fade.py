import json, math, collections, numpy as np
R = json.load(open("inplay.json"))
dates = sorted({r["date"] for r in R}); n = len(dates)
thirds = [dates[0], dates[n // 3], dates[2 * n // 3], "9999"]
def first(rows):
    seen = set(); out = []
    for r in rows:
        k = (r["sym"], r["date"])
        if k not in seen: seen.add(k); out.append(r)
    return out
def st(rows, ex, cost):
    if len(rows) < 5: return "   n=%3d" % len(rows)
    by = collections.defaultdict(list)
    for x in rows: by[x["date"]].append(-x[ex] - 2 * cost)
    r = np.array([-x[ex] - 2 * cost for x in rows]); dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 else 0
    return "n=%4d %+5.2f%% w%2.0f%% t%+4.1f" % (len(r), r.mean() * 100, (r > 0).mean() * 100, t)
print("SHORT, hold 60 min, 20 bps/side. Columns = three separate time windows")
print("%-28s | %-30s | %-30s | %-30s" % ("rule", *["%s.." % thirds[i] for i in range(3)]))
for rv in (2, 3, 5):
    for r60 in (0.03, 0.05, 0.10):
        sel = [r for r in R if r["day_rvol"] >= rv and r["ret60"] >= r60]
        cols = [st(first([r for r in sel if thirds[i] <= r["date"] < thirds[i + 1]]), "h60", .002) for i in range(3)]
        print("%-28s | %s" % ("rvol>=%d & 60m rise>=%d%%" % (rv, r60 * 100), " | ".join("%-30s" % c for c in cols)))
base = first([r for r in R if r["day_rvol"] >= 3 and r["ret60"] >= .05])
print("\nBase rule, all %d trades, by exit and cost:" % len(base))
for ex in ("h30", "h60", "close"):
    print("  %-5s " % ex + "  ".join("cost %2dbps: %s" % (c * 1e4, st(base, ex, c)) for c in (.001, .002, .004)))
r = np.array([-x["h60"] - .004 for x in base])
print("\nWorst 5 trades (short, 60 min):", ["%s %s %+.1f%%" % (x["sym"], x["date"], (-x["h60"] - .004) * 100) for x in sorted(base, key=lambda x: x["h60"])[-5:][::-1]])
print("Best 5:", ["%s %s %+.1f%%" % (x["sym"], x["date"], (-x["h60"] - .004) * 100) for x in sorted(base, key=lambda x: x["h60"])[:5]])
print("median %+.2f%%, 5th pct %+.1f%%, 1st pct %+.1f%%" % (np.median(r) * 100, np.percentile(r, 5) * 100, np.percentile(r, 1) * 100))
print("share of trades where the stock was already down >=10%% (SSR uptick rule likely): %.0f%%" % (100 * np.mean([x["day_chg"] <= -.1 for x in base])))
print("price < $5: %.0f%% of trades" % (100 * np.mean([x["price"] < 5 for x in base])))
# drop the single best day to check concentration
by = collections.defaultdict(list)
for x in base: by[x["date"]].append(-x["h60"] - .004)
dr = sorted(((np.mean(v), d) for d, v in by.items()), reverse=True)
print("days traded %d; avg day %+.2f%%; without the best 3 days %+.2f%%" % (len(dr), np.mean([a for a, _ in dr]) * 100, np.mean([a for a, _ in dr[3:]]) * 100))
