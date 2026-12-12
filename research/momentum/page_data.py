"""Builds the dashboard's data files from the backtest outputs (sim25k.json, screener.py)."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
_os.makedirs("page", exist_ok=True)
import json, io, contextlib, numpy as np
S = json.load(open("sim25k.json"))
me = open(_os.path.abspath(__file__)).read(); simcode = open(_os.path.join(HERE, "sim25k.py")).read()
def meta(extra_code=None, inputs=""):
    m = [{"label": "page_data.py", "value": me, "type": "code", "lang": "python"},
         {"label": "sim25k.py", "value": simcode, "type": "code", "lang": "python"}]
    if extra_code: m.append(extra_code)
    m.append({"label": "Input", "value": inputs})
    return m
SHORT = {
 "Momentum selective (pre-committed): top pick, first hour holds, buy 10:30, 2R": "Momentum, pre-committed pick",
 "Momentum selective: top pick, first-hour-high break, hold to close": "Momentum, first-hour-high break",
 "Momentum screener, every pick: buy open, sell close (up to 4 a day)": "Momentum screener, every pick",
 "Spike fade (short a 3x-volume small cap up 5% in an hour, cover in 60 min)": "Spike fade short",
 "SPY buy and hold": "SPY buy and hold",
 "Momentum full routine: screener picks + his setups + break rules next day, 2R (up to 2 a day)": "Momentum full routine",
 "Momentum's 3 setups on every small cap, 2R (up to 4 a day)": "Momentum's 3 setups, all small caps",
 "Gap-up short, realistic 9:35 entry, stop above high (up to 4 a day)": "Gap-up short, 9:35 entry",
}
summary = []; curves = {"three_year": [], "sixty_day": []}
for w in ("three_year", "sixty_day"):
    for k, v in S[w].items():
        summary.append(dict(window="3 years" if w == "three_year" else "60 days", method=SHORT[k], rule=k, group=v["group"],
                            start=25000, final=round(v["final"], 2), return_pct=round(v["ret"] * 100, 1),
                            max_drawdown_pct=round(v["maxdd"] * 100, 1), trades=v.get("trades"),
                            win_rate_pct=round(v["win"] * 100, 1) if "win" in v else None,
                            worst_trade_pct=round(v["worst_trade"] * 100, 1) if "worst_trade" in v else None))
        for d, e in v["curve"]:
            curves[w].append(dict(date=d, method=SHORT[k], equity=e))
inp = "Backtest outputs in research/backtest: mom_hourly_best.json, screener_picks.json, h1_snap.json, combo_trades.json, video3.json, gapshort5.py trades, daily3y.json (SPY). Bars from Yahoo Finance; shares outstanding from SEC."
json.dump({"rows": summary, "meta": meta(inputs=inp)}, open("page/summary.json", "w"))
json.dump({"rows": curves["three_year"], "meta": meta(inputs=inp)}, open("page/equity_3y.json", "w"))
json.dump({"rows": curves["sixty_day"], "meta": meta(inputs=inp)}, open("page/equity_60d.json", "w"))
mh = open(_os.path.join(HERE, "mom_hourly.py")).read()
var = [dict(entry=v["key"][0], exit=v["key"][1], rank=v["key"][2], per_day=v["key"][3],
            dev_avg_pct=round(v["dev"] * 100, 2), holdout_avg_pct=round(v["hold"] * 100, 2), dev_trades=v["dev_n"], holdout_trades=v["hold_n"])
       for v in S["variants"]]
json.dump({"rows": var, "meta": meta({"label": "mom_hourly.py", "value": mh, "type": "code", "lang": "python"},
          "screener_picks.json (Momentum's 5-filter screen, 2,257 picks) and hourly bars in research/backtest/h1. 30 bps a side.")},
          open("page/momentum_variants.json", "w"))
# filter-by-filter controls, from screener.py
ns = {"__file__": _os.path.join(HERE, "screener.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(_os.path.join(HERE, "screener.py")).read(), ns)
ctrl = ns["ctrl"]; rows = []
for name, sel in ctrl.items():
    for per, lo, hi in (("2024-25", "0", "2026"), ("2026", "2026", "9")):
        x = np.array([r["oc"] - 0.006 for r in sel if lo <= r["d"] < hi])
        rows.append(dict(group=name, period=per, picks=int(len(x)), avg_pct=round(float(x.mean()) * 100, 2),
                         median_pct=round(float(np.median(x)) * 100, 2), win_pct=round(float((x > 0).mean()) * 100, 1)))
json.dump({"rows": rows, "meta": meta({"label": "screener.py", "value": open(_os.path.join(HERE, "screener.py")).read(), "type": "code", "lang": "python"},
          "daily3y.json (5,681 stocks, Jan 2024 - Dec 2026) and SEC shares outstanding (sec/). Next day: buy open, sell close, 30 bps a side.")},
          open("page/screener_filters.json", "w"))
# research rounds: results of each test script, as printed by the runs
rounds = [
 dict(order=1, round="Large-cap classics: opening-range breakout, gaps, morning move, VWAP stretch, last half hour", data="5-min, 1,853 stocks, 59 sessions", combos=108, held_up=0, script="bt.py"),
 dict(order=2, round="Small-cap ignition (new high on a volume spike), filters and a gradient-boosted model", data="5-min, 985 small caps", combos=200, held_up=0, script="events.py, learn.py"),
 dict(order=3, round="Small caps in play, long and short rules plus a model", data="5-min, 64,724 snapshots", combos=620, held_up=1, script="inplay.py"),
 dict(order=4, round="Spike fade over 3 years (the one survivor of round 3)", data="Hourly, 3,038 stocks, Feb 2024 - Dec 2026", combos=9, held_up=0, script="h1test.py"),
 dict(order=5, round="Small-cap break rules with take-profit, stop and time-stop grid", data="5-min, small caps", combos=180, held_up=0, script="scalp.py"),
 dict(order=6, round="Liquidity sweeps and ATR exhaustion (stakeof slides)", data="5-min, 2,936 stocks", combos=92, held_up=0, script="sweep.py"),
 dict(order=7, round="Momentum's 3 setups on every stock", data="5-min, 2,936 stocks", combos=40, held_up=0, script="momentum/setups.py"),
 dict(order=8, round="Momentum's screener, selective: top 1-2 picks, confirmation entries", data="Hourly, 2,257 picks, 2024 - 2026", combos=192, held_up=27, script="mom_hourly.py"),
]
json.dump({"rows": rounds, "meta": [{"label": "page_data.py", "value": me, "type": "code", "lang": "python"},
          {"label": "Input", "value": "Counts from each script's printed results in research/backtest. 'Held up' = average trade positive in both the development and the test period (round 8: 2024-25 and 2026)."}]},
          open("page/rounds.json", "w"))
import os
for f in sorted(os.listdir("page")): print(f, os.path.getsize("page/" + f))
