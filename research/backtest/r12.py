"""Round 12: Momentum's two indicators, tested as he describes them (1-minute Alpaca bars, 2024-2026).
  VWAP: above it buyers are in control, below it sellers. Pullbacks to VWAP are "the majority of my biggest trades".
  EMAs 9/20/50: 9 under 20 = downtrend, stay out. 9 over 20 = hunt pullbacks into them, ride the front side.
LONG  signal on a closed bar (1-min or 5-min): 9 EMA > 20 EMA (optionally 20 > 50), close above VWAP, the bar's low
      pulled back to the level (VWAP or the 9 EMA, within 0.3%) and closed above it. Buy-stop above that bar's high,
      good for 2 bars; stop under the pullback bar's low (1% to 15% away).
SHORT the mirror (the VWAP flip): 9 < 20, close below VWAP, bar's high rallied into the level and closed under it.
Exits: 2R, 3R, a timeframe close back through the 9 EMA, or 15:55. Stops are checked before targets.
Stocks: Momentum's screener picks (the day after his filters fire), and/or gap-ups of 10%+ (prior close $1-20).
One trade a day: the earliest entry among the day's stocks. Costs 0.3% a side; shorts also 1% borrow.
Level 2 and Time & Sales (his confirmation) cannot be tested: there is no order-book history here.
Pick on 2024-25 by t-statistic; 2026 read once. Also: his VWAP/EMA rule as a filter on the current 10:30 long."""
import json, os, glob, collections, itertools, math, sys
import numpy as np
from multiprocessing import Pool
exec(open("m1test.py").read().split("def entries")[0])   # grid, ff, daily, O (=9:30), C
C, BORROW = 0.003, 0.01
picks = {(p["sym"], p["d"]) for p in json.load(open("screener_picks.json"))
         if all(p.get(k) for k in ("vol5m", "rvol2", "float20", "cap2b"))}
pc_op = {}
for s, R in daily.items():
    for i in range(1, len(R)): pc_op[(s, R[i][0])] = (R[i - 1][4], R[i][1])

def ema(x, n):
    out = np.full(len(x), np.nan); a = 2 / (n + 1); v = np.nan
    for i, xi in enumerate(x):
        if np.isnan(xi): out[i] = v; continue
        v = xi if np.isnan(v) else v + a * (xi - v); out[i] = v
    return out

CFG = list(itertools.product(("long", "short"), (1, 5), ("9:30", "4:00"), ("VWAP", "9 EMA"), ("9>20", "9>20>50"), ("to 11:00", "to 15:00")))
EXITS = ("2R", "3R", "9 EMA break", "15:55")

def bars(A1, tf):
    if tf == 1: return A1[:, 0], A1[:, 1], A1[:, 2], A1[:, 3], np.nan_to_num(A1[:, 4])
    B = A1.reshape(144, 5, 5)
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore")
        return B[:, 0, 0], np.nanmax(B[:, :, 1], 1), np.nanmin(B[:, :, 2], 1), B[:, 4, 3], np.nansum(np.nan_to_num(B[:, :, 4]), 1)

def trade(A1, sign, k, e, stop, tf, e9, c_tf):
    """vectorized exits for an entry inside minute k at price e. sign +1 long, -1 short. returns {exit: net return}"""
    risk = abs(e - stop); H = A1[k + 1:686, 1]; L = A1[k + 1:686, 2]; Op = A1[k + 1:686, 0]
    hit_stop = (L <= stop) if sign > 0 else (H >= stop)
    istop = int(np.argmax(hit_stop)) if hit_stop.any() else None
    def at(i, px): return sign * (px - e) / e
    out = {}
    for ex in EXITS:
        r = None
        if ex in ("2R", "3R"):
            m = 2 if ex == "2R" else 3; tgt = e + sign * m * risk
            hit = (H >= tgt) if sign > 0 else (L <= tgt)
            it = int(np.argmax(hit)) if hit.any() else None
            if istop is not None and (it is None or istop <= it):
                r = at(istop, min(stop, Op[istop]) if sign > 0 else max(stop, Op[istop]))
            elif it is not None:
                r = at(it, max(tgt, Op[it]) if sign > 0 else min(tgt, Op[it]))
        elif ex == "9 EMA break":
            # timeframe bars that close after the entry minute, back through the 9 EMA; exit at the next minute's open
            ends = np.arange(len(c_tf)) * tf + tf - 1
            brk = np.where((ends > k) & (ends < 685) & ((c_tf < e9) if sign > 0 else (c_tf > e9)))[0]
            ib = int(ends[brk[0]] + 1 - (k + 1)) if len(brk) else None
            if istop is not None and (ib is None or istop < ib):
                r = at(istop, min(stop, Op[istop]) if sign > 0 else max(stop, Op[istop]))
            elif ib is not None: r = at(ib, Op[ib])
        else:
            if istop is not None: r = at(istop, min(stop, Op[istop]) if sign > 0 else max(stop, Op[istop]))
        if r is None: r = at(None, A1[685, 3])
        out[ex] = float(r) - 2 * C - (BORROW if sign < 0 else 0)
    return out

def one_day(fpath):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath)); rows = []
    for s, b in M.items():
        if (s, d) not in pc_op: continue
        pc, op = pc_op[(s, d)]
        inpick = (s, d) in picks; ingap = 1 <= pc < 20 and op >= 1.1 * pc
        if not (inpick or ingap): continue
        A1 = ff(grid(b, d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        cache = {}
        for ci, (dr, tf, vb, lvl, tr, win) in enumerate(CFG):
            if (tf, vb) not in cache:
                o, h, l, c, v = bars(A1, tf)
                tp = (h + l + c) / 3; start = (O if vb == "9:30" else 0) // tf
                idx = np.arange(len(c)); live = idx >= start
                pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0))
                with np.errstate(all="ignore"): vw = np.where(vv > 0, pv / vv, np.nan)
                cache[(tf, vb)] = (o, h, l, c, vw, ema(c, 9), ema(c, 20), ema(c, 50))
            o, h, l, c, vw, e9, e20, e50 = cache[(tf, vb)]
            sign = 1 if dr == "long" else -1
            lev = vw if lvl == "VWAP" else e9
            ends = np.arange(len(c)) * tf + tf - 1                    # minute index of each bar's last minute
            wend = 420 if win == "to 11:00" else 660
            with np.errstate(all="ignore"):
                if sign > 0:
                    m = (e9 > e20) & (c > vw) & (c > lev) & (l <= lev * 1.003)
                    if tr == "9>20>50": m &= e20 > e50
                else:
                    m = (e9 < e20) & (c < vw) & (c < lev) & (h >= lev * 0.997)
                    if tr == "9>20>50": m &= e20 < e50
            m &= (ends >= O + 4) & (ends < wend)
            for j in np.where(m)[0]:
                trig = h[j] if sign > 0 else l[j]; stop = l[j] if sign > 0 else h[j]
                k0 = ends[j] + 1; k1 = min(k0 + 2 * tf, 684)
                seg = A1[k0:k1]
                hit = (seg[:, 1] > trig) if sign > 0 else (seg[:, 2] < trig)
                if not hit.any(): continue
                k = k0 + int(np.argmax(hit)); e = max(trig, A1[k, 0]) if sign > 0 else min(trig, A1[k, 0])
                if sign > 0: stop = min(max(stop, e * 0.85), e * 0.99)
                else: stop = max(min(stop, e * 1.15), e * 1.01)
                rows.append((d, s, inpick, ingap, ci, int(k), trade(A1, sign, k, e, stop, tf, e9, c)))
                break
    return rows

def stt(tr):
    if len(tr) < 20: return None
    r = np.array([t[2] for t in tr]); by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[2])
    dr = np.array([np.mean(v) for v in by.values()])
    return dict(n=len(r), avg=float(r.mean()), med=float(np.median(r)), win=float((r > 0).mean()), t=float(dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr)) + 1e-12)))
f = lambda s: "n=%4d avg %+6.2f%% med %+6.2f%% win %3.0f%% t%+4.1f" % (s["n"], s["avg"] * 100, s["med"] * 100, s["win"] * 100, s["t"])

if __name__ == "__main__":
    files = sorted(glob.glob("alp/m1/*.json"))
    with Pool(4) as P: allrows = [r for rs in P.imap(one_day, files, chunksize=4) for r in rs]
    print("trades found (stock-day x setup):", len(allrows))
    byk = collections.defaultdict(lambda: collections.defaultdict(list))
    for d, s, ip, ig, ci, k, R in allrows: byk[ci][d].append((k, s, ip, ig, R))
    res = []
    for ci, cfg in enumerate(CFG):
        for uni, ex in itertools.product(("screener picks", "gap-ups 10%+", "both"), EXITS):
            tr = []
            for d in sorted(byk[ci]):
                c_ = [x for x in byk[ci][d] if (uni == "both") or (uni == "screener picks" and x[2]) or (uni == "gap-ups 10%+" and x[3])]
                if c_: x = min(c_); tr.append((d, x[1], x[4][ex]))
            a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
            if a and b: res.append((cfg + (uni, ex), a, b, tr))
    res.sort(key=lambda z: -z[1]["t"])
    print("%d versions. Top 15 by 2024-25 t:" % len(res))
    for z in res[:15]: print("%-5s %dm vwap@%-4s %-5s %-7s %-8s %-14s %-11s" % z[0], "|", f(z[1]), "|", f(z[2]))
    pick = res[0]
    print("PRE-COMMITTED:", pick[0], "\n  2024-25", f(pick[1]), "\n  2026   ", f(pick[2]))
    print("positive in both: %d/%d; top-10 by dev profitable in 2026: %d/10" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res), sum(z[2]["avg"] > 0 for z in res[:10])))
    names = ("side", "timeframe", "VWAP from", "level", "trend", "window", "stocks", "exit")
    for i, nm in enumerate(names):
        for v_ in sorted({z[0][i] for z in res}, key=str):
            sub = [z for z in res if z[0][i] == v_]
            print("  %-9s %-14s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %3d/%d" % (nm, v_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
    for side in ("long", "short"):
        sub = [z for z in res if z[0][0] == side]; z = sub[0]
        print("best %s by 2024-25:" % side, z[0], "|", f(z[1]), "|", f(z[2]))
    json.dump({"n": len(res), "top": [[list(map(str, z[0])), z[1], z[2]] for z in res[:40]], "pick": [list(map(str, pick[0])), pick[1], pick[2], pick[3]],
               "best_long": [list(map(str, [z for z in res if z[0][0] == "long"][0][0])), [z for z in res if z[0][0] == "long"][0][3]],
               "best_short": [list(map(str, [z for z in res if z[0][0] == "short"][0][0])), [z for z in res if z[0][0] == "short"][0][3]],
               "family": {nm: {str(v_): [float(np.mean([z[1]["avg"] for z in res if z[0][i] == v_])), float(np.mean([z[2]["avg"] for z in res if z[0][i] == v_]))]
                               for v_ in {z[0][i] for z in res}} for i, nm in enumerate(names)}}, open("r12.json", "w"))
