"""Round 36: the A+ setup with the VWAP rule in other windows: pre-market 7:00-9:30, the open 9:30-10:30, and 10:30-11:30.
Same features as r34. Costs 0.5% a side pre-market, 0.3% after. Writes r36.pkl.
before the buy:
  gap: entry / prior close; price: raw entry price; dvol: dollar volume since 4:00 up to the flush;
  mins: minutes after 9:30; risk: stop distance %; depth: flush low under the high of the last 15 candles (%);
  pblen: candles since that high; run: entry / 9:30 open; trend5: 5-minute 9 EMA > 20 EMA; vw: entry / VWAP;
  pmh: entry / pre-market high; nth: setup number on that stock; rvol: volume of the 10 candles before the flush
  vs the 10 before those.
Exit 1.5R (also 1R, 2R), costs 0.3% a side. Writes r34.pkl."""
import json, os, glob, pickle, itertools, warnings
import numpy as np
warnings.simplefilter("ignore")
exec(open("r33.py").read().split("TG = ")[0])
T = []
for d in days:
    M = {}
    for dr in DIRS:
        f = "%s/%s.json" % (dr, d)
        if os.path.exists(f):
            for s, b in json.load(open(f)).items(): M.setdefault(s, b)
    for s, b in M.items():
        pc, rpc = PC.get((s, d)), RAWPC.get((s, d))
        if not pc or not rpc or not (1 <= rpc < 20): continue
        A = ff(grid(b, d)); h = A[:, 1]
        if not np.nanmax(h[O - 150:O + 120]) >= 1.3 * pc: continue
        o, l, c, v = A[:, 0], A[:, 2], A[:, 3], np.nan_to_num(A[:, 4])
        e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50); cv = np.cumsum(v)
        tp = np.nan_to_num((h + l + c) / 3); vw = np.cumsum(tp * v) / np.maximum(cv, 1); dv = np.cumsum(tp * v)
        hn = np.nan_to_num(h, nan=0.0)
        c5 = c[4::5]; e9_5, e20_5 = ema(c5, 9), ema(c5, 20)
        prevmin = np.array([np.nanmin(l[max(j - 11, 0):max(j - 1, 1)]) if j > 11 else np.nan for j in range(len(c))])
        with np.errstate(invalid="ignore"):
            ok = (l < np.roll(l, 1)) & (l < e9) & (l > prevmin) & (cv >= 5e5) & np.roll((e9 > e20) & (e20 > e50) & (c > e9), 1)
        ok[:61] = False
        for win, (t0, t1) in (("pre", (O - 150, O)), ("open", (O, O + 60)), ("late", (O + 60, O + 120))):
          for i, (j, k, e, st) in enumerate(seq(A, pc, ok, lambda j: max(l[j - 1], e9[j]) + 0.01, lambda j: l[j] - 0.01, t0, t1, 3, 1.3, c)):
            risk = (e - st) / e; hi = hn[j - 15:j].max(); ph = int(j - 15 + np.argmax(hn[j - 15:j]))
            b5 = (j - 4) // 5 - 1                                  # last 5-min bar fully closed before the flush
            row = dict(win=win, d=d, sym=s, i=i, k=k, gap=float(e / pc), price=float(e * rpc / pc), dvol=float(dv[j - 1] * rpc / pc),
                       mins=k - O, risk=float(risk), depth=float(1 - l[j] / hi), pblen=j - ph, run=float(e / o[O]) if not np.isnan(o[O]) else np.nan,
                       trend5=bool(e9_5[b5] > e20_5[b5]), vw=float(e / vw[k - 1]), pmh=float(e / max(hn[O - 330:O].max(), 1e-9)),
                       rvol=float(v[j - 10:j].sum() / max(v[j - 20:j - 10].sum(), 1)))
            for tg in (1.0, 1.5, 2.0): row["R%.1f" % tg] = (exit_at(A, k, e, st, tg) - (0.01 if k < O else 0.006)) / risk
            T.append(row)
pickle.dump(T, open("r36.pkl", "wb")); print("trades", len(T))
