"""Round 7 for the page: Momentum's 3 setups on 1-minute bars (screener picks, next day) and shorting gap-ups that
fail at the pre-market high. Adds rows to summary, equity_3y, latest and rounds. Reads m1more.json."""
import json, os, numpy as np
me = open(os.path.abspath(__file__)).read()
code = {"label": "page_data3.py", "value": me, "type": "code", "lang": "python"}
M = json.load(open("m1more.json")); A, B = M["A"], M["B"]
def both(z): return sum(1 for v in z if v["a"]["avg"] > 0 and v["b"]["avg"] > 0)
top = B[0]
first_day = min(x["date"] for x in json.load(open("page/equity_3y.json"))["rows"])
tr = sorted(t for t in top["trades"] if t[0] >= first_day)   # same window as the other 3-year curves
eq = 25000.; peak = eq; dd = 0; curve = []; wins = 0
for d, s, r in tr:
    eq *= 1 + 0.25 * r; peak = max(peak, eq); dd = min(dd, eq / peak - 1); curve.append((d, eq)); wins += r > 0
name = "Short gap-ups that fail at the pre-market high"
S = json.load(open("page/summary.json")); S["rows"] = [x for x in S["rows"] if x["method"] != name]
S["rows"].append(dict(window="3 years", method=name, rule="Short a stock that opened 40%+ up, is under its pre-market high at 9:45 and breaks its 9:40-9:45 low; stop above the high of the day so far; cover at 2R or 15:55; 1 a day (most pre-market $); 0.6% costs + 1% borrow per trade",
                      group="short", start=25000, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1), max_drawdown_pct=round(100 * dd, 1),
                      trades=len(tr), win_rate_pct=round(100 * wins / len(tr), 1), worst_trade_pct=round(100 * min(t[2] for t in tr), 1)))
S["meta"] = [m for m in S["meta"] if m.get("label") != "page_data3.py"] + [code]
json.dump(S, open("page/summary.json", "w"))
E3 = json.load(open("page/equity_3y.json")); E3["rows"] = [x for x in E3["rows"] if x["method"] != name]
dates = sorted({x["date"] for x in E3["rows"]}); j = 0; last = 25000.
for d in dates:
    while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
    E3["rows"].append(dict(date=d, method=name, equity=round(last, 2)))
E3["meta"] = [m for m in E3["meta"] if m.get("label") != "page_data3.py"] + [code]
json.dump(E3, open("page/equity_3y.json", "w"))
L = json.load(open("page/latest.json")); L["rows"] = [x for x in L["rows"] if x["order"] <= 6]
a0 = A[0]
L["rows"].append(dict(order=7, test="Momentum's 3 setups (VWAP reclaim, supply to demand, coiled breakout) on 1-minute bars, the day after his screener fires", data="1-min, 2,246 screener picks, 2024-2026; chosen on 2024-25, checked on 2026",
                      versions=len(A), both_positive=both(A), top10_held=sum(v["b"]["avg"] > 0 for v in A[:10]), pick="%s, exit %s, ranked by %s, %s a day" % tuple(a0["key"]),
                      first_avg_pct=round(100 * a0["a"]["avg"], 2), first_trades=int(a0["a"]["n"]), second_avg_pct=round(100 * a0["b"]["avg"], 2), second_trades=int(a0["b"]["n"]), second_win_pct=round(100 * a0["b"]["win"])))
L["rows"].append(dict(order=8, test="Shorting small-cap gap-ups (the side that wins when buying them loses), 1% borrow per trade", data="1-min, 3,347 gap-ups of 20%+, 2024-2026; chosen on 2024-25, checked on 2026",
                      versions=len(B), both_positive=both(B), top10_held=sum(v["b"]["avg"] > 0 for v in B[:10]), pick="failed pre-market high, cover at 2R, gap 40%+, most pre-market $, 1 a day",
                      first_avg_pct=round(100 * top["a"]["avg"], 2), first_trades=int(top["a"]["n"]), second_avg_pct=round(100 * top["b"]["avg"], 2), second_trades=int(top["b"]["n"]), second_win_pct=round(100 * top["b"]["win"])))
L["meta"] = [m for m in L["meta"] if m.get("label") != "page_data3.py"] + [code]
json.dump(L, open("page/latest.json", "w"))
R = json.load(open("page/rounds.json")); R["rows"] = [x for x in R["rows"] if x["order"] <= 14]
R["rows"] += [dict(order=15, round="Momentum's 3 setups on 1-minute bars, day after the screener", data="1-min Alpaca, 2,246 picks", combos=len(A), held_up=both(A), script="m1more.py"),
              dict(order=16, round="Shorting gap-ups that fail at the pre-market high", data="1-min Alpaca, 3,347 gap-ups", combos=len(B), held_up=both(B), script="m1more.py")]
R["meta"] = [m for m in R["meta"] if m.get("label") != "page_data3.py"] + [code]
json.dump(R, open("page/rounds.json", "w"))
print(S["rows"][-1]); print(L["rows"][-2:]); print(sum(x["combos"] for x in R["rows"]))
