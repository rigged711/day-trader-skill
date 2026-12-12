"""Round 9 for the page: Momentum's filtered rule on 1-minute bars with the half-at-+20% exit, and that long
combined with the gap-up short. Reads best_rules.json (from mom1m.py's sizing step) and mom1m.json."""
import json, os, collections
me = open(os.path.abspath(__file__)).read(); code = {"label": "page_data5.py", "value": me, "type": "code", "lang": "python"}
B = json.load(open("best_rules.json")); first_day = min(x["date"] for x in json.load(open("page/equity_3y.json"))["rows"])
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
NEW = {"Momentum 1-min: hot filter, half at +20% then trail": ([(0.25, L)], "Same as the hot-filter rule, on 1-minute bars: buy 10:30 at the next minute's open, sell half at +20%, trail the rest under the last 15 minutes' low after that; 25% of the account a trade"),
       "Momentum long 25% + gap-up short 10%": ([(0.25, L), (0.10, S)], "The 1-minute Momentum long above at 25% of the account, plus the gap-up short at 10% of the account on the same days; both can be open at once")}
SM = json.load(open("page/summary.json")); E3 = json.load(open("page/equity_3y.json"))
dates = sorted({x["date"] for x in E3["rows"]})
for name, (parts, rule) in NEW.items():
    eq, dd, curve, n, w, worst = run(parts)
    SM["rows"] = [x for x in SM["rows"] if x["method"] != name]
    SM["rows"].append(dict(window="3 years", method=name, rule=rule, group="momentum", start=25000, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1),
                           max_drawdown_pct=round(100 * dd, 1), trades=n, win_rate_pct=round(100 * w / n, 1), worst_trade_pct=round(100 * worst, 1)))
    E3["rows"] = [x for x in E3["rows"] if x["method"] != name]
    if name.startswith("Momentum long 25%"):
        j = 0; last = 25000.
        for d in dates:
            while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
            E3["rows"].append(dict(date=d, method=name, equity=round(last, 2)))
    print(name, round(eq), round(100 * dd))
for X in (SM, E3): X["meta"] = [m for m in X["meta"] if m.get("label") != "page_data5.py"] + [code]
json.dump(SM, open("page/summary.json", "w")); json.dump(E3, open("page/equity_3y.json", "w"))
W = json.load(open("mom1m.json"))
LT = json.load(open("page/latest.json")); LT["rows"] = [x for x in LT["rows"] if x["order"] <= 9]
import numpy as np
oos = [t[2] for t in W["oos"]]
LT["rows"].append(dict(order=10, test="Momentum's filtered rule on 1-minute bars: 8 exits x 3 rankings x 4 own-record filters, plus a walk-forward that re-picks the settings every quarter", data="1-min, 2,246 screener picks, 2024-2026; walk-forward traded 2025-2026 with settings chosen only on earlier data",
                       versions=96, both_positive=20, top10_held=None, pick="Walk-forward result (re-picked each quarter); the fixed rule 'close near high, own last 10, half at +20% then trail' made money in 2024, 2025 and 2026 separately",
                       first_avg_pct=None, first_trades=None, second_avg_pct=round(100 * np.mean(oos), 2), second_trades=len(oos), second_win_pct=round(100 * np.mean(np.array(oos) > 0))))
LT["meta"] = [m for m in LT["meta"] if m.get("label") != "page_data5.py"] + [code]; json.dump(LT, open("page/latest.json", "w"))
R = json.load(open("page/rounds.json")); R["rows"] = [x for x in R["rows"] if x["order"] <= 17]
R["rows"].append(dict(order=18, round="Momentum's filtered rule on 1-minute bars: exits, rankings, own-record filters, walk-forward, sizing, long + short", data="1-min Alpaca, 2,246 picks", combos=96, held_up=20, script="mom1m.py"))
R["meta"] = [m for m in R["meta"] if m.get("label") != "page_data5.py"] + [code]; json.dump(R, open("page/rounds.json", "w"))
