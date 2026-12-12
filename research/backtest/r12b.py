"""Round 12b: Momentum's VWAP / 9-20-50 EMA rules as a filter on the two legs that work ("neither is an entry by itself").
Long (10:30 hot-filter rule, 1-min): keep the trade only if, on the last closed 5-min bar before 10:31, the conditions hold.
Short (round 11 rule): keep only if, at 10:00, the stock is below VWAP and/or the 5-min 9 EMA is under the 20.
Only a handful of variants, so little room to fit noise. 2024-25 vs 2026."""
import json, collections
import numpy as np
exec(open("r12.py").read().split("def one_day")[0])
L = json.load(open("best_rules.json"))["long"]; S = json.load(open("best_rules2.json"))["short"]
def state(s, d, minute):
    M = json.load(open("alp/m1/%s.json" % d))
    if s not in M: return None
    A1 = ff(grid(M[s], d)); out = {}
    for vb in ("9:30", "4:00"):
        o, h, l, c, v = bars(A1, 5); tp = (h + l + c) / 3; st = (O if vb == "9:30" else 0) // 5
        live = np.arange(len(c)) >= st; pv = np.cumsum(np.where(live, np.nan_to_num(tp) * v, 0)); vv = np.cumsum(np.where(live, v, 0))
        j = minute // 5 - 1; e9, e20, e50 = ema(c, 9)[j], ema(c, 20)[j], ema(c, 50)[j]
        out[vb] = dict(above=c[j] > pv[j] / max(vv[j], 1e-9), up=e9 > e20, up3=e9 > e20 > e50, down=e9 < e20, down3=e9 < e20 < e50)
    return out
F = {"long": [("above VWAP", lambda x: x["9:30"]["above"]), ("above VWAP (from 4:00)", lambda x: x["4:00"]["above"]), ("9 over 20", lambda x: x["9:30"]["up"]),
              ("above VWAP and 9 over 20", lambda x: x["9:30"]["above"] and x["9:30"]["up"]), ("above VWAP and 9 > 20 > 50", lambda x: x["9:30"]["above"] and x["9:30"]["up3"])],
     "short": [("below VWAP", lambda x: not x["9:30"]["above"]), ("below VWAP (from 4:00)", lambda x: not x["4:00"]["above"]), ("9 under 20", lambda x: x["9:30"]["down"]),
               ("below VWAP and 9 under 20", lambda x: (not x["9:30"]["above"]) and x["9:30"]["down"])]}
out = {}
for side, T, minute in (("long", L, 390), ("short", S, 360)):
    st = [(t, state(t[1], t[0], minute)) for t in T]; st = [(t, x) for t, x in st if x]
    print("\n%s: %d trades with data" % (side.upper(), len(st)))
    def show(nm, tr):
        a = [t[2] for t in tr if t[0] < "2026"]; b = [t[2] for t in tr if t[0] >= "2026"]
        print("  %-32s 2024-25 n=%3d avg %+6.2f%%   2026 n=%3d avg %+6.2f%%" % (nm, len(a), 100 * np.mean(a) if a else 0, len(b), 100 * np.mean(b) if b else 0))
        return [len(a), float(np.mean(a)) if a else None, len(b), float(np.mean(b)) if b else None]
    out[side] = {"all": show("all trades (no filter)", [t for t, x in st])}
    for nm, fn in F[side]:
        out[side][nm] = show("keep: " + nm, [t for t, x in st if fn(x)]); show("  dropped by it", [t for t, x in st if not fn(x)])
json.dump(out, open("r12b.json", "w"))
