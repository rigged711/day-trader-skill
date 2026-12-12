"""Every 15 min, for every small cap that is 'in play' (>= +10% or <= -10% on the day),
record features and forward returns. Then test long AND short rules + a model, train->test."""
import os, json, glob, math, collections, itertools, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from events import load, NS
from sklearn.ensemble import HistGradientBoostingRegressor
B = os.path.dirname(os.path.abspath(__file__))
COST = float(os.environ.get("COST", "0.002"))
rows = []
if not os.path.exists(B + "/inplay.json"):
    for f in sorted(glob.glob(B + "/small/*.json")):
        x = load(f)
        if not x: continue
        dates, A, P = x
        dayvol = np.nansum(A[:, :, 4], axis=1)
        for j in range(1, len(dates)):
            if (dates[j] - dates[j - 1]).days > 5: continue
            avgday = np.mean(dayvol[max(0, j - 20):j])
            if avgday <= 0: continue
            pc = A[j - 1, NS - 1, 3]; op = A[j, 0, 0]
            pre = P[j]; pre_hi = max((b[1] for b in pre), default=op)
            cv = np.cumsum(A[j, :, 4]); cpv = np.cumsum(A[j, :, 4] * (A[j, :, 1] + A[j, :, 2] + A[j, :, 3]) / 3)
            hod = np.maximum.accumulate(A[j, :, 1]); lod = np.minimum.accumulate(A[j, :, 2])
            for k in range(2, 66, 3):   # 9:45 .. 15:00
                c = A[j, k, 3]; dc = c / pc - 1
                if abs(dc) < 0.10: continue
                e = A[j, k + 1, 0]; vw = cpv[k] / cv[k] if cv[k] else c
                fl = 76
                rows.append(dict(sym=os.path.basename(f)[:-5], date=dates[j].isoformat(), price=float(e),
                    day_chg=dc, gap=op / pc - 1, from_open=c / op - 1, vwap_dev=c / vw - 1,
                    off_hod=c / hod[k] - 1, off_lod=c / lod[k] - 1, day_rvol=cv[k] / avgday, slot=k,
                    ret15=c / A[j, k - 2, 0] - 1, ret60=c / A[j, max(0, k - 11), 0] - 1, logp=math.log(c),
                    above_pre_hi=c / pre_hi - 1, gap_slip=e / c - 1,
                    h30=A[j, min(k + 6, fl), 3] / e - 1, h60=A[j, min(k + 12, fl), 3] / e - 1, close=A[j, fl, 3] / e - 1))
    json.dump(rows, open(B + "/inplay.json", "w"))
R = json.load(open(B + "/inplay.json"))
dates = sorted({r["date"] for r in R}); cut = dates[len(dates) // 2]
tr = [r for r in R if r["date"] < cut]; te = [r for r in R if r["date"] >= cut]
print("in-play snapshots", len(R), "train", len(tr), "test", len(te), "cost %.0f bps/side" % (COST * 1e4))
def st(rows, ex, side):
    if len(rows) < 5: return "n=%d" % len(rows)
    by = collections.defaultdict(list)
    for x in rows: by[(x["date"])].append(side * x[ex] - 2 * COST)
    r = np.array([side * x[ex] - 2 * COST for x in rows]); dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return "n=%5d avg %+6.2f%% win %3.0f%% t=%+5.1f" % (len(r), r.mean() * 100, (r > 0).mean() * 100, t)
# one trade per stock per day per rule (first time it qualifies) to avoid stacking
def first(rows):
    seen = set(); out = []
    for r in rows:
        if (r["sym"], r["date"]) in seen: continue
        seen.add((r["sym"], r["date"])); out.append(r)
    return out
conds = {
 "up>=20%": lambda r: r["day_chg"] >= .2, "up>=40%": lambda r: r["day_chg"] >= .4, "up 10-20%": lambda r: .1 <= r["day_chg"] < .2,
 "down<=-10%": lambda r: r["day_chg"] <= -.1, "down<=-20%": lambda r: r["day_chg"] <= -.2,
 "far above VWAP>=10%": lambda r: r["vwap_dev"] >= .1, "at VWAP(+-2%)": lambda r: abs(r["vwap_dev"]) < .02,
 "below VWAP": lambda r: r["vwap_dev"] < 0, "pulled back>=10% off HOD": lambda r: r["off_hod"] <= -.1,
 "at HOD(<1%)": lambda r: r["off_hod"] > -.01, "faded from open": lambda r: r["from_open"] < -.05,
 "after 11:00": lambda r: r["slot"] >= 18, "after 13:00": lambda r: r["slot"] >= 42, "before 10:30": lambda r: r["slot"] < 12,
 "price<5": lambda r: r["price"] < 5, "price>=5": lambda r: r["price"] >= 5, "rvol>=3": lambda r: r["day_rvol"] >= 3,
 "last 60m drop>=5%": lambda r: r["ret60"] <= -.05, "last 60m rise>=5%": lambda r: r["ret60"] >= .05,
}
res = []
for a, b in itertools.combinations(list(conds), 2):
    f = lambda r: conds[a](r) and conds[b](r)
    s_tr = first([r for r in tr if f(r)]); s_te = first([r for r in te if f(r)])
    if len(s_tr) < 80: continue
    for ex in ("h30", "h60", "close"):
        for side in (1, -1):
            m = np.mean([side * r[ex] for r in s_tr]) - 2 * COST
            by = collections.defaultdict(list)
            for r in s_tr: by[r["date"]].append(side * r[ex] - 2 * COST)
            dr = np.array([np.mean(v) for v in by.values()]); t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)))
            res.append((t, m, "%s %s & %s" % ("LONG " if side > 0 else "SHORT", a, b), ex, side, s_tr, s_te))
res.sort(key=lambda z: -z[0])
print("\nTop rules by TRAIN t-stat (%d rule/exit/side combos tried):" % len(res))
for t, m, name, ex, side, s_tr, s_te in res[:15]:
    print("  %-52s %-5s train %s | test %s" % (name, ex, st(s_tr, ex, side), st(s_te, ex, side)))
top = res[:30]
good = [z for z in top if np.mean([z[4] * r[z[3]] for r in z[6]] or [-1]) - 2 * COST > 0]
print("  top-30 train rules still profitable in test: %d / 30" % len(good))
FE = ["day_chg", "gap", "from_open", "vwap_dev", "off_hod", "off_lod", "day_rvol", "slot", "ret15", "ret60", "logp", "above_pre_hi", "gap_slip"]
X = lambda rows: np.array([[r[f] for f in FE] for r in rows])
print("\nModel (gradient boosting, train half only), trade top/bottom 5% of predictions:")
for ex in ("h30", "h60", "close"):
    y = np.array([r[ex] for r in tr])
    mdl = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3, min_samples_leaf=60, random_state=0).fit(X(tr), y)
    ptr, pte = mdl.predict(X(tr)), mdl.predict(X(te))
    hi, lo = np.quantile(ptr, .95), np.quantile(ptr, .05)
    yt = np.array([r[ex] for r in te])
    print("  %-5s corr(pred,actual) test %+.3f | LONG top5%%: %s | SHORT bottom5%%: %s" % (ex, np.corrcoef(pte, yt)[0, 1],
          st(first([r for r, p in zip(te, pte) if p >= hi]), ex, 1), st(first([r for r, p in zip(te, pte) if p <= lo]), ex, -1)))
