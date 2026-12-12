"""Round 13: Momentum's "one candle" (from his video): in an uptrend one red candle prints; the next candle breaks the red
candle's low (stops taken), then buyers step in and it closes back above that low, leaving a lower wick. The wick should
tag confluence: a past area of supply now demand, VWAP, the 9 EMA. Entry above that candle, stop at the wick's low.
Tested as rules on 1-minute Alpaca bars, 2024-2026:
  trend: 9 EMA > 20 EMA on the red candle, the candle before the red one green, the reclaim candle closes above VWAP
  reclaim candle: low under the red candle's low, close back above it, green; optionally lower wick >= half its range
  confluence (wick low within 0.5% of the level, close above it): none, VWAP, 9 EMA, VWAP or 9 EMA, pre-market high
  entry: buy-stop above the reclaim candle's high (2 bars), or the next bar's open; stop at the wick's low (1-15%)
Exits 2R, 3R, 9 EMA break, 15:55. Stocks: screener picks, gap-ups 10%+, or both; 1 trade a day (earliest).
Level 2 / Time & Sales confirmation cannot be tested. Pick on 2024-25 by t; 2026 read once."""
import json, os, glob, collections, itertools, math
import numpy as np
from multiprocessing import Pool
exec(open("r12.py").read().split("def one_day")[0])
CFG = list(itertools.product((1, 5), ("none", "VWAP", "9 EMA", "VWAP or 9 EMA", "pre-market high"), ("any wick", "wick >= half"),
                             ("break of its high", "next open"), ("to 11:00", "to 15:00")))
def one_day(fpath):
    d = os.path.basename(fpath)[:-5]; M = json.load(open(fpath)); rows = []
    for s, b in M.items():
        if (s, d) not in pc_op: continue
        pc, op = pc_op[(s, d)]
        inpick = (s, d) in picks; ingap = 1 <= pc < 20 and op >= 1.1 * pc
        if not (inpick or ingap): continue
        A1 = ff(grid(b, d))
        if np.isnan(A1[O, 0]) or np.isnan(A1[685, 3]): continue
        pmh = np.nanmax(A1[:O, 1]) if np.any(~np.isnan(A1[:O, 1])) else np.nan
        cache = {}
        for ci, (tf, conf, wk, ent, win) in enumerate(CFG):
            if tf not in cache:
                o, h, l, c, v = bars(A1, tf); tp = (h + l + c) / 3; live = np.arange(len(c)) >= O // tf
                pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0))
                with np.errstate(all="ignore"): vw = np.where(vv > 0, pv / vv, np.nan)
                e9, e20 = ema(c, 9), ema(c, 20)
                with np.errstate(all="ignore"):
                    base = np.zeros(len(c), bool)
                    base[2:] = ((c[1:-1] < o[1:-1]) & (c[:-2] > o[:-2]) & (e9[1:-1] > e20[1:-1])            # red after green, 9 > 20
                                & (l[2:] < l[1:-1]) & (c[2:] > l[1:-1]) & (c[2:] > o[2:]) & (c[2:] > vw[2:]))  # break the low, reclaim, green, above VWAP
                    rng = h - l; wick = np.where(rng > 0, (np.minimum(o, c) - l) / rng, 0)
                cache[tf] = (o, h, l, c, vw, e9, base, wick)
            o, h, l, c, vw, e9, base, wick = cache[tf]
            m = base.copy()
            if wk == "wick >= half": m &= wick >= 0.5
            with np.errstate(all="ignore"):
                if conf == "VWAP": m &= l <= vw * 1.005
                elif conf == "9 EMA": m &= (l <= e9 * 1.005) & (c > e9)
                elif conf == "VWAP or 9 EMA": m &= (l <= vw * 1.005) | ((l <= e9 * 1.005) & (c > e9))
                elif conf == "pre-market high":
                    if np.isnan(pmh): continue
                    m &= (l <= pmh * 1.005) & (c > pmh)
            ends = np.arange(len(c)) * tf + tf - 1
            m &= (ends >= O + 2) & (ends < (420 if win == "to 11:00" else 660))
            for j in np.where(m)[0]:
                k0 = ends[j] + 1
                if ent == "next open": k = k0; e = A1[k, 0]
                else:
                    seg = A1[k0:min(k0 + 2 * tf, 684)]; hit = seg[:, 1] > h[j]
                    if not hit.any(): continue
                    k = k0 + int(np.argmax(hit)); e = max(h[j], A1[k, 0])
                if not (e > 0): continue
                stop = min(max(l[j], e * 0.85), e * 0.99)
                rows.append((d, s, inpick, ingap, ci, int(k), trade(A1, 1, k, e, stop, tf, e9, c)))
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
    with Pool(4) as P: allrows = [r for rs in P.imap(one_day, sorted(glob.glob("alp/m1/*.json")), chunksize=4) for r in rs]
    byk = collections.defaultdict(lambda: collections.defaultdict(list))
    for d, s, ip, ig, ci, k, R in allrows: byk[ci][d].append((k, s, ip, ig, R))
    res = []
    for ci, cfg in enumerate(CFG):
        for uni, ex in itertools.product(("screener picks", "gap-ups 10%+", "both"), EXITS):
            tr = []
            for d in sorted(byk[ci]):
                c_ = [x for x in byk[ci][d] if uni == "both" or (uni == "screener picks" and x[2]) or (uni == "gap-ups 10%+" and x[3])]
                if c_: x = min(c_, key=lambda x: x[0]); tr.append((d, x[1], x[4][ex]))
            a = stt([t for t in tr if t[0] < "2026"]); b = stt([t for t in tr if t[0] >= "2026"])
            if a and b: res.append((cfg + (uni, ex), a, b, tr))
    res.sort(key=lambda z: -z[1]["t"])
    print("%d versions. Top 15 by 2024-25 t:" % len(res))
    for z in res[:15]: print("%dm %-16s %-12s %-18s %-8s %-14s %-11s" % z[0], "|", f(z[1]), "|", f(z[2]))
    pick = res[0]
    print("PRE-COMMITTED:", pick[0], "\n  2024-25", f(pick[1]), "\n  2026   ", f(pick[2]))
    print("positive in both: %d/%d; top-10 by dev profitable in 2026: %d/10" % (sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in res), len(res), sum(z[2]["avg"] > 0 for z in res[:10])))
    for i, nm in enumerate(("timeframe", "confluence", "wick", "entry", "window", "stocks", "exit")):
        for v_ in sorted({z[0][i] for z in res}, key=str):
            sub = [z for z in res if z[0][i] == v_]
            print("  %-10s %-18s 2024-25 %+6.2f%%  2026 %+6.2f%%  both>0 %3d/%d" % (nm, v_, 100 * np.mean([z[1]["avg"] for z in sub]), 100 * np.mean([z[2]["avg"] for z in sub]), sum(z[1]["avg"] > 0 and z[2]["avg"] > 0 for z in sub), len(sub)))
    json.dump({"n": len(res), "top": [[list(map(str, z[0])), z[1], z[2]] for z in res[:40]], "pick": [list(map(str, pick[0])), pick[1], pick[2], pick[3]]}, open("r13.json", "w"))
