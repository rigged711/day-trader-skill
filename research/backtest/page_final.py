"""Final page data: the best version (Momentum's 10:30 long with the hot filter and his VWAP/EMA rule, 40% of the account,
plus the reworked gap-up short, 20%), its two legs alone, a $50k-per-position cap, the raw screener and SPY.
Writes page/summary.json, page/equity_3y.json, page/steps.json. Reads best_rules3.json and the earlier page datasets."""
import json, os, collections
me = open(os.path.abspath(__file__)).read(); code = {"label": "page_final.py", "value": me, "type": "code", "lang": "python"}
B = json.load(open("best_rules3.json")); FIRST = "2024-02-14"
L = [t for t in B["long"] if t[0] >= FIRST]; S = [t for t in B["short"] if t[0] >= FIRST]
def run(parts, cap=None):
    by = collections.defaultdict(list)
    for frac, tr in parts:
        for t in tr: by[t[0]].append((frac, t[2]))
    eq = 25000.; peak = eq; dd = 0; curve = []; n = w = 0; worst = 0
    for d in sorted(by):
        eq += sum((min(eq * f, cap) if cap else eq * f) * r for f, r in by[d]); peak = max(peak, eq); dd = min(dd, eq / peak - 1); curve.append((d, eq))
        for f, r in by[d]: n += 1; w += r > 0; worst = min(worst, r)
    return eq, dd, curve, n, w, worst
NEW = [("The best version (long 40% + short 20%)", [(0.40, L), (0.20, S)], None,
        "Momentum's 10:30 long with the hot filter and his VWAP/EMA rule at 40% of the account, plus the gap-up short at 20%. Both can be open the same day."),
       ("The best version, positions capped at $50,000", [(0.40, L), (0.20, S)], 50000,
        "Same trades, but no position above $50,000, since bigger orders are hard to fill in these stocks."),
       ("Long leg alone (40%)", [(0.40, L)], None, "Only the filtered 10:30 long, 40% of the account a trade."),
       ("Short leg alone (20%)", [(0.20, S)], None, "Only the gap-up short, 20% of the account a trade, 1% borrow a trade.")]
OLD = json.load(open("page/summary.json")); OE = json.load(open("page/equity_3y.json"))
keep = {"Momentum screener, every pick": "Momentum's screener, every pick (no rules)", "SPY buy and hold": "SPY buy and hold"}
rows, eqrows = [], []
dates = sorted({x["date"] for x in OE["rows"]})
for i, (name, parts, cap, rule) in enumerate(NEW):
    eq, dd, curve, n, w, worst = run(parts, cap)
    rows.append(dict(order=i + 1, method=name, rule=rule, final=round(eq, 2), return_pct=round(100 * (eq / 25000 - 1), 1), max_drawdown_pct=round(100 * dd, 1),
                     trades=n, win_rate_pct=round(100 * w / n, 1), worst_trade_pct=round(100 * worst, 1)))
    j = 0; last = 25000.
    for d in dates:
        while j < len(curve) and curve[j][0] <= d: last = curve[j][1]; j += 1
        eqrows.append(dict(date=d, method=name, equity=round(last, 2)))
    print(name, round(eq), round(100 * dd), n)
for k, (old, new) in enumerate(keep.items()):
    r = [x for x in OLD["rows"] if x["method"] == old and x["window"] == "3 years"][0]
    rows.append(dict(order=10 + k, method=new, rule=r["rule"], final=r["final"], return_pct=r["return_pct"], max_drawdown_pct=r["max_drawdown_pct"],
                     trades=r["trades"], win_rate_pct=r["win_rate_pct"], worst_trade_pct=r["worst_trade_pct"]))
    eqrows += [dict(date=x["date"], method=new, equity=x["equity"]) for x in OE["rows"] if x["method"] == old]
meta = [code, {"label": "Inputs", "value": "best_rules3.json: every long and short trade of the best version (1-minute Alpaca bars, Jan 2024 - Dec 2026, costs included)."}]
json.dump({"rows": rows, "meta": meta}, open("page/summary.json", "w")); json.dump({"rows": eqrows, "meta": meta}, open("page/equity_3y.json", "w"))
steps = [("Momentum's screener: buy every pick at the open, sell at the close", "daily bars", None, 0.05, None, -0.88),
         ("Top pick only, buy at 10:31 if the first hour closed green, sell half at +20% and trail the rest; trade only while the last 10 signals are net positive (hot filter)", "1-minute", 126, 1.32, 92, 2.12),
         ("Add his VWAP and EMA rule: only if the 10:25 five-minute bar is above VWAP with 9 EMA > 20 > 50", "1-minute", 63, 3.59, 52, 5.32),
         ("Short side: 40%+ gap-ups under their pre-market high at 9:45, short the break, stop above the high of day, cover at 2R", "1-minute", 324, 1.12, 204, 3.27),
         ("Reworked short: wait until 10:00, 60%+ gaps opening at $3 or more", "1-minute", 208, 2.16, 128, 4.83)]
json.dump({"rows": [dict(order=i + 1, step=s, data=d, first_trades=a, first_avg_pct=b, second_trades=c, second_avg_pct=e) for i, (s, d, a, b, c, e) in enumerate(steps)],
           "meta": [code]}, open("page/steps.json", "w"))
