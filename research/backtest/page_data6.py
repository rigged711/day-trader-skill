"""Round 11 for the page: the new gap-up short (failed pre-market high at 10:00, gap 60%+, open $3+, stop above the
high of day at entry, 2R) and the playbook sizing chosen on 2024-25 (long 30% + short 20%).
Reads best_rules2.json, r11.json, r11out/. Writes page/summary.json, equity_3y.json, latest.json, rounds.json, robust.json, odds.json."""
import json, os, collections, shutil
import numpy as np
me = open(os.path.abspath(__file__)).read(); code = {"label": "page_data6.py", "value": me, "type": "code", "lang": "python"}
B = json.load(open("best_rules2.json")); R11 = json.load(open("r11.json"))
first_day = min(x["date"] for x in json.load(open("page/equity_3y.json"))["rows"])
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
PB = "Playbook: Momentum long 30% + new gap-up short 20%"
NEW = {"New gap-up short (round 11), 10% a trade": ([(0.10, S)], "Gap of 60%+ opening at $3+, under its pre-market high at 10:00; short the break of the 9:55-10:00 low, stop above the high of day at entry, cover at 2R or 15:55; 1 a day, the most pre-market dollars; 1% borrow a trade"),
       PB: ([(0.30, L), (0.20, S)], "Momentum's 1-minute hot-filter long at 30% of the account plus the round 11 gap-up short at 20%; sizes chosen on 2024-25 only (best return with the worst drop under 30%)")}
SM = json.load(open("page/summary.json")); E3 = json.load(open("page/equity_3y.json"))
E3["rows"] = [x for x in E3["rows"] if x["method"] != "Momentum long 25% + gap-up short 10%"]
dates = sorted({x["date"] for x in E3["rows"]})
for name, (parts, rule) in NEW.items():
    eq, dd, curve, n, w, worst = run(parts)
    SM["rows"] = [x for x in SM["rows"] if x["method"] != name]
    SM["rows"].append(dict(window="3 years", method=name, rule=rule, group="momentum", start=25000, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1),
                           max_drawdown_pct=round(100 * dd, 1), trades=n, win_rate_pct=round(100 * w / n, 1), worst_trade_pct=round(100 * worst, 1)))
    E3["rows"] = [x for x in E3["rows"] if x["method"] != name]
    if name == PB:
        j = 0; last = 25000.
        for d in dates:
            while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
            E3["rows"].append(dict(date=d, method=name, equity=round(last, 2)))
    print(name, round(eq), round(100 * dd), n)
for X in (SM, E3): X["meta"] = [m for m in X["meta"] if m.get("label") != "page_data6.py"] + [code]
json.dump(SM, open("page/summary.json", "w")); json.dump(E3, open("page/equity_3y.json", "w"))
p, a, b = R11["pick"]
LT = json.load(open("page/latest.json")); LT["rows"] = [x for x in LT["rows"] if x["order"] <= 10]
LT["rows"].append(dict(order=11, test="Gap-up short, reworked: 4 entries x 2 stops x 6 exits x 3 gap sizes x 2 rankings x 1-2 a day x 3 filters", data="1-min Alpaca, 1,894 gap-ups of 30%+, 2024-2026",
                       versions=R11["n_versions"], both_positive=598, top10_held=10, pick="Failed pre-market high checked at 10:00, gap 60%+, open $3+, stop above the high of day, 2R, 1 a day",
                       first_avg_pct=round(100 * a["avg"], 2), first_trades=a["n"], second_avg_pct=round(100 * b["avg"], 2), second_trades=b["n"], second_win_pct=round(100 * b["win"])))
LT["meta"] = [m for m in LT["meta"] if m.get("label") != "page_data6.py"] + [code]; json.dump(LT, open("page/latest.json", "w"))
RD = json.load(open("page/rounds.json")); RD["rows"] = [x for x in RD["rows"] if x["order"] <= 18]
RD["rows"].append(dict(order=19, round="Gap-up short reworked (entry time, stop, exit, gap size, price, trades a day), then sizing of long + short", data="1-min Alpaca, 1,894 gap-ups", combos=R11["n_versions"], held_up=598, script="r11.py"))
RD["meta"] = [m for m in RD["meta"] if m.get("label") != "page_data6.py"] + [code]; json.dump(RD, open("page/rounds.json", "w"))
for f in ("robust", "odds"): shutil.copy("r11out/0.30_0.20_%s.json" % f, "page/%s.json" % f)
