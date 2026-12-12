"""Hot-market filter round for the page: Momentum's pre-committed best with a filter (hot.json, from hot.py)."""
import json, os, numpy as np
me = open(os.path.abspath(__file__)).read(); code = {"label": "page_data4.py", "value": me, "type": "code", "lang": "python"}
H = json.load(open("hot.json")); pc = H[0]
name = "Momentum + hot filter (his last 10 trades net positive)"
first_day = min(x["date"] for x in json.load(open("page/equity_3y.json"))["rows"])
tr = sorted(tuple(t) for t in pc["trades"] if t[0] >= first_day)
eq = 25000.; peak = eq; dd = 0; curve = []; wins = 0
for d, s, r in tr: eq *= 1 + 0.25 * r; peak = max(peak, eq); dd = min(dd, eq / peak - 1); curve.append((d, eq)); wins += r > 0
S = json.load(open("page/summary.json")); S["rows"] = [x for x in S["rows"] if x["method"] != name]
S["rows"].append(dict(window="3 years", method=name, rule="Screener's top pick (closed nearest its high), buy at 10:30 if the first hour held green, stop at the first-hour low, sell at +20% or the close; trade only when this rule's own last 10 signals were net profitable",
                      group="momentum", start=25000, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1), max_drawdown_pct=round(100 * dd, 1),
                      trades=len(tr), win_rate_pct=round(100 * wins / len(tr), 1), worst_trade_pct=round(100 * min(t[2] for t in tr), 1)))
S["meta"] = [m for m in S["meta"] if m.get("label") != "page_data4.py"] + [code]; json.dump(S, open("page/summary.json", "w"))
E3 = json.load(open("page/equity_3y.json")); E3["rows"] = [x for x in E3["rows"] if x["method"] != name]
dates = sorted({x["date"] for x in E3["rows"]}); j = 0; last = 25000.
for d in dates:
    while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
    E3["rows"].append(dict(date=d, method=name, equity=round(last, 2)))
E3["meta"] = [m for m in E3["meta"] if m.get("label") != "page_data4.py"] + [code]; json.dump(E3, open("page/equity_3y.json", "w"))
both = sum(1 for z in H if z["a"]["avg"] > 0 and z["b"]["avg"] > 0)
L = json.load(open("page/latest.json")); L["rows"] = [x for x in L["rows"] if x["order"] <= 8]
L["rows"].append(dict(order=9, test="Hot-market filters on Momentum's screener: 8 filters and every pair (recent gap-ups held, runners today, his own last 5/10 trades, IWM trend, busy screener)",
                      data="402 versions (192 hourly, 210 one-minute) x 37 filter choices, 2024-2026; chosen on 2024-25, checked on 2026",
                      versions=11525, both_positive=1115, top10_held=sum(z["b"]["avg"] > 0 for z in H[:10]),
                      pick="held gap 10:30, sell at +20%, top pick by close near high, only after his last 10 trades were net positive",
                      first_avg_pct=round(100 * pc["a"]["avg"], 2), first_trades=int(pc["a"]["n"]), second_avg_pct=round(100 * pc["b"]["avg"], 2),
                      second_trades=int(pc["b"]["n"]), second_win_pct=round(100 * pc["b"]["win"])))
L["meta"] = [m for m in L["meta"] if m.get("label") != "page_data4.py"] + [code]; json.dump(L, open("page/latest.json", "w"))
R = json.load(open("page/rounds.json")); R["rows"] = [x for x in R["rows"] if x["order"] <= 16]
R["rows"].append(dict(order=17, round="Hot-market filters on Momentum's screener (8 filters and all pairs)", data="Hourly and 1-min, 2024-2026", combos=11525, held_up=1115, script="hot.py"))
R["meta"] = [m for m in R["meta"] if m.get("label") != "page_data4.py"] + [code]; json.dump(R, open("page/rounds.json", "w"))
print(S["rows"][-1]); print(L["rows"][-1])
