"""Freezes one round 3 idea for the paper account. The coach learns from 2016-2024 only, and the pass marks come from the backtest, both before the first paper trade.

  python3 freeze.py k4 "top 2%" none                        the idea, then the version exactly as run_round3.py prints it
  python3 freeze.py f1 "top 2%" "until 15:00" none          the same for round 4
  python3 freeze.py m4 risk "from 8:20" "top 2%"            round 7, the shorts   -> paper_signs.json and so on
  python3 freeze.py m5 2.5 1.0 "top 2%"                     round 7, the bids     -> paper_bids.json and so on (needs run_round7.py tape first)

Writes paper_small.json (the rule), paper_small_coach.npz (the model, if the idea has one) and paper_small_limits.json (the pass marks)."""
import json, os, pickle, sys, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, flush as FL, lab, limits, resting as RS, run_round3 as R, run_round4 as R4, run_round7 as Z

HERE = os.path.dirname(os.path.abspath(__file__)); GRIDS = dict(k1=FL.GRID, k2=[(r, x) for r in ("profit", "top 2%") for x in ("2R", "pieces")], k3=C.GRID, k4=C.GRID, k5=RS.GRID, k6=[(z, b, r) for z in RS.DEPTHS for b in RS.BACKS for r in ("profit", "top 2%")],
                                                                                                f1=[("top %d%%" % n, l, x) for n, l, x in R4.GRID], m4=Z.GRID4, m5=Z.GRID5); NEW = dict(m4="signs", m5="bids")            # round 7's ideas have accounts of their own
PICK = {"profit": "every moment it expects to make money after costs", "top 2%": "only its best 2% of moments"}
OUT = {"2R": "sells at twice the risk", "pieces": "sells half at 1 times the risk and the rest at 3 times", "none": "holds until 15:55 New York time"}


def text(kind, v):
    """What the rule does, in plain words, for the dashboard and the log."""
    who = "Small caps up 30% or more today, $1 to $20, with 500,000+ shares traded."; tail = " It risks at most 0.5% of the account a trade and is flat by 15:55."
    if kind == "m4": return who + " Every fifth minute from %s to 10:55 New York time a model that also reads 31 signs from Momentum's articles scores each of them%s and bets on a fall (a short) at only its best %s of moments, with the stop at the day's high. It takes profit at twice the risk. Stocks that probably can't be borrowed are left out." % (
        v[1][5:], " in units of risk" if v[0] == "risk" else "", v[2][4:]) + tail
    if kind == "m5": return who + " From 8:16 to 14:59 a model that also reads 31 signs from Momentum's articles decides, minute by minute, which buy orders wait %s average candles under the last price: only its best %s. If a flush hits one, it sells %s, stops out as far below, and gives up after 10 minutes. A buy only counts when the exchange tape shows it was filled." % (
        v[0], v[2][4:], "halfway back up" if v[1] == "0.5" else "at the price before the flush") + tail
    if kind == "k1": return who + " Between 8:16 and 9:59 it buys the flush candle as soon as it's bought back over the last low and the 9 EMA%s%s, with the stop under that candle, and %s." % (", with VWAP or an old high under it" if v[0] != "any" else "", ", in the day's leader only" if v[1] != "all" else "", OUT[v[2]]) + tail
    if kind == "k2": return who + " Between 8:16 and 9:59 a model scores every flush candle that gets bought back and buys %s, with the stop under that candle. It %s." % (PICK[v[0]], OUT[v[1]]) + tail
    if kind == "k3": return who + " Between 8:16 and 10:59 a model scores every minute and buys %s, with the stop under the last 5 candles. It %s." % (PICK[v[0]], OUT[v[1]] if v[1] == "none" else "sells at twice the risk or at 11:30") + tail
    if kind == "k4": return who + " Between 9:30 and 14:59 a model scores every fifth minute and bets on a fall (a short) at %s, with the stop at the day's high. It %s." % (PICK[v[0]], "takes profit at twice the risk" if v[1] == "2R" else "closes at 15:55 New York time") + tail
    if kind == "f1": return who + " Every fifth minute from 9:30 to %s New York time a model scores each of them and bets on a fall (a short) at only its best %s of moments, with the stop at the day's high. It %s. Stocks that probably can't be borrowed are left out." % (
        "10:55" if v[1] == "until 11:00" else "14:55", v[0][4:], "takes profit at twice the risk" if v[2] == "2R" else "buys back at 15:55") + tail
    if kind == "k6": return who + " From 8:16 to 14:59 a model decides, minute by minute, which buy orders wait %.1f average candles under the last price: %s. If a flush hits one, it sells %s, stops out as far below, and gives up after 10 minutes." % (v[0], "every one it expects to make money" if v[2] == "profit" else "only its best 2%", "halfway back up" if v[1] == 0.5 else "at the price before the flush") + tail
    return who + " From 8:16 to 14:59 a buy order waits %.1f average candles under the last price%s. If a flush hits it, it sells %s, stops out as far below, and gives up after 10 minutes." % (v[0], ", only in an uptrend over VWAP" if v[1] == "trend" else "", "halfway back up" if v[2] == 0.5 else "at the price before the flush") + tail


def lessons(kind, x):
    """(facts, results, year) of every past moment the coach learns from."""
    if kind == "k2": G = pickle.load(open(os.path.join(lab.DATA, "k2_signals.pkl"), "rb"))["G"]; return np.stack([g["X"] for g in G]), np.array([g["out"][x]["r"] for g in G]), np.array([int(g["day"][:4]) for g in G]), np.ones(len(G), bool)
    if kind == "k6":
        with Pool(R.CPUS, R.init) as P: L = [m for m in P.imap(R.bids_out, R.sessions(), chunksize=8) if m]
        z, b = x; y = np.concatenate([m["r %s %s" % (z, b)] for m in L]); X = np.concatenate([np.concatenate([m["X"], m["depth %s" % z][:, None]], 1) for m in L]); year = np.array([int(d[:4]) for m in L for d in m["d"]]); k = np.isfinite(X[:, -1]); return X[k], y[k], year[k], np.isfinite(y[k])
    with Pool(R.CPUS, R.init) as P: L = [m for m in P.imap(R.moments, [(kind, d) for d in R.sessions()], chunksize=8) if m]
    t = np.concatenate([m["t"] for m in L]); return np.concatenate([m["X"] for m in L]), np.concatenate([m["r " + x] for m in L]), np.array([int(d[:4]) for m in L for d in m["d"]]), (t % 3 == 0) if kind == "k3" else np.ones(len(t), bool)


def coach(kind, rule, x):
    """The model trained on everything up to 2024, and the score a moment needs: like the backtest, measured on 2024 by a model that hadn't seen it."""
    X, y, year, use = lessons(kind, x); leaf = 50 if kind == "k2" else 200; need = 0.0
    if rule != "profit": a = use & (year < 2024); need = float(np.percentile(C.expect(C.learn(X[a], y[a], leaf), X[year == 2024]), 100 - int(rule[4:-1])))
    return C.pack(C.learn(X[use], y[use], leaf)), need, int(use.sum())


def with_signs(kind, v):
    """M4 and M5: the model that also reads his signs, taught everything up to 2024, the bar for a score (the best moments of 2024 for a model that hadn't seen 2024), and how many moments it learned from."""
    Z.init(); old, RS.DEPTHS = RS.DEPTHS, Z.DEPTHS
    try: D, X, year, _ = Z.together(Z.shorts if kind == "m4" else Z.bids, R.sessions())
    finally: RS.DEPTHS = old
    if kind == "m4": r = D["r 2R"]; y = Z.in_risk(r, D["dist"]) if v[0] == "risk" else r; use, ask = np.ones(len(r), bool), D["t"] >= Z.FROM[v[1]]
    else: q = D["depth " + v[0]]; X = np.concatenate([X, q[:, None]], 1); r = D["r %s %s" % v[:2]]; y = Z.in_risk(r, q / (1 - q)); use, ask = np.isfinite(r), np.isfinite(q)
    a = use & (year < 2024); before = C.learn(X[a], y[a]); need = float(np.percentile(C.expect(before, X[ask & (year == 2024)]), 100 - Z.percent_of(v)))
    np.savez_compressed("%s/%s_before_2024.npz" % (lab.DATA, kind), **C.pack(before)); return C.pack(C.learn(X[use], y[use])), need, int(use.sum())          # the model that hadn't seen 2024 is kept for same_trades.py


def marks(T, days, note):
    """Pass marks from thousands of made-up 100-trade paper tests drawn from the backtest, whole days at a time. 'No edge' takes the average profit out."""
    by = {d: [] for d in days}
    for t in T: by[t["day"]].append(100 * t["r"])
    D = [np.array(by[d]) for d in sorted(by)]; a = np.concatenate(D); m = a.mean(); rng = np.random.default_rng(0); E, Z = limits.draw(D, rng), limits.draw([x - m if len(x) else x for x in D], rng); q = lambda X, j, p: float(np.percentile(X[:, j], p))
    lim = dict(min_trades=limits.N, min_weeks=6, max_drop=round(min(q(E, 3, 1), q(Z, 3, 5)) - 0.05, 1), min_total=0.0, min_pf=1.0, min_without_best5=round(q(E, 2, 10), 1))
    ok = lambda X: 100 * ((X[:, 0] >= 0) & (X[:, 1] >= 1) & (X[:, 2] >= lim["min_without_best5"]) & (X[:, 3] >= lim["max_drop"])).mean(); e, z = ok(E), ok(Z); need = int(np.ceil((2.8 * a.std() / m) ** 2)) if m > 0 else 0
    print("%d trades in %d sessions, %.1f a week, average %+.4f%% of the account a trade" % (len(a), len(D), 5 * len(a) / len(D), m))
    for n, X in (("edge", E), ("no edge", Z)):
        for j, l in enumerate(("total %", "profit factor", "without best 5 %", "worst drop %", "sessions")): print("  %-8s %-18s 5th %8.2f  middle %8.2f  95th %8.2f" % (n, l, q(X, j, 5), q(X, j, 50), q(X, j, 95)))
    print("chance to pass: backtest-size edge %.0f%%, no edge %.0f%%; trades needed to tell the two apart (80%% power): %s" % (e, z, need or "can't, the backtest lost money"))
    lim["pass_means"] = "But %d trades can't prove an edge: a bot with none would pass about %.0f%% of the time, and one as good as the backtest about %.0f%%.%s" % (limits.N, z, e, " " + note if note else ""); return lim


def write(account, cfg, lim):
    for f, o in (("paper_%s.json" % account, cfg), ("paper_%s_limits.json" % account, lim)):
        with open(os.path.join(HERE, f), "w") as h: json.dump(o, h, indent=1); h.write("\n")
    print(json.dumps(cfg, indent=1)); print(json.dumps(lim, indent=1))


def new_account(kind, v, note):
    """Round 7: M4 on the prices the test assumed (the real ones came out the same), M5 on the trades the exchange tape shows."""
    name = NEW[kind]; P, need, n = with_signs(kind, v); cfg = dict(account=25000, book=name, idea=kind, rule=[float(v[0]), float(v[1]), v[2]] if kind == "m5" else v[2], exit="2R" if kind == "m4" else "", unit="risk" if kind == "m5" or v[0] == "risk" else "", need=round(need, 6), slip=0.0, coach="paper_%s_coach.npz" % name, sides="short" if kind == "m4" else "long", text=text(kind, v), note=note)
    cfg.update(dict(first=Z.FROM[v[1]], last=Z.LAST, borrow_check=True) if kind == "m4" else dict(tape=True)); np.savez_compressed(os.path.join(HERE, cfg["coach"]), **P); print("the coach learned from %d moments up to 2024; a moment needs a score over %+.3f times the risk" % (n, 6 * need) if cfg["unit"] else "the coach learned from %d moments up to 2024; a moment needs a score over %+.2f%%" % (n, 100 * need))
    T = pickle.load(open(lab.DATA + "/m4.pkl", "rb"))["R"][v] if kind == "m4" else pickle.load(open(lab.DATA + "/m5_tape.pkl", "rb")); write(name, cfg, marks([t for t in T if t["day"] >= "2019"], [d for d in R.sessions() if d >= "2019"], note))


def main():
    warnings.simplefilter("ignore"); kind, v = sys.argv[1], sys.argv[2:]
    if kind in NEW: assert tuple(v) in GRIDS[kind], "one of: %s" % GRIDS[kind]; return new_account(kind, tuple(v), os.environ.get("NOTE", ""))
    grid = {tuple(map(str, g)): g for g in GRIDS[kind]}; g = grid[tuple(v)]; note = os.environ.get("NOTE", "")
    f1 = kind == "f1"; cfg = dict(account=25000, idea="k4" if f1 else kind, rule=list(g) if kind in ("k1", "k5", "k6") else g[0], exit=g[-1] if kind not in ("k5", "k6") else "", need=0.0, slip=0.0, coach=None, sides="short" if kind in ("k4", "f1") else "long", text=text(kind, g), note=note)
    if kind in ("k1", "k2"): cfg["slip"] = round(float(pickle.load(open(os.path.join(lab.DATA, kind + "_signals.pkl"), "rb"))["slip"]), 5)
    if f1: cfg.update(last=R4.LASTS[g[1]], borrow_check=True)
    if kind in ("k2", "k3", "k4", "k6", "f1"): P, need, n = coach(kind, g[2], g[:2]) if kind == "k6" else coach("k4", g[0], g[2]) if f1 else coach(kind, *g); cfg.update(need=round(need, 6), coach="paper_small_coach.npz"); np.savez_compressed(os.path.join(HERE, cfg["coach"]), **P); print("the coach learned from %d moments up to 2024; a moment needs a score over %+.2f%%" % (n, 100 * need))
    if kind == "k1": cfg["rule"] = list(g[:2])
    S = pickle.load(open(os.path.join(lab.DATA, kind + ".pkl"), "rb"))["R"]; T = [t for t in S[g if g in S else tuple(map(str, g))] if t["day"] >= "2019"]; lim = marks(T, [d for d in R.sessions() if d >= "2019"], note)
    write("small", cfg, lim)


if __name__ == "__main__": main()
