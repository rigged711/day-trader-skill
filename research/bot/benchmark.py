"""Buy and hold SPY with dividends over the periods in REPORT.md: python3 benchmark.py > results/spy.txt"""
import json, os
import lab
from final_s1 import spy
D = [r[0] for r in json.load(open(os.path.join(lab.DATA, "spy_tr.json")))]
for a, b in (("2016-01-05", "2024-12-31"), ("2019-01-01", "2024-12-31"), ("2025-01-01", "2026-12-24")):
    d = [x for x in D if a <= x <= b]; m = spy(d); print("SPY %s to %s: %+.1f%% (%+.1f%%/yr), Sharpe %.2f, worst drop %.1f%%" % (d[0], d[-1], 100 * m["ret"], 100 * m["cagr"], m["sharpe"], 100 * m["maxdd"]))
