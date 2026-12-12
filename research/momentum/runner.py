"""Learn which screener picks run. Walk-forward: each month is scored by a model trained only on earlier months.
Features are what is known at entry: the night before (screen day), SEC filings (catalysts, dilution), the gap, and,
for a 10:30 entry, the first hour. Trades: 1 a day at most, stop under the first-hour low (10:30) or -10% (open).
Out-of-sample = 2025 and 2026 (each month predicted by a model that never saw it)."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import json, os, math, collections, datetime, bisect, glob, sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
src = open(_os.path.join(HERE, "mom_hourly.py")).read().split("def run_trade")[0]
exec(src)
ss = open(_os.path.join(HERE, "screener.py")).read(); exec(ss[ss.index("tk = json.load"):ss.index("rows = []")])
OFFER = ("S-1", "S-1/A", "S-3", "S-3/A", "F-1", "F-3", "424B1", "424B2", "424B3", "424B4", "424B5", "424B7", "S-1MEF", "EFFECT")
subs = {}
for f in glob.glob("subs/*.json"):
    d = json.load(open(f)); s = os.path.basename(f)[:-5]
    off = sorted(dt for fm, dt in zip(d["form"], d["date"]) if fm in OFFER)
    cat = sorted(dt for fm, dt in zip(d["form"], d["date"]) if fm in ("8-K", "6-K"))
    subs[s] = (off, cat)
IW = {r[0]: r[4] for r in D["IWM"]}; idt = sorted(IW)
def cnt(lst, lo, hi): return bisect.bisect_right(lst, hi) - bisect.bisect_left(lst, lo)
seen = collections.defaultdict(list)
for (s, d) in info: seen[s].append(d)
for s in seen: seen[s].sort()
rows = []
for (s, d), x in info.items():
    R = D[s]; idx = {r[0]: i for i, r in enumerate(R)}; i = idx[d]; prev = R[i - 1]
    sd = prev[0]; sdd = datetime.date.fromisoformat(sd)
    ago = lambda n: (sdd - datetime.timedelta(days=n)).isoformat()
    off, cat = subs.get(s, ([], []))
    last_off = off[bisect.bisect_right(off, sd) - 1] if bisect.bisect_right(off, sd) else None
    sh = shares_on(s, sd)
    j = bisect.bisect_left(idt, d)
    iw5 = IW[idt[j - 1]] / IW[idt[j - 6]] - 1 if j >= 6 else 0
    iw20 = IW[idt[j - 1]] / np.mean([IW[q] for q in idt[j - 21:j - 1]]) - 1 if j >= 21 else 0
    b = x["bars"]; o0, h0, l0, c0, v0 = b[0]
    night = dict(rvol=math.log(x["rvol"]), dayret=x["dayret"], range_pos=x["range_pos"], logvol=math.log(x["vol"]),
                 logpx=math.log(prev[4]), logsh=math.log(sh) if sh else np.nan,
                 rotation=x["vol"] / sh if sh else np.nan, ret5=prev[4] / R[i - 6][4] - 1, ret20=prev[4] / R[i - 21][4] - 1,
                 repeats=cnt(seen[s], ago(30), ago(1)), off90=cnt(off, ago(90), sd), off365=cnt(off, ago(365), sd),
                 days_off=(sdd - datetime.date.fromisoformat(last_off)).days if last_off else 9999,
                 cat2=cnt(cat, ago(2), sd), has_sec=int(s in subs), iw5=iw5, iw20=iw20)
    opn = dict(gap=x["gap"])
    hour = dict(h1ret=c0 / o0 - 1, h1range=(h0 - l0) / o0, h1pos=(c0 - l0) / max(1e-9, h0 - l0), h1vol=v0 / x["vol"])
    # trades
    def t_open(trail):
        e, stop = o0, o0 * 0.9
        for k in range(7):
            o, h, l, c = b[k][:4]
            if l <= stop: return min(stop, o) / e - 1 - 2 * COST
            if trail and k >= 1: stop = max(stop, b[k - 1][2])
        return b[6][3] / e - 1 - 2 * COST
    def t_1030(trail):
        e, stop = c0, l0
        if stop >= e: stop = e * 0.9
        for k in range(1, 7):
            o, h, l, c = b[k][:4]
            if l <= stop: return min(stop, o) / e - 1 - 2 * COST
            if trail: stop = max(stop, l)
        return b[6][3] / e - 1 - 2 * COST
    run_open = max(q[1] for q in b) / o0 - 1; run_1030 = max(q[1] for q in b[1:]) / c0 - 1
    rows.append(dict(s=s, d=d, night=night, opn=opn, hour=hour, r_open=t_open(False), r_open_tr=t_open(True),
                     r_1030=t_1030(False), r_1030_tr=t_1030(True), run_open=run_open, run_1030=run_1030))
rows.sort(key=lambda r: r["d"])
print("rows", len(rows), "with SEC filings:", sum(r["night"]["has_sec"] for r in rows))
def X(r, mode):
    f = dict(r["night"]); f.update(r["opn"])
    if mode == "1030": f.update(r["hour"])
    return [f[k] for k in sorted(f)]
months = sorted({r["d"][:7] for r in rows})
test_months = [m for m in months if m >= "2025-01"]
def walk(mode, target, model):
    """returns {date: [(score, row)]} for test months"""
    out = collections.defaultdict(list)
    for m in test_months:
        tr = [r for r in rows if r["d"][:7] < m]; te = [r for r in rows if r["d"][:7] == m]
        if not te: continue
        Xtr = np.array([X(r, mode) for r in tr], float); ytr = np.array([target(r) for r in tr])
        Xte = np.array([X(r, mode) for r in te], float)
        if model == "gbm":
            clf = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=30, random_state=0)
            clf.fit(Xtr, ytr); p = clf.predict_proba(Xte)[:, 1]
        else:
            med = np.nanmedian(Xtr, 0); Xtr = np.where(np.isnan(Xtr), med, Xtr); Xte = np.where(np.isnan(Xte), med, Xte)
            sc = StandardScaler().fit(Xtr); clf = LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(Xtr), ytr)
            p = clf.predict_proba(sc.transform(Xte))[:, 1]
        for r, q in zip(te, p): out[r["d"]].append((q, r))
    return out
def pick(scored, key, thr_q=None, hist=None):
    tr = []
    for d in sorted(scored):
        lst = sorted(scored[d], key=lambda t: -t[0])
        if thr_q is not None and lst[0][0] < thr_q: continue
        tr.append((d, lst[0][1]["s"], lst[0][1][key]))
    return tr
def show(name, tr):
    if len(tr) < 10: print("%-58s too few (%d)" % (name, len(tr))); return
    for per, sel in (("2025", [t for t in tr if t[0] < "2026"]), ("2026", [t for t in tr if t[0] >= "2026"])):
        r = np.array([t[2] for t in sel]) if sel else np.array([0.])
        eq = np.prod(1 + 0.25 * r)
        print("%-58s %s n=%3d avg %+6.2f%% med %+6.2f%% win %3.0f%% best %+5.0f%% | $25k@25%%: $%7.0f" % (
            name if per == "2025" else "", per, len(sel), r.mean() * 100, np.median(r) * 100, (r > 0).mean() * 100, r.max() * 100, 25000 * eq))
res = {}
base = collections.defaultdict(list)
for r in rows:
    if r["d"][:7] in test_months: base[r["d"]].append(r)
rng = np.random.default_rng(3)
for key in ("r_open", "r_1030", "r_1030_tr"):
    show("BASELINE random pick, " + key, [(d, l[0]["s"], l[rng.integers(len(l))][key]) for d, l in sorted(base.items())])
    show("BASELINE biggest day-1 gain, " + key, [(d, max(l, key=lambda r: r["night"]["dayret"])["s"], max(l, key=lambda r: r["night"]["dayret"])[key]) for d, l in sorted(base.items())])
for mode, keys in (("open", ("r_open", "r_open_tr")), ("1030", ("r_1030", "r_1030_tr"))):
    runk = "run_open" if mode == "open" else "run_1030"
    for tname, target in (("runner>=+20%", lambda r, k=runk: int(r[k] >= 0.20)), ("trade wins", lambda r, k=keys[0]: int(r[k] > 0))):
        for model in ("gbm", "logit"):
            sc = walk(mode, target, model)
            allp = np.array([q for v in sc.values() for q, _ in v])
            for key in keys:
                for qn, thr in (("every day", None), ("only top-30% scores", np.quantile(allp, 0.7)) if False else ("every day", None),):
                    pass
                show("%s %s %s -> %s" % (mode, tname, model, key), pick(sc, key))
                # stricter: trade only on days the top score beats that model's own median top score from earlier months
                tops = sorted(sc); prev_tops = []; strict = []
                for d in tops:
                    lst = sorted(sc[d], key=lambda t: -t[0])
                    if len(prev_tops) >= 40 and lst[0][0] >= np.quantile(prev_tops, 0.6):
                        strict.append((d, lst[0][1]["s"], lst[0][1][key]))
                    prev_tops.append(lst[0][0])
                show("   ...only strongest days (top 40% of scores so far)", strict)
            res[(mode, tname, model)] = sc
# what the model leans on: correlation of each feature with the runner label (all data, for reading only)
names = sorted(list(rows[0]["night"]) + list(rows[0]["opn"]) + list(rows[0]["hour"]))
A = np.array([[{**r["night"], **r["opn"], **r["hour"]}[k] for k in names] for r in rows], float)
y = np.array([r["run_1030"] >= 0.2 for r in rows], float)
print("\nfeature vs 'runs +20% after 10:30' (rank corr, all 3 years):")
from scipy.stats import spearmanr
for k, col in sorted(zip(names, A.T), key=lambda z: -abs(np.nan_to_num(spearmanr(z[1], y, nan_policy="omit")[0]))):
    print("  %-10s %+.3f" % (k, spearmanr(col, y, nan_policy="omit")[0]))
