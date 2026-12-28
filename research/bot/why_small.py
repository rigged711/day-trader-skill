"""Why the small-cap ideas fail: the average walk-forward trade before and after costs. python3 why_small.py > results/why_small.txt (after run_small.py and run_stocks.py)"""
import os, pickle
import numpy as np
import lab
print("average trade, 2019-2024 walk-forward, as a %% of the money put in\n%-28s %6s %9s %9s %9s %9s" % ("", "trades", "before", "costs", "after", "t before"))
for k, name in (("s4", "A+ long"), ("c1", "C1 afternoon breakout"), ("c2", "C2 day two"), ("c3", "C3 panic bounce"), ("s3", "gapper short"), ("c4", "C4 first red day short")):
    T = pickle.load(open(os.path.join(lab.DATA, k + ".pkl"), "rb"))["wf"]; net = np.array([t["r"] / t["w"] for t in T]); g = []
    for t in T:                                                     # before costs: fill the stop at its own price, no fees, no borrow
        px = t["px"] / (1 - (1 if t["side"] > 0 else -1) * 0.01) if t["stopped"] else t["px"]; g.append(t["side"] * (px / t["e"] - 1))
    g = np.array(g); print("%-28s %6d %+8.2f%% %+8.2f%% %+8.2f%% %+9.1f" % (name, len(T), 100 * g.mean(), 100 * (net - g).mean(), 100 * net.mean(), g.mean() / g.std(ddof=1) * len(g) ** 0.5))
