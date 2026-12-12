"""Intraday backtest across every downloaded stock. Long and short, flat by 15:55 ET.
Entry at the close of the signal bar; stop/target checked on later bars' high/low;
if both are touched in one bar, the stop counts (worst case). Costs per side: COST."""
import os, sys, json, glob, datetime, itertools, collections
import numpy as np
B = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, B)
COST = float(os.environ.get("COST", "0.0005"))   # 5 bps a side: spread + slippage
NS = 78; FLAT = 76                                # slot 76 = 15:50 bar, closes 15:55

def eoff(ts):
    d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ts))
    y = d.year
    def nsun(m, n):
        x = datetime.datetime(y, m, 1); x += datetime.timedelta(days=(6 - x.weekday()) % 7)
        return x + datetime.timedelta(weeks=n - 1)
    return -4 if nsun(3, 2) + datetime.timedelta(hours=7) <= d < nsun(11, 1) + datetime.timedelta(hours=6) else -5

def load(path):
    d = json.load(open(path))
    t = d["t"]
    if not t: return None
    days = collections.OrderedDict()
    for i, ts in enumerate(t):
        if d["c"][i] is None or d["o"][i] is None: continue
        loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
        k = (loc.hour * 60 + loc.minute - 570) // 5
        if not 0 <= k < NS: continue
        days.setdefault(loc.date(), {})[k] = (d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0)
    dates = [x for x, b in days.items() if len(b) >= 70 and 0 in b]
    if len(dates) < 30: return None
    A = np.full((len(dates), NS, 5), np.nan)
    for j, dt in enumerate(dates):
        for k, v in days[dt].items(): A[j, k] = v
    # forward fill missing bars with prior close (flat bar, zero vol)
    for j in range(len(dates)):
        for k in range(1, NS):
            if np.isnan(A[j, k, 3]):
                c = A[j, k - 1, 3]; A[j, k] = (c, c, c, c, 0)
    return dates, A

def sim(A, j, k, side, stop, target, flat=FLAT):
    """Enter at close of bar k. -> net return on notional, R multiple (or nan)."""
    e = A[j, k, 3]
    for m in range(k + 1, flat + 1):
        h, l = A[j, m, 1], A[j, m, 2]
        if side > 0:
            if stop is not None and l <= stop: x = min(stop, A[j, m, 0]); break
            if target is not None and h >= target: x = max(target, A[j, m, 0]); break
        else:
            if stop is not None and h >= stop: x = max(stop, A[j, m, 0]); break
            if target is not None and l <= target: x = min(target, A[j, m, 0]); break
    else:
        x = A[j, flat, 3]
    r = side * (x - e) / e - 2 * COST
    R = side * (x - e) / abs(e - stop) if stop is not None and e != stop else np.nan
    return r, R

# ------------------------------------------------------------ strategies
def orb(A, dates, j, prevc, n=3, stopm="mid", tgt=1.0, side=1, deadline=24, rvol=0.0, ctx=None):
    o = A[j, :n]; hi, lo = np.max(o[:, 1]), np.min(o[:, 2])
    if rvol:
        past = ctx["orvol"][max(0, j - 10):j]
        if len(past) < 5 or ctx["orvol"][j] < rvol * np.mean(past): return None
    for k in range(n, deadline):
        c = A[j, k, 3]
        if (side > 0 and c > hi) or (side < 0 and c < lo):
            stop = (hi + lo) / 2 if stopm == "mid" else (lo if side > 0 else hi)
            risk = abs(c - stop)
            if risk <= 0: return None
            target = None if tgt is None else c + side * tgt * risk
            return sim(A, j, k, side, stop, target)
    return None

def gap(A, dates, j, prevc, g=0.02, mode="go", tgt=None):
    gp = A[j, 0, 0] / prevc - 1
    if abs(gp) < g: return None
    s = np.sign(gp) if mode == "go" else -np.sign(gp)
    b0 = A[j, 0]
    if mode == "go" and np.sign(b0[3] - b0[0]) != s: return None   # first bar must confirm
    stop = b0[2] if s > 0 else b0[1]
    if mode == "fade": stop = None
    e = b0[3]
    target = None if (tgt is None or stop is None) else e + s * tgt * abs(e - stop)
    return sim(A, j, 0, s, stop, target)

def morning_mom(A, dates, j, prevc, thr=0.01, at=5, side=1):
    """Move from prior close to 10:00 >= thr: ride it (side 1) or fade it (side -1) to the close."""
    r = A[j, at, 3] / prevc - 1
    if abs(r) < thr: return None
    return sim(A, j, at, side * np.sign(r), None, None)

def last_half_hour(A, dates, j, prevc, thr=0.0):
    """Gao et al.: first half-hour return (prev close -> 10:00) predicts the last half hour."""
    r = A[j, 5, 3] / prevc - 1
    if abs(r) < thr or r == 0: return None
    return sim(A, j, 71, np.sign(r), None, None)

def vwap_rev(A, dates, j, prevc, dev=0.02, at=12, side=-1):
    """At slot `at` (10:30 for 12), price stretched dev from VWAP: fade (side -1) or ride (side 1)."""
    tp = (A[j, :at + 1, 1] + A[j, :at + 1, 2] + A[j, :at + 1, 3]) / 3
    v = A[j, :at + 1, 4]
    if v.sum() <= 0: return None
    vw = (tp * v).sum() / v.sum()
    d = A[j, at, 3] / vw - 1
    if abs(d) < dev: return None
    return sim(A, j, at, side * np.sign(d), None, None)

GRID = []
for n, st, tg, sd, rv in itertools.product((3, 6), ("mid", "far"), (1.0, 2.0, None), (1, -1), (0.0, 1.5, 2.5)):
    GRID.append(("ORB%dm %s stop tgt=%s %s rvol>=%s" % (n * 5, st, tg if tg else "close", "long" if sd > 0 else "short", rv),
                 orb, dict(n=n, stopm=st, tgt=tg, side=sd, rvol=rv)))
for g, m, tg in itertools.product((0.02, 0.04, 0.08), ("go", "fade"), (None, 2.0)):
    if m == "fade" and tg: continue
    GRID.append(("gap-%s >=%d%% tgt=%s" % (m, g * 100, tg if tg else "close"), gap, dict(g=g, mode=m, tgt=tg)))
for thr, sd, at in itertools.product((0.01, 0.02, 0.04), (1, -1), (5, 11)):
    GRID.append(("%s move >=%d%% by %s -> close" % ("ride" if sd > 0 else "fade", thr * 100, "10:00" if at == 5 else "10:30"),
                 morning_mom, dict(thr=thr, side=sd, at=at)))
for thr in (0.0, 0.01, 0.02):
    GRID.append(("last-half-hour momentum thr=%d%%" % (thr * 100), last_half_hour, dict(thr=thr)))
for dv, sd, at in itertools.product((0.01, 0.02, 0.03), (1, -1), (12, 36)):
    GRID.append(("%s VWAP stretch >=%d%% at %s -> close" % ("ride" if sd > 0 else "fade", dv * 100, "10:30" if at == 12 else "12:30"),
                 vwap_rev, dict(dev=dv, side=sd, at=at)))

def run():
    files = sorted(glob.glob(B + "/data/*.json"))
    alldates = set()
    stocks = {}
    for f in files:
        x = load(f)
        if x: stocks[os.path.basename(f)[:-5]] = x; alldates.update(x[0])
    alldates = sorted(alldates)
    cut = alldates[len(alldates) // 2]
    print("stocks", len(stocks), "sessions", len(alldates), alldates[0], "->", alldates[-1], "| test from", cut, file=sys.stderr)
    # trades[strategy] = list of (date, sym, ret, R)
    trades = {name: [] for name, _, _ in GRID}
    for si, (sym, (dates, A)) in enumerate(stocks.items()):
        ctx = {"orvol": [A[j, :6, 4].sum() for j in range(len(dates))]}
        for j in range(1, len(dates)):
            if (dates[j] - dates[j - 1]).days > 5: continue
            prevc = A[j - 1, NS - 1, 3]
            for name, fn, kw in GRID:
                kw2 = dict(kw)
                if fn is orb: kw2["ctx"] = ctx
                out = fn(A, dates, j, prevc, **kw2)
                if out is not None:
                    trades[name].append((dates[j].isoformat(), sym, float(out[0]), float(out[1])))
        if si % 200 == 0: print(" ", si, file=sys.stderr)
    json.dump({"cut": cut.isoformat(), "cost": COST, "trades": trades}, open(B + "/trades_%s.json" % os.environ.get("TAG", "base"), "w"))

if __name__ == "__main__":
    run()
