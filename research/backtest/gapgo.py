"""Morning gap-and-go on 5-minute bars with pre-market (60 sessions, ~1,100 small caps).
Each morning: stocks $1-20 that gap up >= G with pre-market volume >= PV x their average daily volume.
Rank, take at most N trades a day, entries only 9:35-10:30, flat by 15:55. Stop checked before target in a bar.
Pick on the FIRST 30 sessions, read the LAST sessions once."""
import os, json, glob, collections, itertools, math, sys
import numpy as np
sys.path.insert(0, ".")
from events import load, NS
COST = float(os.environ.get("COST", "0.003"))
FL = 76; LAST_ENTRY = 12          # bar 12 = 10:30
cands = collections.defaultdict(list)   # date -> list of dicts
for f in sorted(glob.glob("small/*.json")):
    x = load(f)
    if not x: continue
    dates, A, P = x; s = os.path.basename(f)[:-5]
    dayvol = np.nansum(A[:, :, 4], 1)
    for j in range(5, len(dates)):
        if (dates[j] - dates[j - 1]).days > 5: continue
        pc = A[j - 1, NS - 1, 3]; op = A[j, 0, 0]
        if not (1 <= pc < 20) or not op: continue
        gap = op / pc - 1
        if gap < 0.08: continue
        pre = P[j]   # Yahoo gives no pre-market volume: use how many pre-market 5-min bars traded
        pmh = max((b[1] for b in pre), default=op)
        avg0 = np.nanmean(A[max(0, j - 20):j, 0, 4])
        cands[dates[j]].append(dict(s=s, gap=gap, pvr=len(pre) / 66, act=len(pre), ov=A[j, 0, 4] / avg0 if avg0 else 0,
                                    dv0=A[j, 0, 4] * A[j, 0, 3], pmh=pmh, A=A[j], pc=pc))
days = sorted(cands); split = days[len(days) // 2]
print("sessions %d (%s to %s), split at %s; candidate stock-days (gap>=8%%): %d" % (len(days), days[0], days[-1], split, sum(map(len, cands.values()))))
def ema(c, n=9):
    a = 2 / (n + 1); o = np.empty_like(c); o[0] = c[0]
    for i in range(1, len(c)): o[i] = a * c[i] + (1 - a) * o[i - 1]
    return o
def entry(x, kind):
    """returns (bar index entered, price, stop) or None"""
    A = x["A"]; o0, h0, l0, c0 = A[0, :4]
    if kind == "green open candle":            # first 5 min green and closed in upper half: buy 9:35 open
        if c0 > o0 and (c0 - l0) >= 0.5 * (h0 - l0): return 1, A[1, 0], l0
        return None
    if kind == "opening range break":           # buy-stop above the first 5-min high
        for k in range(1, LAST_ENTRY + 1):
            if A[k, 1] > h0: return k, max(A[k, 0], h0), l0
        return None
    if kind == "pre-market high break":        # buy-stop above the pre-market high (if open is under it)
        p = x["pmh"]
        if A[0, 0] >= p: return None
        if A[0, 1] > p: return None   # broken in the first 5 min: 9:30 volume not known yet
        for k in range(1, LAST_ENTRY + 1):
            if A[k, 1] > p: return k, max(A[k, 0], p), min(A[max(0, k - 1):k + 1, 2].min(), p * 0.93)
        return None
    if kind == "first pullback":               # new high, then 1-3 red/lower bars holding VWAP, buy break of pullback bar high
        pv = np.cumsum(A[:, 3] * A[:, 4]); vv = np.cumsum(A[:, 4]); vwap = pv / np.maximum(vv, 1)
        hod = h0; pb = None
        for k in range(1, LAST_ENTRY + 1):
            o, h, l, c = A[k, :4]
            if pb is not None:
                if h > pb[1] and pb[1] < hod * 1.0001 and l > vwap[k - 1] * 0.99: return k, max(o, pb[1]), pb[2]
                if l < vwap[k]: pb = None
            if h > hod: hod = h; pb = None
            elif c < o and l > vwap[k]: pb = (k, h, min(l, (pb or (0, 0, l))[2]))
        return None
    if kind == "9-EMA hold, 10:00":            # at 10:00 above VWAP and 9-EMA, higher low: buy 10:00 open
        k = 6; c = A[:k, 3]; e9 = ema(A[:, 3])
        pv = np.cumsum(A[:, 3] * A[:, 4]); vv = np.cumsum(A[:, 4]); vwap = pv / np.maximum(vv, 1)
        if c[-1] > vwap[k - 1] and c[-1] > e9[k - 1] and A[k - 1, 3] > A[0, 0]: return k, A[k, 0], A[:k, 2].min()
        return None
def manage(x, k, e, stop, exit_):
    A = x["A"]
    if stop >= e: stop = e * 0.92
    if e / stop - 1 > 0.25: stop = e * 0.8      # cap risk
    risk = e - stop; tgt = {"2R": e + 2 * risk, "3R": e + 3 * risk}.get(exit_)
    half = exit_ == "half 2R + trail"; got_half = False; booked = 0.0
    for m in range(k, FL + 1):
        o, h, l, c = A[m, :4]
        if m == k:                              # entered inside this bar: only a close under the stop counts
            if c <= stop: return stop / e - 1 - 2 * COST
            continue
        if l <= stop:
            px = min(stop, o) / e - 1
            return (booked + 0.5 * px if got_half else px) - 2 * COST
        if tgt and h >= tgt: return max(tgt, o) / e - 1 - 2 * COST
        if half and not got_half and h >= e + 2 * risk: got_half = True; booked = 0.5 * (2 * risk / e); stop = max(stop, e)
        if exit_ in ("trail", "half 2R + trail") and m - k >= 2:
            if c < A[m - 1, 2]:                 # close under the prior bar's low: out
                px = c / e - 1; return (booked + 0.5 * px if got_half else px) - 2 * COST
        if exit_ == "trail 3-bar low" and m - k >= 3: stop = max(stop, A[m - 3:m, 2].min())
    px = A[FL, 3] / e - 1
    return (booked + 0.5 * px if got_half else px) - 2 * COST
RANK = {"biggest gap": lambda x: -x["gap"], "pre-mkt activity": lambda x: -x["act"], "9:30 bar rel volume": lambda x: -x["ov"],
        "9:30 bar $ volume": lambda x: -x["dv0"]}
def sim(G, PV, rank, kind, exit_, N):
    tr = []
    for d in days:
        lst = sorted([x for x in cands[d] if x["gap"] >= G and x["pvr"] >= PV], key=RANK[rank]); n = 0
        for x in lst:
            if n >= N: break
            en = entry(x, kind)
            if en is None: continue
            tr.append((d, x["s"], manage(x, *en, exit_))); n += 1
    return tr
def st(tr):
    if len(tr) < 12: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt, eq=float(np.prod([1 + 0.25 * np.mean(v) * min(len(v), 2) for v in by.values()])))
res = []
grid = list(itertools.product((0.10, 0.20, 0.40), (0.0, 0.5), list(RANK),
                              ("green open candle", "opening range break", "pre-market high break", "first pullback", "9-EMA hold, 10:00"),
                              ("2R", "3R", "trail", "trail 3-bar low", "half 2R + trail", "close"), (1, 2)))
for key in grid:
    tr = sim(*key)
    a = st([t for t in tr if t[0] < split]); b = st([t for t in tr if t[0] >= split])
    if a and b: res.append((key, a, b, tr))
res.sort(key=lambda z: -z[1]["t"])
f = lambda s: "n=%3d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
lab = lambda k: "gap>=%d%% pre-mkt bars>=%.0f%% %-19s %-22s %-16s %d" % (k[0] * 100, k[1] * 100, k[2], k[3], k[4], k[5])
print("%d versions with enough trades (of %d). Ranked by FIRST-half t:" % (len(res), len(grid)))
for z in res[:20]: print(lab(z[0]), "|", f(z[1]), "|", f(z[2]))
print("\nPRE-COMMITTED:", lab(res[0][0])); print("  first half ", f(res[0][1])); print("  second half", f(res[0][2]))
print("top-20 first-half versions profitable in second half: %d/20" % sum(z[2]["avg"] > 0 for z in res[:20]))
print("positive in both halves: %d/%d" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res)))
for i, name in ((3, "entry"), (4, "exit"), (2, "rank"), (0, "gap")):
    print("\nby %s (average over all other choices):" % name)
    for v in sorted({z[0][i] for z in res}, key=str):
        sub = [z for z in res if z[0][i] == v]
        print("  %-24s first %+6.2f%%  second %+6.2f%%  both>0: %d/%d" % (v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
json.dump([{"key": list(z[0]), "a": z[1], "b": z[2], "trades": [[str(t[0]), t[1], float(t[2])] for t in z[3]]} for z in res], open("gapgo.json", "w"), default=float)
