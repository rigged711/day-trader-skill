"""Adds rounds 22-24 to page/latest.json and page/rounds.json."""
import json
L = json.load(open("page/latest.json")); R = json.load(open("page/rounds.json"))
L["rows"] = [r for r in L["rows"] if r["order"] <= 20]; R["rows"] = [r for r in R["rows"] if r["order"] <= 28]
new = [
 ("Variants: walk the long list to a VWAP/EMA pass, 2nd short a day, short exits, short ranks and filters, stop-based short sizing", "1-min, point-in-time lists", 21, None,
  "None beat the current rules on both 2024-25 and 2022-23; a second short lost on 2024-25 and 2026", 2.22, 100, None, None, None, "r22.py, r22a.py, r22b.py, r22c.py"),
 ("Later shorts: entry window to 12:00, and shorting skipped gappers once they lose VWAP", "1-min, 60%+ gappers", 7, None,
  "Window to 11:30 slightly better on 2023 and 2026, worse on 2024-25; VWAP-loss short too few trades to tell", 3.71, 206, None, None, None, "r23.py, r23a.py"),
 ("Fresh test: the frozen rules on 2022-23 (point-in-time lists, data never used before)", "Raw daily bars and 424 days of 1-min, 2022-2023", 2, 1,
  "Short +5.2% (2022) / +4.0% (2023) a trade: held up. Long -1.9% / -2.5%: lost", 5.15, 28, 3.96, 67, None, "fetch_old.py, pit_old.py, r24.py"),
]
for i, (t, d, v, bp, pick, fa, ft, sa, st, sw, sc) in enumerate(new):
    L["rows"].append(dict(order=21 + i, test=t, data=d, versions=v, both_positive=bp, top10_held=None, pick=pick, first_avg_pct=fa, first_trades=ft,
                          second_avg_pct=sa, second_trades=st, second_win_pct=sw))
    R["rows"].append(dict(order=29 + i, round=t, data=d, combos=v, held_up=bp, script=sc))
json.dump(L, open("page/latest.json", "w")); json.dump(R, open("page/rounds.json", "w"))
