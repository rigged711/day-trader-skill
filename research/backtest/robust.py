"""Stress tests for the best combination (Momentum 1-minute long with the hot filter + gap-up short), and a
bootstrap of 6-month outcomes. Reads $RULES (default best_rules.json) at long $FL / short $FS of the account. Writes $OUT robust.json and odds.json (default page/)."""
import json, os, collections, numpy as np
me = open(os.path.abspath(__file__)).read()
B = json.load(open(os.environ.get("RULES", "best_rules.json"))); FROM = os.environ.get("FROM", "2024-01-01")
L = [t for t in B["long"] if t[0] >= FROM]; S = [list(t) + [0] for t in B["short"] if t[0] >= FROM]
FL, FS = float(os.environ.get("FL", 0.25)), float(os.environ.get("FS", 0.10))
def run(L, S, fl=FL, fs=FS, slip=0.0, borrow_extra=0.0, drop_best=0, days=None):
    Lr = [(t[0], t[2] - 2 * slip) for t in L]; Sr = [(t[0], t[2] - 2 * slip - borrow_extra) for t in S]
    if drop_best:
        allr = sorted([(r, "L", i) for i, (d, r) in enumerate(Lr)] + [(r, "S", i) for i, (d, r) in enumerate(Sr)], reverse=True)[:drop_best]
        kill = {(k, i) for _, k, i in allr}
        Lr = [x for i, x in enumerate(Lr) if ("L", i) not in kill]; Sr = [x for i, x in enumerate(Sr) if ("S", i) not in kill]
    by = collections.defaultdict(float)
    for d, r in Lr: by[d] += fl * r
    for d, r in Sr: by[d] += fs * r
    eq = 25000.; peak = eq; dd = 0
    for d in sorted(by): eq *= 1 + by[d]; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd, by
rows = []
def add(name, **kw):
    eq, dd, _ = run(L, S, **kw); rows.append(dict(order=len(rows) + 1, test=name, final=round(eq), return_pct=round(100 * (eq / 25000 - 1)), max_drawdown_pct=round(100 * dd)))
add("As tested (0.3% a side, 1% borrow)")
add("Extra slippage 0.2% a side on every fill", slip=0.002)
add("Extra slippage 0.5% a side on every fill", slip=0.005)
add("Short borrow 2% a trade instead of 1%", borrow_extra=0.01)
add("Short borrow 3% a trade", borrow_extra=0.02)
add("Without the 5 best trades", drop_best=5)
add("Without the 20 best trades", drop_best=20)
add("Long only (no short)", fs=0.0)
add("Short only (no long)", fl=0.0)
for r in rows: print(r)
# bootstrap: 6-month paths (126 trading days) drawn from the real daily results, in blocks of 5 days
_, _, by = run(L, S)
SPY = json.load(open("alp/daily.json"))["SPY"]
cal = sorted({r[0] for r in SPY})
cal = [d for d in cal if "2024-01-02" <= d <= "2026-12-11"]; dr = np.array([by.get(d, 0.0) for d in cal])
rng = np.random.default_rng(11); out = []
for _ in range(20000):
    idx = np.concatenate([np.arange(s, s + 5) for s in rng.integers(0, len(dr) - 5, 26)])[:126]
    out.append(np.prod(1 + dr[idx]))
out = np.array(out) * 25000
odds = [dict(order=1, outcome="Lose money", chance_pct=round(100 * np.mean(out < 25000))),
        dict(order=2, outcome="Lose 20% or more", chance_pct=round(100 * np.mean(out < 20000))),
        dict(order=3, outcome="Make 25% or more", chance_pct=round(100 * np.mean(out >= 31250))),
        dict(order=4, outcome="Double the account ($50k)", chance_pct=round(100 * np.mean(out >= 50000))),
        dict(order=5, outcome="Reach $250k (10x)", chance_pct=round(100 * np.mean(out >= 250000), 2))]
print("6-month outcomes: median $%.0f, 10th pct $%.0f, 90th pct $%.0f" % tuple(np.percentile(out, [50, 10, 90])))
for o in odds: print(o)
meta = [{"label": "robust.py", "value": me, "type": "code", "lang": "python"}, {"label": "Input", "value": "best_rules.json (long and short trades), alp/daily.json (trading calendar)"}]
json.dump({"rows": rows, "meta": meta}, open(os.environ.get("OUT", "page/") + "robust.json", "w"))
odds.append(dict(order=6, outcome="Typical (median) 6-month ending balance from $25k", chance_pct=None, value=round(float(np.median(out)))))
json.dump({"rows": odds, "meta": meta}, open(os.environ.get("OUT", "page/") + "odds.json", "w"))
