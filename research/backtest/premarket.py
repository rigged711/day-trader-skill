"""Trading INSIDE the pre-market (4:00-9:30) on 5-minute bars, 60 sessions, ~1,100 small caps.
A stock 'goes' when its pre-market price is >= G above yesterday's close on >= V pre-market bars that traded (Yahoo has no pre-market volume).
Entries: the next bar after it first qualifies, or a break of its pre-market high later on.
Exits: the 9:30 open, 9:45, 10:00, a trailing stop, or the close. Pre-market costs 0.6% a side (wide spreads).
Pick on the FIRST half of the sessions, read the SECOND half once."""
import os, json, glob, collections, datetime, itertools, math, sys
import numpy as np
sys.path.insert(0, ".")
from events import eoff
PRE = 66; NS = 78; FL = 76
CPRE = float(os.environ.get("CPRE", "0.006")); CREG = 0.003
def load(path):
    d = json.load(open(path)); days = collections.OrderedDict()
    for i, ts in enumerate(d["t"]):
        if d["c"][i] is None or d["o"][i] is None: continue
        loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
        k = (loc.hour * 60 + loc.minute - 570) // 5 + PRE      # 0 = 4:00, 66 = 9:30
        if 0 <= k < PRE + NS: days.setdefault(loc.date(), {})[k] = (d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0)
    return days
ev = collections.defaultdict(list)
for f in sorted(glob.glob("small/*.json")):
    s = os.path.basename(f)[:-5]; days = load(f); ds = list(days)
    for j in range(1, len(ds)):
        dt, prev = ds[j], days[ds[j - 1]]
        if (dt - ds[j - 1]).days > 5 or PRE not in days[dt]: continue
        regs = [k for k in prev if k >= PRE]
        if not regs: continue
        pc = prev[max(regs)][3]
        if not (0.5 <= pc < 20): continue
        b = days[dt]
        # full grid of bars, forward-filled, with volume 0 where no trade
        A = np.full((PRE + NS, 5), np.nan); last = None
        for k in range(PRE + NS):
            if k in b:
                A[k] = b[k]; last = b[k][3]
                if k < PRE: A[k, 4] = 1   # no pre-market volume from Yahoo: mark that the bar traded
            elif last is not None: A[k] = (last, last, last, last, 0)
        if np.isnan(A[PRE, 0]) or np.isnan(A[PRE + FL, 3]): continue
        cumdv = np.cumsum([1 if (k in b and k < PRE) else 0 for k in range(PRE + NS)])  # pre-market bars that traded
        mx = A[:PRE, 3] / pc - 1
        if np.nanmax(np.nan_to_num(mx, nan=-1)) < 0.15: continue
        ev[dt].append(dict(s=s, A=A, pc=pc, cumdv=cumdv))
days = sorted(ev); split = days[len(days) // 2]
print("sessions %d, split %s; stock-days that traded >=15%% up in pre-market: %d" % (len(days), split, sum(map(len, ev.values()))))
T = {"from 4:00": 0, "from 7:00": 36, "from 8:00": 48, "from 9:00": 60}
def trigger(x, G, V, start):
    A, pc = x["A"], x["pc"]
    for k in range(T[start], PRE - 1):
        if not np.isnan(A[k, 3]) and A[k, 4] > 0 and A[k, 3] / pc - 1 >= G and x["cumdv"][k] >= V: return k
    return None
def trade(x, k, entry, exit_):
    A = x["A"]
    if entry == "next bar":
        ke, e = k + 1, A[k + 1, 0]
    else:  # break of pre-market high made up to the trigger, within the next hour of pre-market
        hi = np.nanmax(A[:k + 1, 1]); ke = None
        for m in range(k + 1, min(PRE, k + 13)):
            if A[m, 1] > hi and A[m, 4] > 0: ke, e = m, max(A[m, 0], hi); break
        if ke is None: return None
    if np.isnan(e) or e <= 0: return None
    stop = e * 0.88
    end = {"at 9:30 open": PRE, "at 9:45": PRE + 3, "at 10:00": PRE + 6, "trail": PRE + FL, "close": PRE + FL}[exit_]
    cost = CPRE + (CPRE if exit_ == "at 9:30 open" else CREG)
    for m in range(ke + 1, end + 1):
        o, h, l, c, v = A[m]
        if m == end and exit_ == "at 9:30 open": return o / e - 1 - cost
        if v > 0 and l <= stop: return min(stop, o) / e - 1 - (CPRE + (CPRE if m < PRE else CREG))
        if exit_ == "trail" and m - ke >= 3 and v > 0: stop = max(stop, np.nanmin(A[m - 3:m, 2]))
    return A[end, 3] / e - 1 - cost
def sim(G, V, start, entry, exit_, rank, N):
    tr = []
    for d in days:
        hits = []
        for x in ev[d]:
            k = trigger(x, G, V, start)
            if k is not None: hits.append((k, -x["cumdv"][k], x))
        hits.sort(key=(lambda h: (h[0], h[1])) if rank == "first to qualify" else (lambda h: h[1]))
        n = 0
        for k, _, x in hits:
            if n >= N: break
            r = trade(x, k, entry, exit_)
            if r is None: continue
            tr.append((d, x["s"], r)); n += 1
    return tr
def st(tr):
    if len(tr) < 12: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()]); tt = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)
    return dict(n=len(r), avg=r.mean(), med=np.median(r), win=(r > 0).mean(), t=tt)
res = []
grid = list(itertools.product((0.2, 0.4, 0.8), (6, 24), tuple(T), ("next bar", "pre-mkt high break"),
                              ("at 9:30 open", "at 9:45", "at 10:00", "trail", "close"), ("first to qualify", "most active"), (1, 2)))
for key in grid:
    tr = sim(*key); a = st([t for t in tr if t[0] < split]); b = st([t for t in tr if t[0] >= split])
    if a and b: res.append((key, a, b, tr))
res.sort(key=lambda z: -z[1]["t"])
f = lambda s: "n=%3d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])
lab = lambda k: "up>=%d%% bars>=%s %-9s %-18s %-12s %-16s %d" % (k[0] * 100, "%d" % k[1], k[2], k[3], k[4], k[5], k[6])
print("%d versions with enough trades (of %d). Ranked by FIRST-half t:" % (len(res), len(grid)))
for z in res[:20]: print(lab(z[0]), "|", f(z[1]), "|", f(z[2]))
print("\nPRE-COMMITTED:", lab(res[0][0])); print("  first half ", f(res[0][1])); print("  second half", f(res[0][2]))
print("top-20 first-half versions profitable in second half: %d/20" % sum(z[2]["avg"] > 0 for z in res[:20]))
print("positive in both halves: %d/%d" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res)))
for i, name in ((2, "start"), (3, "entry"), (4, "exit"), (0, "up%")):
    print("\nby %s:" % name)
    for v in sorted({z[0][i] for z in res}, key=str):
        sub = [z for z in res if z[0][i] == v]
        print("  %-20s first %+6.2f%%  second %+6.2f%%  both>0: %d/%d" % (v, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
json.dump([{"key": list(z[0]), "a": z[1], "b": z[2], "trades": [[str(t[0]), t[1], float(t[2])] for t in z[3]]} for z in res], open("premarket.json", "w"), default=float)
