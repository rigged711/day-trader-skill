"""Adds rounds 16-21 to page/latest.json and page/rounds.json."""
import json
L = json.load(open("page/latest.json")); R = json.load(open("page/rounds.json"))
L["rows"] = [r for r in L["rows"] if r["order"] <= 14]; R["rows"] = [r for r in R["rows"] if r["order"] <= 22]
new = [
 ("Short: tighter stop caps and a hot filter on the short", "1-min, the gap-up short", 20, None, "Unchanged: 25% cap, no hot filter (best 2024-25 t-statistic)", 2.16, 208, 4.83, 128, None, "r16.py"),
 ("Wider long: gap-up pools, entry times, ranks, walk-down, exits", "1-min, screener picks and gap-ups", 321, None, "Walk-down, +20% all out: worse on 2026 than the current long", 3.90, None, 1.38, None, None, "r17.py"),
 ("Downtrend short: red stocks below VWAP with 9 < 20 < 50", "1-min, screener picks and gap-ups", 309, 0, "None positive in both periods", None, None, None, None, None, "r18.py"),
 ("Adding to the long (+10%, +20%, break of the 10:30 high) and a second long", "1-min, the filtered long", 4, 3, "Add on the high-of-day break looked best, but failed the fix below", 3.96, 63, 6.78, 52, None, "r19.py"),
 ("Short: $20+ gap-ups as well as $1-20", "1-min, 489 more days of $20+ gap-ups", 3, 3, "Found that the price filters had used split-adjusted prices", 3.19, None, 4.37, None, None, "r20.py"),
 ("Fix: both stock lists rebuilt with the prices, volumes and share counts as they were that day (what the bot sees live)", "Raw daily bars, 5,681 stocks; 611 more days of 1-min", 7, 4,
  "Long +2.2% / +3.4% a trade (was +3.6% / +5.3%); short +3.7% / +6.1% (was +2.2% / +4.8%); the add fails 2024-25 (+1.8%), so dropped", 2.22, 100, 3.41, 53, 55, "pit.py, r21.py"),
]
for i, (t, d, v, bp, pick, fa, ft, sa, st, sw, sc) in enumerate(new):
    L["rows"].append(dict(order=15 + i, test=t, data=d, versions=v, both_positive=bp, top10_held=None, pick=pick, first_avg_pct=fa, first_trades=ft,
                          second_avg_pct=sa, second_trades=st, second_win_pct=sw))
    R["rows"].append(dict(order=23 + i, round=t, data=d, combos=v, held_up=bp, script=sc))
json.dump(L, open("page/latest.json", "w")); json.dump(R, open("page/rounds.json", "w"))
