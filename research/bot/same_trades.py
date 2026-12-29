"""Does the paper account's own code make the trades of the backtest? Runs round 4's version for one tuning year the way the paper account will (same model as the backtest had for that year) and compares trade by trade.

  python3 same_trades.py 2024 "top 2%" "until 11:00" 2R          needs run_round3.py k4 and run_round4.py f1 first
  python3 same_trades.py signs | bids                       the same for the two rules of round 7 in 2024. Needs run_round7.py m4, or m5 and tape, and freeze.py first
  python3 same_trades.py evenings 2026-12-28                writes paper_small_evenings.json: the big gainers of the last sessions before the paper account starts, as the test counts them (every company once)
  python3 same_trades.py live 2026-06-09 2026-10-01         after replay.py --once: those days built from scratch, exactly like a new paper day, against the final test's with every company counted once (downloads, needs the data keys).
                                                            It asks for the tickers that were in use on that day, as a run on that evening would have."""
import json, os, pickle, sys, time, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, data_fetch as F, freeze as Z, lab, paper_small as PS, replay as RP, late_reports as LR, run_round3 as R, run_round4 as R4, run_round7 as R7
warnings.simplefilter("ignore")


def differ(a, b):
    """{fact: how many stocks have another value for it} between two dicts {ticker: facts by minute}, for the minutes the rule trades."""
    out = {}
    for s in set(a) & set(b):
        for j in np.where(~np.isclose(a[s][330:421], b[s][330:421], rtol=1e-3, atol=1e-5, equal_nan=True).all(0))[0]: out[C.NAMES[j]] = out.get(C.NAMES[j], 0) + 1
    return dict(sorted(out.items(), key=lambda q: -q[1]))


def then(d, now):
    """What a run on the evening of day d would have had: {ticker in use that day: is it a fund}, and the company behind each ticker. Tickers that are gone by now get the test's company, the rest go through the paper account's own list."""
    import newday
    y = d[:4]; T = np.load("%s/table/%s.npy" % (F.D, y)); T = T[T["d"] == d]; U = {str(s): bool(e) for s, e in zip(T["s"], T["etf"])}; L = sorted(U); used = {s for i in range(0, len(L), 900) for s in F.bars(L[i:i + 900], "1Day", d, d, asof=d)}; U = {s: e for s, e in U.items() if s in used}; who = pickle.load(open(lab.DATA + "/sec/cik.pkl", "rb")); C = newday.companies()
    for s in U:
        if s not in now: C[s] = who.get((s, y)) or who.get((s, str(int(y) - 1)))
    return U, {s: c for s, c in C.items() if c}


def evenings(d, n=10):
    """{session: [how many big gainers, how well they held]} of the last sessions before day d, every company once: what the paper account would have written down on those evenings."""
    L = {}
    for y in sorted({int(d[:4]) - 1, int(d[:4])}): L.update(F.by_day(F.all_movers(y)[1]))
    out = {}
    for x in sorted(k for k in L if k < d)[-n:]: bad = F.twice(L[x]); h = F.held(L[x][[str(s) not in bad for s in L[x]["s"]]]); out[x] = [h[0], h[1]]
    return out


def live(days):
    import newday
    if not lab.holdout_open("small caps"): raise lab.HoldoutLocked("the final test hasn't run yet")
    cfg = PS.load_config(); P = PS.coach(cfg); final = pickle.load(open(lab.DATA + "/replay_once.pkl", "rb")); RP.start(2026, True, True); show = lambda t: "%s short %.4f at %s, out %.4f at %s, %+.4f%% of the account" % (t["s"], t["e"], PS.hm(t["k"]), t["px"], PS.hm(t["x"]), 100 * t["r"]); same = 0; now = newday.tickers(); facts = lambda d, day: {s: x for s, x in zip(day.names, R.facts(d, day))}
    for d in days:
        t = time.time(); U, C_ = then(d, now); x = newday.build(d, U, C_, shorts=True, known=evenings(d), asof=d); day = PS.prepare(d, x); log, got = PS.signals(cfg, d, day, P); A = facts(d, day); RP.one_day(d); B = facts(d, R.W["new"][d]); by = lambda L: sorted(show(t) for t in L); a, b = by(got), by([t for t in final if t["day"] == d]); same += a == b
        print("%s: built in %.0f s, %s\n  %s" % (d, time.time() - t, "SAME as the test" if a == b else "DIFFERENT, the test had %s" % (b or "no trade"), "\n  ".join(a) or "no trade: " + log[0][2]))
        print("  stocks: %d now, %d in the test (only now: %s; only in the test: %s). Facts that differ, and for how many of the %d stocks in both: %s" % (len(A), len(B), " ".join(sorted(set(A) - set(B))) or "none", " ".join(sorted(set(B) - set(A))) or "none", len(set(A) & set(B)), differ(A, B) or "none"))
        tomorrow = evenings(d + "z", 1); w = tomorrow.get(d, [0, np.nan]); print("  written down for the next days: %d big gainers that closed at %.4f of their high. In the test: %d and %.4f" % (x["own"][0], x["own"][1] or np.nan, w[0], w[1]), flush=True)
    print("%d of %d days are identical" % (same, len(days)))


def compare(y, v, T, B):
    """Print which trades are the same in the paper account's code (T) and in the backtest (B)."""
    key = lambda t: (t["day"], t["s"], int(t["k"])); A, B = {key(t): t for t in T}, {key(t): t for t in B}; both = sorted(set(A) & set(B))
    same = [k for k in both if A[k]["x"] == B[k]["x"] and abs(A[k]["e"] - B[k]["e"]) < 1e-4 and abs(A[k]["px"] - B[k]["px"]) < 1e-4 and abs(A[k]["r"] - B[k]["r"]) < 1e-6]
    print("%d, %s: backtest %d trades, paper account's code %d. In both: %d, of those identical in time, prices and result: %d" % (y, " ".join(v), len(B), len(A), len(both), len(same)))
    for name, x, O in (("only in the backtest", set(B) - set(A), B), ("only in the paper code", set(A) - set(B), A)): print("  %s:" % name, sorted(x)[:8])
    print("  different:", [(k, {f: (round(float(A[k][f]), 5), round(float(B[k][f]), 5)) for f in ("x", "e", "px", "r")}) for k in both if k not in same][:5]); print("  sum of results: backtest %+.3f%%, paper code %+.3f%%" % (100 * sum(t["r"] for t in B.values()), 100 * sum(t["r"] for t in A.values())))


def stored(y, config, days, cached=False):
    """The paper account's trades on stored days. cached: exchange tapes come from the ones already downloaded for the test."""
    with Pool(R.CPUS, begin, (config, cached)) as P: return [t for L in P.imap(RP.one_day, days, chunksize=4) for t in L]


def begin(config, cached):
    RP.start(2024, False, False, config)
    if cached:
        have = pickle.load(open(lab.DATA + "/m5_tapes.pkl", "rb")); LR.tape = lambda s, d, j0, j1, pages=8, asof=None: have[(s, d, j0, j1)]


def round7(account, y=2024):
    """The account's own rule, but with the model that hadn't seen 2024 and the bar the test used that year."""
    folder = lab.DATA + "/same"; os.makedirs(folder, exist_ok=True); cfg = {k: x for k, x in PS.load_config(PS.files(account)["config"]).items() if k not in ("id", "books")}; kind = cfg["idea"]; Q = pickle.load(open("%s/%s_scores.pkl" % (lab.DATA, kind), "rb")); D, S = Q["D"], Q["S"]; year = np.array([int(d[:4]) for d in D["d"]])
    if kind == "m4": v = ("risk", next(k for k, m in R7.FROM.items() if m == cfg["first"]), cfg["rule"]); s = np.where(D["t"] >= cfg["first"], S["risk"], np.nan); B = pickle.load(open(lab.DATA + "/m4.pkl", "rb"))["R"][v]
    else: v = tuple(map(str, cfg["rule"])); s = S[tuple(cfg["rule"][:2])]; B = pickle.load(open(lab.DATA + "/m5_tape.pkl", "rb"))
    cfg.update(need=R7.bar(s, year, y, R7.percent_of(v)), coach="%s/%s_before_%d.npz" % (lab.DATA, kind, y)); p = "%s/%s.json" % (folder, account)
    with open(p, "w") as f: json.dump(cfg, f)
    compare(y, v, stored(y, p, [d for d in R.sessions() if d[:4] == str(y)], kind == "m5"), [t for t in B if t["day"][:4] == str(y)])


def main():
    if sys.argv[1] == "live": return live(sys.argv[2:])
    if sys.argv[1] in ("signs", "bids"): return round7(sys.argv[1])
    if sys.argv[1] == "evenings":
        if not lab.holdout_open("small caps"): raise lab.HoldoutLocked("the final test hasn't run yet")
        with open(PS.EVENINGS, "w") as f: f.write("{\n%s\n}\n" % ",\n".join(' "%s": [%d, %.6f]' % (d, n, h) for d, (n, h) in evenings(sys.argv[2]).items()))
        print("wrote", PS.EVENINGS, open(PS.EVENINGS).read()); return
    y, v = int(sys.argv[1]), tuple(sys.argv[2:]); top = int(v[0][4:-1]); folder = lab.DATA + "/same"; os.makedirs(folder, exist_ok=True)
    X, res, year, use = Z.lessons("k4", v[2]); a, b = use & (year < y), use & (year < y - 1); need = float(np.percentile(C.expect(C.learn(X[b], res[b], 200), X[year == y - 1]), 100 - top)); np.savez_compressed(folder + "/coach.npz", **C.pack(C.learn(X[a], res[a], 200)))
    cfg = dict(account=25000, idea="k4", rule=v[0], exit=v[2], need=need, slip=0.0, coach=folder + "/coach.npz", sides="short", text="", note="", last=R4.LASTS[v[1]], borrow_check=True)
    with open(folder + "/cfg.json", "w") as f: json.dump(cfg, f)
    load = PS.load_config; PS.load_config = lambda path=folder + "/cfg.json": load(path); days = [d for d in R.sessions() if d[:4] == str(y)]
    with Pool(R.CPUS, RP.start, (2024, False)) as P: T = [t for L in P.imap(RP.one_day, days, chunksize=4) for t in L]
    B = [t for t in pickle.load(open(lab.DATA + "/f1.pkl", "rb"))["R"][v] if t["day"][:4] == str(y)]; compare(y, v, T, B)


if __name__ == "__main__": main()
