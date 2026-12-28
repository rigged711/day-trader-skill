"""Is the bot's own strategy coded right? A second version of what a short trade does, written straight from PROTOCOL.md with plain loops, is run on every trade of all 12 versions of F1 (2018-2024) and on the final test's trades,
and compared with the real code: which stocks and minutes are allowed, whether the shares could probably be borrowed, entry, stop, exit and result after costs.

  python3 check_f1.py      after run_round4.py f1 (and replay.py --final). It prints differences, not results."""
import json, math, os, pickle
import numpy as np
import data_fetch as F, lab, market_calendar as cal, regsho

B = json.load(open(os.path.join(lab.HERE, "results", "spread.json")))["b"]; r4 = lambda v: round(float(v), 4)


def short(raw, pc, k, end, target):
    """A short opened at the start of minute k (minutes from 4:00). raw: [open, high, low, close, shares] a minute, nan without a trade. Returns why it isn't allowed, or dict(entry, stop, x: exit minute, px: exit price, size, cost)."""
    seen = [b for b in raw[:k] if not math.isnan(b[3])]; close = r4(seen[-1][3]); shares = sum(b[4] for b in seen)
    if not close >= 1.3 * pc: return "not up 30%"
    if not 1 <= close <= 20: return "not $1 to $20"
    if not shares >= 500000: return "under 500,000 shares"
    if math.isnan(raw[k - 1][3]) or math.isnan(raw[k][3]): return "no trade in the minute before, or in this one"
    entry = r4(raw[k][0]); far = min(max(max(r4(b[1]) for b in seen) / entry - 1, 0.05), 0.25); stop = entry * (1 + far); goal = entry * (1 - 2 * far); x, px = end, price(raw, end)
    for m in range(k, end):
        o, h, l, c, _ = raw[m]
        if math.isnan(c): continue
        if r4(h) >= stop: x, px = m, (stop if m == k else max(stop, r4(o))) * 1.01; break                    # the stop comes first, 1% worse
        if target and m > k and r4(l) <= goal - 0.01: x, px = m, min(goal, r4(o)); break
    usd = sum(raw[m][4] * r4(raw[m][3]) for m in range(k - 5, k) if not math.isnan(raw[m][3])); half = max(math.exp(B[0] + B[1] * math.log(close) + B[2] * math.log(max(usd, 1000)) + B[3] * (k < 330)), 0.005 / close)
    return dict(k=k, entry=entry, stop=stop, x=x, px=px, size=min(0.005 / far, 0.40), cost=2 * half + 0.03, raw=raw)


class Borrow:
    """Nasdaq's threshold lists, and each stock's daily low and the close before it."""
    def __init__(s, stocks, years):
        s.lists = pickle.load(open(regsho.PATH, "rb")); s.evenings = sorted(s.lists); s.rows = {}
        for y in years:
            T = np.load("%s/table/%d.npy" % (F.D, y)); T = T[np.isin(T["s"], sorted(stocks))]
            for d, n, l, pc in zip(T["d"].tolist(), T["s"].tolist(), T["l"].tolist(), T["pc"].tolist()): s.rows.setdefault(n, []).append((d, l, pc))
        for L in s.rows.values(): L.sort()

    def why_not(s, d, stock, k, raw, pc):
        """On the list the evening before, or down 10% yesterday or today since 9:30: then it isn't shorted."""
        if stock in (s.lists[max(e for e in s.evenings[-3000:] if e < d)] or ()): return "on the threshold list"
        before = [r for r in s.rows.get(stock, []) if r[0] < d]
        if before and before[-1][1] <= 0.9 * before[-1][2]: return "down 10% the day before"
        if any(r4(raw[m][2]) <= 0.9 * pc for m in range(330, k) if not math.isnan(raw[m][3])): return "down 10% today"


def price(raw, m, col=0):
    """The open (or high: col 1) of minute m. Without a trade it's the last close."""
    if not math.isnan(raw[m][3]): return r4(raw[m][col])
    while math.isnan(raw[m][3]): m -= 1
    return r4(raw[m][3])


def one_day(L):
    """The day's trades together: never more than the account in use, and down 2% (at each minute's worst price) everything is closed at the next minute's open."""
    L = sorted(L, key=lambda t: t["k"])
    for n, t in enumerate(L): t["size"] = min(t["size"], 1 - sum(u["size"] for u in L[:n] if u["x"] > t["k"]))
    gain = lambda t, px: t["size"] * (1 - px / t["entry"] - t["cost"])
    for m in range(720):
        now = sum(gain(t, t["px"]) if t["x"] <= m else gain(t, price(t["raw"], m, 1)) if t["k"] <= m else 0.0 for t in L)
        if now <= -0.02:
            for t in L:
                if t["x"] > m + 1: t.update(x=m + 1, px=price(t["raw"], m + 1), late=t["k"] > m)
            break
    for t in L: t["r"] = gain(t, t["px"])
    return L


def compare(name, versions):
    """versions: [(sells at 2R, last minute to get in, the real code's trades)]"""
    bad, gap, n, by = [], 0.0, 0, {}; borrow = Borrow({t["s"] for _, _, T in versions for t in T}, sorted({int(t["day"][:4]) - b for _, _, T in versions for t in T for b in (0, 1)}))
    for v, (target, last, T) in enumerate(versions):
        for t in T: by.setdefault(t["day"], {}).setdefault(v, []).append(t)
    for d in sorted(by):
        X = F.movers(d); end = 330 + cal.close_minute(d) - 5; raw = {}
        for v, T in by[d].items():
            target, last, _ = versions[v]; mine = []; T = sorted(T, key=lambda t: t["k"]); n += len(T)
            for t in T:
                s = t["s"]; raw.setdefault(s, X[s]["bars"].tolist()); pc = float(X[s]["row"]["pc"]); k = int(t["k"]); a = borrow.why_not(d, s, k, raw[s], pc) or short(raw[s], pc, k, end, target)
                if isinstance(a, str) or k % 5 or not 330 <= k < last: bad.append("%s %s %d: %s" % (d, s, k, a if isinstance(a, str) else "not at an allowed minute")); break
                mine.append(a)
            else:
                for a, t in zip(one_day(mine), T):
                    g = max(abs(a["entry"] - t["e"]), abs(a["stop"] - t["stop"]), abs(a["x"] - t["x"]), abs(a["px"] - t["px"]), abs(a["r"] - t["r"]), 9.0 * a.get("late", False)); gap = max(gap, g)
                    if g > 1e-6: bad.append("%s %s %d: %s, the real code says %s" % (d, t["s"], t["k"], [round(a[c], 6) for c in ("entry", "stop", "x", "px", "r")], [round(float(t[c]), 6) for c in ("e", "stop", "x", "px", "r")]))
    print("%s: %d trades, %d differences, largest gap %.7f" % (name, n, len(bad), gap)); [print("  " + b) for b in bad[:20]]; return bad


def main():
    V = pickle.load(open(os.path.join(lab.DATA, "f1.pkl"), "rb"))["R"]; bad = compare("all %d versions, 2018-2024" % len(V), [(v[2] == "2R", 420 if "11:00" in v[1] else 660, L) for v, L in V.items()]); p = os.path.join(lab.DATA, "replay_final.pkl")
    if os.path.exists(p) and lab.holdout_open("small caps"): bad += compare("the final test, 2025-2026", [(True, 420, pickle.load(open(p, "rb")))])
    return bad


if __name__ == "__main__": main()
