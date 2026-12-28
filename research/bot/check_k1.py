"""Is K1's code right? A second version of its rules, written straight from PROTOCOL.md with plain loops, is run on 1,000 random flush candles and compared with the real one (flush.py): entry, stop and result, for both ways to sell.

  python3 check_k1.py      after run_round3.py k1. It prints differences, not results."""
import math, os, pickle, random
import data_fetch as F, lab

EPS = 1e-6


def candles(raw, end=720):
    """[open, high, low, close] for each minute from 4:00. A minute without a trade is flat at the last close."""
    out, last = [], None
    for b in raw[:end]:
        if not math.isnan(b[3]): last = round(float(b[3]), 4); out.append([round(float(v), 4) for v in b[:4]])
        else: out.append([last] * 4 if last is not None else None)
    return out


def ema(M, upto, n=9):
    e = None
    for b in M[:upto + 1]:
        if b: e = b[3] if e is None else e + (b[3] - e) * 2 / (n + 1)
    return e


def trade(M, prints, j, how, slip, half):
    """One flush candle in minute j. prints: [(milliseconds, price)]. Returns (entry, stop, result) or None."""
    line = max(M[j - 1][2], ema(M, j - 1)); under = min(M[j - 1][2], ema(M, j - 1)); low, dipped, n = float("inf"), False, None
    for a, (t, p) in enumerate(prints):
        low = min(low, p)
        if dipped and p >= line + 0.01 - EPS: n = a; break
        dipped = dipped or p < under - EPS
    if n is None: return None
    t0 = prints[n][0]; buy = max(p for t, p in prints[n:] if t <= t0 + 1000); stop = first = low - 0.01; R = buy - stop; got, left = 0.0, 1.0
    if not 0 < R / buy <= 0.10: return None
    goals = [(1.0, buy + 2 * R)] if how == "2R" else [(0.5, buy + R), (0.5, buy + 3 * R)]
    done = lambda: (buy, first, got / buy - 1)
    for a in range(n + 1, len(prints)):                       # the rest of the minute, trade by trade
        t, p = prints[a]
        if p <= stop + EPS: got += left * min(q for u, q in prints[a:] if u <= t + 1000); return done()
        while t > t0 + 1000 and goals and p >= goals[0][1] + 0.01 - EPS:
            part, price = goals.pop(0); got += part * price; left -= part; stop = buy
        if not goals: return done()
    for o, h, l, c in M[j + 1:420]:                           # then minute by minute until 11:00, the stop first
        if l <= stop + EPS: got += left * min(stop, o) * (1 - slip); return done()
        if h >= goals[0][1] + 0.01 - EPS:
            part, price = goals.pop(0); got += part * max(price, o); left -= part
            if not goals: return done()
            stop = buy
            if l <= stop + EPS: got += left * stop * (1 - slip); return done()          # both in one candle: the worse order counts
    got += left * M[420][0] * (1 - half); return done()


def main(n=1000):
    Z = pickle.load(open(os.path.join(lab.DATA, "k1_signals.pkl"), "rb")); G, slip = Z["G"], Z["slip"]; random.seed(7); pick = sorted(random.sample(G, min(n, len(G))), key=lambda g: g["day"]); day, bad, gap = None, [], 0.0
    for g in pick:
        if g["day"] != day: day = g["day"]; X = F.movers(day); P = pickle.load(open("%s/prints/%s.pkl" % (lab.DATA, day), "rb"))
        M = candles(X[g["s"]]["bars"]); ms, px, _ = P[(g["s"], g["j"])]
        for how in ("2R", "pieces"):
            part = g["out"][how]["sold"][-1]; half = 1 - part[1] / part[3] if part[2] == "time" else 0.0; t = trade(M, list(zip(ms.tolist(), px.tolist())), g["j"], how, slip, half)
            d = max(abs(t[0] - g["e"]), abs(t[1] - g["stop"]), abs(t[2] - g["out"][how]["r"])) if t else float("inf"); gap = max(gap, d)
            if d > 1e-6: bad.append("%s %s %s %s: %s, the real code says %s" % (g["day"], g["s"], g["j"], how, t, (g["e"], g["stop"], g["out"][how]["r"])))
    print("%d random flush candles from %s to %s, two ways to sell: %d differences, largest gap %.7f" % (len(pick), pick[0]["day"], pick[-1]["day"], len(bad), gap)); [print("  " + b) for b in bad[:20]]; return bad


if __name__ == "__main__": main()
