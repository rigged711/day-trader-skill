"""Adds rounds 25-27 to page/latest.json and page/rounds.json."""
import json
L = json.load(open("page/latest.json")); R = json.load(open("page/rounds.json"))
L["rows"] = [r for r in L["rows"] if r["order"] <= 23]; R["rows"] = [r for r in R["rows"] if r["order"] <= 31]
new = [
 ("Long: market-temperature filters (IWM trend, busy screener, many gappers, green streak)", "1-min, 2022-2026", 12, 0,
  "None made money in 4 of 5 years; 2023 and 2025 lost under every filter", None, None, None, None, None, "r25.py"),
 ("Overnight long: buy screener picks at the close, sell at the next open", "Daily, 2022-2026, split-adjusted returns", 7, 0,
  "Every pick -0.5% a trade; one version +9.7% from a few news spikes, median 0%, lost in 2022-23", None, None, None, None, None, "r26.py"),
 ("Long: 13 stop losses (fixed 5-15%, 10:25 candle low, breakeven, VWAP / 9 EMA / 20 EMA exits)", "1-min, 2022-2026", 39, 0,
  "Tighter stops did worse (5%: -0.1% a trade vs +0.7%); 15% about equal to the current stop", None, None, None, None, None, "r27.py"),
]
for i, (t, d, v, bp, pick, fa, ft, sa, st, sw, sc) in enumerate(new):
    L["rows"].append(dict(order=24 + i, test=t, data=d, versions=v, both_positive=bp, top10_held=None, pick=pick, first_avg_pct=fa, first_trades=ft,
                          second_avg_pct=sa, second_trades=st, second_win_pct=sw))
    R["rows"].append(dict(order=32 + i, round=t, data=d, combos=v, held_up=bp, script=sc))
json.dump(L, open("page/latest.json", "w")); json.dump(R, open("page/rounds.json", "w"))
