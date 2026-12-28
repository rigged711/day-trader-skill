"""What each of his rules was worth on past flush candles, one rule at a time: python3 his_rules.py  (needs run_round3.py k1 first)
The same rule on the three days whose trades he shows on video, candle by candle: python3 his_rules.py days  (downloads their trades, needs ALPACA_HDR)
Every candle counts as one trade with K1's costs, so this describes the past. It picks nothing: 18 comparisons will always show a few that look good by luck."""
import json, os, pickle, sys
import numpy as np
import coach as C, data_fetch as F, flush as FL, lab, run_round3 as R

TAPE = ("green", "faster"); N = {x: i for i, x in enumerate(tuple(C.NAMES) + R.EXTRA + TAPE)}


def tape(G):
    """What the tape showed between the minute's low and the signal, for each candle: the share of the volume that traded on upticks (his "walls of green"), and how many times faster the trades came than before the low. NaN when there is nothing to compare."""
    out = np.full((len(G), 2), np.nan, np.float32); day = None
    for n, g in enumerate(G):
        if g["day"] != day: day = g["day"]; P = pickle.load(open("%s/prints/%s.pkl" % (lab.DATA, day), "rb"))
        ms, px, sz = P[(g["s"], g["j"])]; i = int(np.nonzero((ms == g["ms"]) & (np.abs(px - g["trig"]) < 1e-9))[0][0]); a = int(np.argmin(px[:i + 1]))
        if a == i: continue
        up, side = [], -1                                      # a trade at the same price as the last one counts like the last one; the low itself was a downtick
        for d in np.diff(px[a:i + 1]): side = 1 if d > 0 else -1 if d < 0 else side; up.append(side > 0)
        v = sz[a + 1:i + 1]; out[n, 0] = v[np.array(up)].sum() / max(v.sum(), 1)
        if a >= 3: out[n, 1] = ((i - a) / max(ms[i] - ms[a], 100)) / (a / max(ms[a] - ms[0], 100))
    return out


RULES = (("before the open (8:16 to 9:29)", "minute", lambda v: v < 330), ("9:30 to 9:59", "minute", lambda v: v >= 330), ("the day's leader (most dollars traded)", "leader", lambda v: v > 0), ("something under it (VWAP or a broken old high)", "support", lambda v: v > 0),
         ("not more than 10% over VWAP", "vs_vwap", lambda v: v <= 0.10), ("under 20 million shares", "shares", lambda v: v < np.log10(20e6)), ("room to run: 5%+ to the next old high", "room", lambda v: v >= 0.05), ("up 100%+ on the day", "up", lambda v: v >= np.log(2)),
         ("$2 to $10", "price", lambda v: (v >= np.log(2)) & (v <= np.log(10))), ("less volume on the pullback than on the way up", "pullback_volume", lambda v: v < 0.7), ("first flush of the day in that stock", "tries", lambda v: v < 1), ("clean candles (small upper wicks)", "upper5", lambda v: v < np.nanmedian(v)),
         ("yesterday's gainers held up well", "yesterday_held", lambda v: v > np.nanmedian(v)), ("new high of the day in the last 10 minutes", "since_high", lambda v: v <= 10), ("company hasn't sold new shares in a year", "offers365", lambda v: v < 1), ("no reverse split in a year", "merged", lambda v: v < 0.1),
         ("green prints: more buying off the low than usual", "green", lambda v: v > np.nanmedian(v)), ("the tape speeds up off the low", "faster", lambda v: v > np.nanmedian(v)))


def rules(X):
    """[(his rule in plain words, the candles that follow it, those that don't)]. Candles where the fact isn't known are in neither."""
    out = []
    for name, fact, ok in RULES: v = X[:, N[fact]]; known = ~np.isnan(v); m = known & (ok(v) if known.any() else known); out.append((name, m, known & ~m))
    return out


def table(G, x="2R", T=None):
    X = np.hstack([np.stack([g["X"] for g in G]), np.full((len(G), len(TAPE)), np.nan) if T is None else T]); r = 100 * np.array([g["out"][x]["r"] for g in G]); day = np.array([g["day"] for g in G]); out = []
    def row(name, m):
        a = r[m]; n = len(a)
        if n < 30: return (name, n, np.nan, np.nan, np.nan, np.nan)
        d = {}
        for q, v in zip(day[m], a): d.setdefault(q, []).append(v)
        s = np.array([np.sum(v) - len(v) * a.mean() for v in d.values()]); return (name, n, 100 * (a > 0).mean(), a.mean(), 1.96 * np.sqrt((s ** 2).sum()) / n, np.median(a))          # trades of one day move together, so the error counts days
    out.append(row("every flush candle", np.ones(len(r), bool))); M = rules(X)
    for name, m, no in M: out += [row(name, m), row("   the rest", no)]
    best = np.sum([m for _, m, _ in M[2:]], 0); out += [row("follows %d+ of the %d rules (time aside)" % (k, len(M) - 2), best >= k) for k in (8, 10, 12)]; return out


def costs(G, x="2R"):
    """Where the money goes: (average at perfect prices, its 95% range, average after costs, how far the stop is) in %. Perfect means bought exactly at the signal and sold exactly at the stop or target, which nobody gets."""
    a = 100 * np.array([FL.result(g, g["out"][x]["sold"], 0) for g in G]); b = 100 * np.array([g["out"][x]["r"] for g in G]); d = {}
    for g, v in zip(G, a): d.setdefault(g["day"], []).append(v - a.mean())
    return a.mean(), 1.96 * float(np.sqrt(sum(sum(v) ** 2 for v in d.values()))) / len(a), b.mean(), 100 * np.mean([g["dist"] for g in G])


def main():
    G = pickle.load(open(os.path.join(lab.DATA, "k1_signals.pkl"), "rb"))["G"]; T = tape(G)
    for x, name in (("2R", "sell at 2R"), ("pieces", "sell in pieces")):
        for who, L in (("every flush candle", G), ("only the leader, with support", [g for g in G if g["leader"] and g["support"]])):
            p, e, a, s = costs(L, x); print("%-15s %-30s %6d trades: at perfect prices %+.2f%% (+/- %.2f%%), costs %.2f%%, after costs %+.2f%%. The stop is %.2f%% away, so costs eat %.0f%% of the risk" % (name, who, len(L), p, e, p - a, a, s, 100 * (p - a) / s))
    for x in ("2R", "pieces"):
        print("\n%s: %d flush candles bought back, %s to %s. Result = %% of the money put in, after costs, +/- = 95%% range\n%-52s %7s %6s %9s %7s %8s" % (dict(zip(("2R", "pieces"), ("SELL AT 2R", "SELL IN PIECES")))[x], len(G), G[0]["day"], G[-1]["day"], "", "trades", "win %", "average", "+/-", "middle"))
        for n, k, w, a, e, m in table(G, x, T): print("%-52s %7d %6.0f %+8.2f%% %6.2f%% %+7.2f%%" % (n, k, w, a, e, m))


def days():
    """December 9 to 11, 2026. He shows these days, so they helped to understand the rule and were left out of every test."""
    import replay as RP
    R.W["b"] = json.load(open(C.SPREAD))["b"]; slip = pickle.load(open(os.path.join(lab.DATA, "k1_signals.pkl"), "rb"))["slip"]; clock = lambda t: "%d:%02d" % divmod(int(t) + 240, 60); G = []
    for d in sorted(RP.SKIP):
        day = FL.Day(d, F.movers(d)); R.W.setdefault("new", {})[d] = day
        for i, j, _, _ in sorted(day.candles(), key=lambda c: c[1]):
            g = FL.play(day, i, j, F.prints(day.names[i], d, j, j, d), slip, float(R.half(day, [i], [j])[0]))
            if g: a = g["out"]["2R"]; G.append(g); print("%s %-5s %5s  bought %.2f, stop %.2f (%.1f%% away): %-6s at %5s, %+.1f%%, sold in pieces %+.1f%%" % (d, g["s"], clock(g["t"]), g["e"], g["stop"], 100 * g["dist"], a["sold"][-1][2], clock(a["x"]), 100 * a["r"], 100 * g["out"]["pieces"]["r"]))
    r, p, z = (100 * np.array(v) for v in ([g["out"]["2R"]["r"] for g in G], [g["out"]["pieces"]["r"] for g in G], [FL.result(g, g["out"]["2R"]["sold"], 0) for g in G]))
    print("\n%d flush candles bought back, %d reached twice the risk. Average %+.1f%% of the money put in, %+.1f%% sold in pieces, %+.1f%% at perfect prices" % (len(G), sum(g["out"]["2R"]["sold"][-1][2] == "target" for g in G), r.mean(), p.mean(), z.mean()))


if __name__ == "__main__": days() if sys.argv[1:] == ["days"] else main()
