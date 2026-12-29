"""Off-exchange trades that are reported late put old prices into the candles from 8:00 to 8:15. That made K6 look brilliant. This file shows it, and replays a waiting bid on trades made on exchanges only (rule 7).
Read only, needs ALPACA_HDR.

  python3 late_reports.py minutes                        how many off-exchange reports are far from the exchange prices, minute by minute
  python3 late_reports.py fills k6 "2.5 1.0 top 2%"      was the bid really hit on an exchange? 60 trades from each part of the day (needs run_round3.py k6)
  python3 late_reports.py real k6                        rule 7 for the version with the best Sharpe
  python3 late_reports.py slow m5                        rule 7 for the walk-forward trades too, and both again with orders that arrive 2, 5 and 10 seconds late"""
import collections, datetime, os, pickle, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import data_fetch as F, flush as FL, lab, run_round3 as R

PARTS = (("8:00 to 8:15", 240, 256), ("8:16 to 9:29", 256, 330), ("9:30 on", 330, 720)); HOLD = 10


def tape(s, d, j0, j1, pages=8, asof=None):
    """Every trade from minute j0 to j1 (from 4:00, both included) that counts for the high and low: rows of (seconds from j0, price, shares, 1 if it was made on an exchange)."""
    t0 = datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(4, 0), F.ET).astimezone(datetime.timezone.utc) + datetime.timedelta(minutes=j0); t1 = t0 + datetime.timedelta(minutes=j1 - j0 + 1); m0 = t0.hour * 60 + t0.minute; out, tok = [], None
    for _ in range(pages):
        p = dict(start=t0.strftime("%Y-%m-%dT%H:%M:%SZ"), end=t1.strftime("%Y-%m-%dT%H:%M:%SZ"), limit=10000, feed="sip", asof=asof or d[:4] + "-07-01")
        if tok: p["page_token"] = tok
        r = F.get("/v2/stocks/%s/trades" % s, **p); tok = r.get("next_page_token")
        out += [((int(a["t"][11:13]) * 60 + int(a["t"][14:16]) - m0) * 60 + float(a["t"][17:-1]), a["p"], a["s"], a["x"] != "D") for a in r.get("trades") or [] if not FL.SKIP.intersection(a.get("c") or ())]
        if not tok: break
    a = np.array(out, float).reshape(-1, 4); return a[np.argsort(a[:, 0], kind="stable")]


def far_off(a, tol=0.01):
    """For each off-exchange report: (its minute, is it more than 1% outside the exchange prices of the last minute and the next 10 seconds?)."""
    ex = a[a[:, 3] == 1]; out = []
    for t, p in a[a[:, 3] == 0][:, :2]:
        w = ex[np.searchsorted(ex[:, 0], t - 60):np.searchsorted(ex[:, 0], t + 10, "right"), 1]
        if len(w) >= 3: out.append((int(t // 60), bool(p < w.min() * (1 - tol) or p > w.max() * (1 + tol))))
    return out


def minutes(n=70, j0=225):
    T = pickle.load(open(lab.DATA + "/k6.pkl", "rb"))["R"][("2.5", "1.0", "profit")]; keys = sorted({(t["s"], t["day"]) for t in T if t["k"] >= 256}); keys = [keys[i] for i in np.random.default_rng(5).permutation(len(keys))[:n]]; c, far = np.zeros(60), np.zeros(60)
    with ThreadPoolExecutor(6) as P:
        for x in P.map(lambda k: far_off(tape(*k, j0, j0 + 59)), keys):
            for m, f in x: c[m] += 1; far[m] += f
    print("off-exchange reports more than 1%% away from every exchange price of the minute before, %d stock-days" % len(keys))
    for m in np.nonzero(c)[0]: print("%d:%02d  %6d reports  %5.1f%% far off" % (4 + (j0 + m) // 60, (j0 + m) % 60, c[m], 100 * far[m] / c[m]))


def trades_of(kind, version=None):
    Q = pickle.load(open("%s/%s.pkl" % (lab.DATA, kind), "rb"))["R"]; dev = [d for d in R.sessions() if d >= str(R.FIRST)]
    v = next(v for v in Q if " ".join(map(str, v)) == version) if version else max(Q, key=lambda v: lab.metrics(lab.compound(Q[v]), dev)["sharpe"]); return v, Q[v], dev


def tapes(kind, T, span):
    """The trades of each strategy trade's minutes, kept on disk so that a second run is free."""
    p = "%s/%s_tapes.pkl" % (lab.DATA, kind); have = pickle.load(open(p, "rb")) if os.path.exists(p) else {}; key = lambda t: (t["s"], t["day"], t["k"], span(t)); want = [k for k in dict.fromkeys(map(key, T)) if k not in have]
    with ThreadPoolExecutor(6) as P:
        for k, a in zip(want, P.map(lambda k: tape(*k), want)): have[k] = a
    pickle.dump(have, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); return lambda t: have[key(t)]


def fills(kind, version=None, n=60):
    v, T, _ = trades_of(kind, version); rng = np.random.default_rng(1); print("%s, %s: %d trades" % (kind.upper(), " ".join(map(str, v)), len(T)))
    for name, a, b in PARTS:
        x = [t for t in T if a <= t["k"] < b]; pick = [x[i] for i in rng.permutation(len(x))[:int(n)]]; get = tapes(kind, pick, lambda t: t["k"]); c = collections.Counter()
        for t in pick: z = get(t); u = z[z[:, 1] <= t["e"] - 0.01 + FL.EPS]; c["really traded under the bid on an exchange" if u[:, 3].any() else "only off-exchange reports under the bid" if len(u) else "no trade under the bid"] += 1
        print("  %-13s %4d trades, %2d checked:" % (name, len(x), len(pick)), dict(c))


def replay_bid(t, a, wait=0):
    """One waiting bid on exchange trades only. a: tape from the minute of the buy on. Returns the trade as it would have gone, or None if the bid was never hit. The sell order is in place 1 second after the buy.
    wait: seconds until the bid is in the market. Trades before that can't fill it."""
    z = a[a[:, 3] == 1]; e, stop, target = t["e"], t["stop"], round(t["e"] * (1 + t["up"]), 2); hit = np.nonzero((z[:, 0] >= wait) & (z[:, 0] < 60) & (z[:, 1] <= e - 0.01 + FL.EPS))[0]
    if not len(hit): return None
    s, p = z[hit[0]:, 0], z[hit[0]:, 1]; end = np.searchsorted(s, 60 * HOLD); down, up = np.nonzero(p[:end] <= stop + FL.EPS)[0], np.nonzero((p[:end] >= target + 0.01 - FL.EPS) & (s[:end] >= s[0] + 1))[0]
    if len(down) and not (len(up) and up[0] < down[0]): w = p[(s >= s[down[0]]) & (s <= s[down[0]] + 1)]; px, why, at = float(w.min()), "stop", s[down[0]]
    elif len(up): px, why, at = target, "target", s[up[0]]
    elif end < len(p): w = p[end:][s[end:] <= max(60 * HOLD + 1, s[end])]; px, why, at = float(w.min()), "time", s[end]
    else: px, why, at = float(min(t["px"], p[-1])), "time", s[-1]
    return dict(t, px=px, why=why, x=t["k"] + int(at // 60), r=t["w"] * (px / e - 1), shares_under=float(z[(z[:, 0] < 60) & (z[:, 1] <= e - 0.01 + FL.EPS), 2].sum()))


def real(kind, version=None):
    v, T, dev = trades_of(kind, version); get = tapes(kind, T, lambda t: max(t["x"], t["k"] + HOLD)); N = [replay_bid(t, get(t)) for t in T]; gone = sum(x is None for x in N); N = [x for x in N if x]
    a, b = lab.metrics(lab.compound(T), dev), lab.metrics(lab.compound(N), dev); print("REAL FILLS, %s, %s: %d of %d bids were never hit on an exchange" % (kind.upper(), " ".join(map(str, v)), gone, len(T))); print(lab.line("as tested", a)); print(lab.line("on real exchange trades", b))
    why = {w: sum(x["why"] == w for x in N) for w in ("target", "stop", "time")}; print("ends:", why, " shares traded under the bid in that minute, middle: %d" % np.median([x["shares_under"] for x in N])); print("7. real fills, PF >= 1.10              PF %.2f            %s" % (b["pf"], "PASS" if b["pf"] >= 1.10 else "FAIL"))
    pickle.dump(N, open("%s/%s_real.pkl" % (lab.DATA, kind), "wb"))


def slow(kind):
    v, T, dev = trades_of(kind); wf = pickle.load(open("%s/%s.pkl" % (lab.DATA, kind), "rb"))["wf"]
    for name, L, days in (("walk-forward 2019-2024", wf, [d for d in dev if d >= "2019"]), (" ".join(map(str, v)), T, dev)):
        get = tapes(kind, L, lambda t: max(t["x"], t["k"] + HOLD)); print("%s, %s\n%s" % (kind.upper(), name, lab.line("as tested", lab.metrics(lab.compound(L), days))))
        for w in (0, 2, 5, 10): N = [x for x in (replay_bid(t, get(t), w) for t in L) if x]; print(lab.line("on real trades, %d seconds late" % w if w else "on real exchange trades", lab.metrics(lab.compound(N), days)))


if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
