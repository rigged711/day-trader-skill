"""Round 25: market-temperature filters on the long, fixed before looking. A filter counts only if the long is
positive in at least 4 of the 5 years (2022-2026). Temperature measures, all known before 10:30 that day:
  IWM above its 20- or 50-day average (small caps trending up);
  screener picks the night before above the trailing 60-day median (how many stocks are running);
  60%+ gappers that morning (pit lists) above their 60-day median;
  green-first-hour rate of the last 10 signals >= 60%."""
import pickle, json, numpy as np, collections
CL = {**pickle.load(open("cache22_old.pkl", "rb"))[0], **pickle.load(open("cache22.pkl", "rb"))[0]}
days = sorted(CL)
iwm = {}
for f in ("alp/daily_old.json", "alp/daily.json"):
    for r in json.load(open(f)).get("IWM", []): iwm[r[0]] = r[4]
iw = sorted(iwm.items()); idx = {d: i for i, (d, _) in enumerate(iw)}
def iwm_up(d, n):
    i = idx.get(d)
    if i is None or i < n + 1: return None
    c = [x for _, x in iw[i - n - 1:i - 1]]; return iw[i - 1][1] > np.mean(c)    # yesterday's close vs its n-day average
npk = collections.Counter(p["d"] for f in ("pit_old_picks.json", "pit_picks.json") for p in json.load(open(f)))
ngp = collections.Counter(p["d"] for f in ("pit_old_short.json", "pit_short.json") for p in json.load(open(f)))
alld = sorted(iwm)
def above_med(cnt, d):
    i = alld.index(d) if d in iwm else None
    if i is None or i < 60: return None
    return cnt.get(d, 0) > np.median([cnt.get(x, 0) for x in alld[i - 60:i]])
top = [(d, L[0]["ret"], L[0]) for d in days for L in [[x for x in CL[d] if x["ok"]]] if L]
green = []
for d in days:
    L = [x for x in CL[d] if x["ok"] or not x["green"]]
    if L: green.append((d, L[0]["green"]))
gr = dict(green)
def green_rate(d):
    prev = [g for x, g in green if x < d][-10:]
    return len(prev) == 10 and np.mean(prev) >= 0.6
def hot(sig, take):
    out, h = [], []
    for d, r, x in sig:
        if len(h) >= 10 and sum(h[-10:]) > 0 and take(d, x): out.append((d, r))
        h.append(r)
    return out
def show(nm, tr):
    s = []; pos = 0
    for y in ("2022", "2023", "2024", "2025", "2026"):
        a = np.array([r for d, r in tr if d[:4] == y]); m = a.mean() if len(a) else 0; pos += m > 0
        s.append("%s %3d %+5.1f%%" % (y, len(a), 100 * m))
    a = np.array([r for d, r in tr])
    print("%-44s %s | all %3d %+5.1f%% | years up %d%s" % (nm, " | ".join(s), len(a), 100 * a.mean(), pos, "  <== passes" if pos >= 4 else ""))
F = {"none": lambda d: True, "IWM above 20-day": lambda d: iwm_up(d, 20), "IWM above 50-day": lambda d: iwm_up(d, 50),
     "many screener picks": lambda d: above_med(npk, d), "many 60%+ gappers": lambda d: above_med(ngp, d), "green rate of last 10 >= 60%": green_rate}
for nm, f in F.items():
    show("VWAP/EMA + " + nm, [(d, r) for d, r, x in top if x["vw"] and f(d)])
    show("hot + VWAP/EMA + " + nm, hot(top, lambda d, x, f=f: x["vw"] and f(d)))
