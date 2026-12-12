import json, os, sys, math, itertools, collections
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
B = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(B + "/events.json"))
COST = float(os.environ.get("COST", "0.002"))  # 20 bps a side for small caps
EXITS = ["h15", "h30", "h60", "close", "br2R", "trail"]
dates = sorted({r["date"] for r in R}); cut = dates[len(dates) // 2]
FEATS = ["gap", "pre_chg", "pre_rvol", "above_pre_hi", "day_chg", "from_open", "bar_ret", "bar_rng", "wick",
         "bar_rvol", "day_rvol", "vwap_dev", "slot", "logp", "breaks", "ret5d", "prev_rng", "ret3", "gap_slip"]
def st(rows, ex):
    r = np.array([x[ex] for x in rows if x[ex] == x[ex]]) - 2 * COST
    if len(r) < 5: return "n=%d" % len(r)
    by = collections.defaultdict(list)
    for x in rows:
        if x[ex] == x[ex]: by[x["date"]].append(x[ex] - 2 * COST)
    dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return "n=%5d avg %+6.2f%% med %+6.2f%% win %3.0f%% t=%+5.1f" % (len(r), r.mean() * 100, np.median(r) * 100, (r > 0).mean() * 100, t)
tr = [r for r in R if r["date"] < cut]; te = [r for r in R if r["date"] >= cut]
print("train %s..%s  test %s..%s  cost %.0f bps/side" % (dates[0], dates[len(dates)//2-1], cut, dates[-1], COST * 1e4))
print("\n== 1. Buy every ignition (no filter)")
for ex in EXITS: print("  %-6s train %s | test %s" % (ex, st(tr, ex), st(te, ex)))

print("\n== 2. Rule filters (picked on train, graded on test), exit by best train exit")
conds = {
  "gap>=10%": lambda r: r["gap"] >= .10, "gap>=20%": lambda r: r["gap"] >= .20, "gap<5%": lambda r: r["gap"] < .05,
  "first hour": lambda r: r["slot"] < 12, "after 11:00": lambda r: r["slot"] >= 18,
  "bar_rvol>=5": lambda r: r["bar_rvol"] >= 5, "bar_rvol>=10": lambda r: r["bar_rvol"] >= 10,
  "day_rvol>=2": lambda r: r["day_rvol"] >= 2, "day_chg>=20%": lambda r: r["day_chg"] >= .2, "day_chg<15%": lambda r: r["day_chg"] < .15,
  "price<5": lambda r: r["price"] < 5, "price>=5": lambda r: r["price"] >= 5,
  "above premkt high": lambda r: r["above_pre_hi"] > 0, "near vwap(<5%)": lambda r: r["vwap_dev"] < .05,
  "1st HOD break": lambda r: r["breaks"] <= 1, "small wick": lambda r: r["wick"] < .2, "pre_rvol>=0.5": lambda r: r["pre_rvol"] >= .5,
}
res = []
for a, b in itertools.combinations([None] + list(conds), 2):
    f = (lambda r, a=a, b=b: (a is None or conds[a](r)) and conds[b](r))
    s_tr = [r for r in tr if f(r)]; s_te = [r for r in te if f(r)]
    if len(s_tr) < 60: continue
    for ex in EXITS:
        x = np.array([r[ex] for r in s_tr if r[ex] == r[ex]]) - 2 * COST
        res.append((x.mean(), (a or "") + (" & " if a else "") + b, ex, s_tr, s_te))
res.sort(key=lambda z: -z[0])
for m, name, ex, s_tr, s_te in res[:12]:
    print("  %-38s %-6s train %s | test %s" % (name, ex, st(s_tr, ex), st(s_te, ex)))
pos = [z for z in res[:30]]
ok = sum(1 for z in pos if np.mean([r[z[2]] for r in z[4] if r[z[2]] == r[z[2]]] or [0]) - 2 * COST > 0)
print("  of the top 30 train rules, %d were profitable in test" % ok)

print("\n== 3. Gradient-boosted model, trained on first half only")
X = lambda rows: np.array([[r[f] for f in FEATS] for r in rows])
for ex in EXITS:
    ytr = np.array([r[ex] for r in tr]); m = ~np.isnan(ytr)
    mdl = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3, min_samples_leaf=40, random_state=0)
    mdl.fit(X(tr)[m], ytr[m])
    ptr = mdl.predict(X(tr)); pte = mdl.predict(X(te))
    out = []
    for q in (0.9, 0.8):
        th = np.quantile(ptr, q)   # threshold fixed from train
        out.append("top%d%%: %s" % (round((1 - q) * 100), st([r for r, p in zip(te, pte) if p >= th], ex)))
    corr = np.corrcoef(pte[~np.isnan([r[ex] for r in te])], np.array([r[ex] for r in te])[~np.isnan([r[ex] for r in te])])[0, 1]
    print("  %-6s test corr(pred,actual)=%+.3f | %s" % (ex, corr, " | ".join(out)))
