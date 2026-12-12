"""Rounds 12-15 for the page: Momentum's VWAP / 9-20-50 EMA rules and his "one candle" setup, as entries (fail) and as
a filter on the 10:30 long (works); playbook = filtered long 40% + round 11 short 20%. Reads best_rules3.json, r12.json,
r13.json, r14.json, r15.json. Writes page/summary.json, equity_3y.json, latest.json, rounds.json."""
import json, os, collections
import numpy as np
me = open(os.path.abspath(__file__)).read(); code = {"label": "page_data7.py", "value": me, "type": "code", "lang": "python"}
B = json.load(open("best_rules3.json")); first_day = "2024-02-14"
L = [t for t in B["long"] if t[0] >= first_day]; S = [t for t in B["short"] if t[0] >= first_day]
def run(parts):
    by = collections.defaultdict(list)
    for frac, tr in parts:
        for t in tr: by[t[0]].append((frac, t[2]))
    eq = 25000.; peak = eq; dd = 0; curve = []; n = 0; w = 0; worst = 0
    for d in sorted(by):
        eq += sum(eq * f * r for f, r in by[d]); peak = max(peak, eq); dd = min(dd, eq / peak - 1); curve.append((d, eq))
        for f, r in by[d]: n += 1; w += r > 0; worst = min(worst, r)
    return eq, dd, curve, n, w, worst
OLD = "Playbook: Momentum long 30% + new gap-up short 20%"
PB = "Playbook: Momentum long with VWAP filter 40% + gap-up short 20%"
SM = json.load(open("page/summary.json")); E3 = json.load(open("page/equity_3y.json"))
E3["rows"] = [x for x in E3["rows"] if x["method"] not in (OLD, PB)]
dates = sorted({x["date"] for x in E3["rows"]})
eq, dd, curve, n, w, worst = run([(0.40, L), (0.20, S)])
SM["rows"] = [x for x in SM["rows"] if x["method"] != PB]
SM["rows"].append(dict(window="3 years", method=PB, group="momentum", start=25000, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1),
                       rule="Momentum's 10:30 long (hot filter), taken only above VWAP with the 5-min 9 > 20 > 50 EMA, at 40% of the account, plus the round 11 gap-up short at 20%",
                       max_drawdown_pct=round(100 * dd, 1), trades=n, win_rate_pct=round(100 * w / n, 1), worst_trade_pct=round(100 * worst, 1)))
j = 0; last = 25000.
for d in dates:
    while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
    E3["rows"].append(dict(date=d, method=PB, equity=round(last, 2)))
print(PB, round(eq), round(100 * dd), n)
for X in (SM, E3): X["meta"] = [m for m in X["meta"] if m.get("label") != "page_data7.py"] + [code]
json.dump(SM, open("page/summary.json", "w")); json.dump(E3, open("page/equity_3y.json", "w"))
r12, r13, r14, r15 = (json.load(open(f)) for f in ("r12.json", "r13.json", "r14.json", "r15.json"))
LT = json.load(open("page/latest.json")); LT["rows"] = [x for x in LT["rows"] if x["order"] <= 11]
def row(order, test, data, versions, both, pick, a, b):
    LT["rows"].append(dict(order=order, test=test, data=data, versions=versions, both_positive=both, top10_held=None, pick=pick,
                           first_avg_pct=round(100 * a["avg"], 2), first_trades=a["n"], second_avg_pct=round(100 * b["avg"], 2), second_trades=b["n"], second_win_pct=round(100 * b["win"])))
row(12, "Momentum's VWAP and 9/20/50 EMA pullbacks as entries (long and the VWAP-flip short)", "1-min, screener picks and gap-ups, 2024-2026", r12["n"], 26,
    "5-min 9 EMA pullback, screener picks, 2R", r12["pick"][1], r12["pick"][2])
row(13, "Momentum's 'one candle': red candle, stop run under its low, reclaim with a wick into VWAP / 9 EMA / pre-market high", "1-min, screener picks and gap-ups, 2024-2026", r13["n"], 18,
    "5-min, 9 EMA, wick at least half, break of its high, gap-ups, 2R", r13["pick"][1], r13["pick"][2])
f = r15["first, hot on all 10:30 signals (round 12)"]; base = r15["no VWAP filter, hot (round 9 rule)"]
LT["rows"].append(dict(order=14, test="His VWAP + 9 > 20 > 50 rule as a filter on the 10:30 long (5 variants; one-candle entry, second chance and walk-down also tried)",
                       data="1-min, the 218 hot-filter long trades", versions=10, both_positive=5, top10_held=None,
                       pick="Above VWAP and 9 > 20 > 50 on the 10:25 five-minute bar: trades it drops lost money in both periods",
                       first_avg_pct=round(100 * f["dev"][1], 2), first_trades=f["dev"][0], second_avg_pct=round(100 * f["hold"][1], 2), second_trades=f["hold"][0], second_win_pct=None))
LT["meta"] = [m for m in LT["meta"] if m.get("label") != "page_data7.py"] + [code]; json.dump(LT, open("page/latest.json", "w"))
RD = json.load(open("page/rounds.json")); RD["rows"] = [x for x in RD["rows"] if x["order"] <= 19]
RD["rows"] += [dict(order=20, round="Momentum's VWAP and EMA pullbacks as entries", data="1-min Alpaca", combos=r12["n"], held_up=26, script="r12.py"),
               dict(order=21, round="Momentum's 'one candle' stop-run reclaim", data="1-min Alpaca", combos=r13["n"], held_up=18, script="r13.py"),
               dict(order=22, round="VWAP/EMA as a filter on the long, entry refinements, hot filter, walk-down, sizing", data="1-min Alpaca, 218 long trades", combos=20, held_up=6, script="r12b.py, r14.py, r15.py, r12c.py")]
RD["meta"] = [m for m in RD["meta"] if m.get("label") != "page_data7.py"] + [code]; json.dump(RD, open("page/rounds.json", "w"))
