"""What buying and selling these stocks really costs: half the bid-ask spread at 1,600 random moments (data_fetch.py spread) -> results/spread.txt and spread.json"""
import json, pickle
import numpy as np
import coach as C, lab

R = pickle.load(open(lab.DATA + "/spread.pkl", "rb")); b, y, fit = C.fit_spread(R); ok = [r for r in R if r["ask"] > r["bid"] > 0 and r["usd5"] > 0 and (r["ask"] - r["bid"]) / r["bid"] < 0.5]
px, usd, j = (np.array([r[k] for r in ok]) for k in ("px", "usd5", "j")); out = ["half the bid-ask spread as % of the price, small caps up 30%+ with 500k+ shares traded, 2016-2024", "%d usable quotes of %d" % (len(ok), len(R)), "%-34s %6s %8s %8s %8s %10s" % ("", "n", "typical", "average", "fitted", "old guess")]
for n, m in (("all", px > 0), ("8:00-9:29", j < 330), ("9:30-10:59", (j >= 330) & (j < 420)), ("11:00-2:59", j >= 420), ("price $1-2", px < 2), ("price $2-5", (px >= 2) & (px < 5)), ("price $5-20", px >= 5), ("under $200k in 5 minutes", usd < 2e5), ("$200k to $1M", (usd >= 2e5) & (usd < 1e6)), ("$1M to $5M", (usd >= 1e6) & (usd < 5e6)), ("over $5M", usd >= 5e6)):
    out.append("%-34s %6d %7.2f%% %7.2f%% %7.2f%% %9.2f%%" % (n, m.sum(), 100 * np.median(y[m]), 100 * y[m].mean(), 100 * np.maximum(fit, 0.005 / px)[m].mean(), 100 * np.maximum(0.003, 0.01 / px)[m].mean()))
json.dump(dict(b=b, n=len(ok)), open(C.SPREAD, "w")); open(lab.HERE + "/results/spread.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out)); print(b)
