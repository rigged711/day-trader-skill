"""Round 4 on 2016-2024 (rules in PROTOCOL.md): the model's best shorts, without stocks that probably can't be borrowed. Never loads the holdout.
  python3 run_round4.py f1        every version (needs run_round3.py k4 and regsho.py fetch first)
  python3 run_round4.py real      the version with the best Sharpe again, with the real trades of every entry and exit (downloads, needs ALPACA_HDR)
  python3 run_round4.py facts     what its trades have in common
  python3 run_round4.py targets   were the profit targets really traded, at both times? (after real and final; downloads what it doesn't have yet)
  python3 run_round4.py two_weeks the final test in blocks of ten sessions: which made money, which lost, which had no trade
  python3 run_round4.py final     after replay.py --final: the same for its trades, plus double costs, higher borrow fees and each year"""
import itertools, os, pickle, sys, warnings
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
import numpy as np
import coach as C, data_fetch as F, flush as FL, lab, market_calendar as cal, regsho, run_round3 as R
from stocks import BORROW
warnings.simplefilter("ignore")
TOPS, LASTS = (1, 2, 4), {"until 11:00": 420, "until 15:00": 660}; GRID = list(itertools.product(TOPS, LASTS, C.EXITS)); MIN_T = 3.0


def yesterday(years):
    """{(day, ticker): (yesterday's low, the close before it)} for every row of the daily tables."""
    out = {}; last = {}
    for y in years:
        T = np.load("%s/table/%d.npy" % (F.D, y)); T = T[np.lexsort((T["d"], T["s"]))]; same = np.concatenate([[False], T["s"][1:] == T["s"][:-1]])
        for n in np.nonzero(F.mover_mask(T) | np.isin(np.char.add(T["d"], T["s"]), F.early_keys(y)))[0]:
            r = T[n]; p = (T["l"][n - 1], T["pc"][n - 1]) if same[n] else last.get(str(r["s"]))
            if p: out[(str(r["d"]), str(r["s"]))] = (float(p[0]), float(p[1]))
        end = np.concatenate([T["s"][1:] != T["s"][:-1], [True]]); last = {str(s): (float(l), float(p)) for s, l, p in zip(T["s"][end], T["l"][end], T["pc"][end])}
    return out


def blocked_day(a):
    """For one day's moments: 1 = on the threshold list, 2 = short-sale restriction on, 0 = can be shorted as far as we know."""
    d, names, t = a; day = R.load(d); at = {s: i for i, s in enumerate(day.names)}; L = regsho.listed(R.W["lists"], d); out = np.zeros(len(t), np.int8)
    for n, (s, m) in enumerate(zip(names, t)):
        s = str(s); low, pc = R.W["yesterday"].get((d, s), (np.inf, 1.0)); out[n] = 1 if s in L else 2 if regsho.restricted(day.l[at[s]], float(day.pc[at[s], 0]), low, pc, int(m)) else 0
    return out


def moments():
    """K4's moments with the scores its models gave them, and which can't be shorted."""
    Z = pickle.load(open(lab.DATA + "/k4_scores.pkl", "rb")); D, S = Z["D"], Z["S"]; days = D["d"]; cut = np.concatenate([[0], np.nonzero(days[1:] != days[:-1])[0] + 1, [len(days)]]); parts = [(str(days[a]), int(a), int(b)) for a, b in zip(cut[:-1], cut[1:])]
    R.init(); L = R.W["lists"] = pickle.load(open(regsho.PATH, "rb")); no = [d for d in R.sessions() if d >= str(R.FIRST) and L.get(cal.previous_sessions(d, 1)[0]) is None and d > "2018-01-02"]
    if len(no) > 5: raise RuntimeError("the threshold list is missing on %d days: run regsho.py fetch 2018-2024 again" % len(no))
    R.W["yesterday"] = yesterday(range(2016, 2025))
    with Pool(R.CPUS) as P: B = np.concatenate(P.map(blocked_day, [(d, D["s"][a:b], D["t"][a:b]) for d, a, b in parts if d >= str(R.FIRST)], chunksize=16))
    first = next(a for d, a, b in parts if d >= str(R.FIRST)); return D, S, np.concatenate([np.zeros(first, np.int8), B]), parts


def f1():
    D, S, block, parts = moments(); year = np.array([int(d[:4]) for d in D["d"]]); live = year >= R.FIRST; dev = [d for d in R.sessions() if d >= str(R.FIRST)]; T1, T2 = {}, {}; R.W["D"] = D
    notes = ", %d moments scored\nleft out: %.1f%% of them on the threshold list, %.1f%% under the short-sale restriction" % (live.sum(), 100 * (block[live] == 1).mean(), 100 * (block[live] == 2).mean())
    for x in C.EXITS:
        top = np.concatenate([np.nonzero(year == y)[0][S[x][year == y] > np.percentile(S[x][year == y - 1], 98)] for y in range(R.FIRST, 2025)]); notes += "\nof the top 2%% of moments (%s): %.1f%% on the list, %.1f%% restricted" % (x, 100 * (block[top] == 1).mean(), 100 * (block[top] == 2).mean())
    for name, last in LASTS.items():
        ok = (block == 0) & (D["t"] < last); R.W["S"] = {x: np.where(ok, S[x], -np.inf) for x in C.EXITS}
        with Pool(R.CPUS) as P:
            for top in TOPS:
                for x in C.EXITS:
                    need = {y: float(np.percentile(S[x][year == y - 1], 100 - top)) for y in range(R.FIRST, 2025)}; res = P.map(R.played, [("k4", d, x, need[int(d[:4])], a, b) for d, a, b in parts if d >= str(R.FIRST)], chunksize=16)
                    v = ("top %d%%" % top, name, x); T1[v], T2[v] = [t for r in res for t in r[0]], [t for r in res for t in r[1]]
    def rand(wf, picks):
        U = {}
        for y, v in picks.items():
            if v: ix = np.nonzero((year == y) & (block == 0) & (D["t"] < LASTS[v[1]]))[0]; U[str(y)] = [(str(D["d"][n]), int(D["i"][n]), int(D["t"][n]), float(D["hf"][n])) for n in np.random.default_rng(y).choice(ix, min(len(ix), 60000), replace=False)]
        by = R.draws(wf, U.get, lambda t: picks[int(t["day"][:4])][2])
        with Pool(R.CPUS) as P: return sum(P.map(R.random_moments, [("k4", d, r) for d, r in by.items()], chunksize=8))
    R.MIN_T = MIN_T; R.report("f1", T1, T2, dev, rand, notes); extra(T1, dev)


def best(T1, dev): return max(T1, key=lambda v: lab.metrics(lab.compound(T1[v]), dev)["sharpe"])


def extra(T1, dev):
    v = best(T1, dev); T = T1[v]; print("\nBEST SHARPE ON 2018-2024: %s" % " ".join(v)); show = lambda n, T: print(lab.line(n, lab.metrics(lab.compound(T), dev)))
    for y in range(R.FIRST, 2025): print(lab.line("  %d" % y, lab.metrics(lab.compound([t for t in T if t["day"][:4] == str(y)]), [d for d in dev if d[:4] == str(y)])))
    for fee in (0.05, 0.10): show("borrow fee %.0f%% a trade" % (100 * fee), [dict(t, r=t["r"] - t["w"] * (fee - BORROW)) for t in T])
    day = {}
    for t in T: day[t["day"]] = day.get(t["day"], 0.0) + t["r"]
    good = set(sorted(day, key=day.get)[-max(1, len(day) // 20):]); show("without its best 5%% of days (%d)" % len(good), [t for t in T if t["day"] not in good])


# ---- rule 7: real trades at every entry and exit
def first_second(ms, px, worst):
    """What a market order at the start of the minute pays: the worst price in the first second, or the next trade when there is none."""
    k = ms < 1000; return float(worst(px[k])) if k.any() else float(px[0]) if len(px) else None


def real_fill(t, tape):
    """The same short with the prices really paid. tape(minute) gives that minute's (milliseconds, prices). Returns the trade with its new result, and what each fill cost against the test."""
    ms, px = tape(t["k"]); e = first_second(ms, px, np.min)
    if e is None: return None
    stop = t["stop"]; m, why = t["x"], "close"; end = None; hit = np.nonzero((ms >= 1000) & (px >= stop - FL.EPS))[0]
    if len(hit): m, why, end = t["k"], "stop", float(px[(ms >= ms[hit[0]]) & (ms <= ms[hit[0]] + 1000)].max())                       # stopped inside the first minute
    elif t["stopped"]:
        ms, px = tape(t["x"]); hit = np.nonzero(px >= stop - FL.EPS)[0]; why = "stop"
        if t["x"] == t["k"]: hit = hit[ms[hit] >= 1000]
        if len(hit): end = float(px[(ms >= ms[hit[0]]) & (ms <= ms[hit[0]] + 1000)].max())
        else: end = t["px"]                                                                                                            # the prints never reach it: keep the test's price
    elif t["target"]: why, end = "target", t["px"]
    else:
        ms, px = tape(t["x"]); end = first_second(ms, px, np.max); end = t["px"] if end is None else end
    return dict(t, e=e, px=end, x=m, why=why, r=t["w"] * (1 - end / e - BORROW), slip_in=1 - e / t["e"], slip_out=end / t["px"] - 1)


def real():
    Q = pickle.load(open(lab.DATA + "/f1.pkl", "rb")); dev = [d for d in R.sessions() if d >= str(R.FIRST)]; v = best(Q["R"], dev); N = copied(Q["R"][v], v[2], dev, " ".join(v)); pickle.dump(N, open(lab.DATA + "/f1_real.pkl", "wb"))


def final():
    """What the final test says with double costs, dearer borrowing and real prices."""
    import paper_small as PS, replay as RP
    T = pickle.load(open(lab.DATA + "/replay_final.pkl", "rb")); cfg = PS.load_config(); days = [d for d in R.sessions(True) if "2025" <= d <= RP.LAST and d not in RP.SKIP]; show = lambda n, T: print(lab.line(n, lab.metrics(lab.compound(T), days)))
    show("after costs", T); show("double costs", [dict(t, r=t["r"] - t["w"] * (t["cost"] + (0.01 if t["stopped"] else 0.0))) for t in T])
    for fee in (0.05, 0.10): show("borrow fee %.0f%% a trade" % (100 * fee), [dict(t, r=t["r"] - t["w"] * (fee - BORROW)) for t in T])
    print("borrow fee at which it breaks even: %.1f%% a trade" % (100 * (BORROW + sum(t["r"] for t in T) / sum(t["w"] for t in T))))
    N = copied(T, cfg["exit"], days, "final test"); pickle.dump(N, open(lab.DATA + "/final_real.pkl", "wb"))
    for y in ("2025", "2026"):
        dy = [d for d in days if d[:4] == y]; [print(lab.line("%s, %s" % (y, n), lab.metrics(lab.compound([t for t in X if t["day"][:4] == y]), dy))) for n, X in (("after costs", T), ("prices really paid", N))]
    k = len(days) - 9; print("two-week stretches: %d, in %d of them (%.0f%%) it never traded. Last trade: %s" % (k, k - lab.stretches(T, days)[3], 100 - 100 * lab.stretches(T, days)[3] / k, T[-1]["day"]))


def reached(T, get):
    """(targets really traded at least a cent past on an exchange, only in off-exchange reports, not at all) for the trades that took their profit."""
    out = [0, 0, 0]
    for t in T:
        a = get(t); u = a[a[:, 1] <= t["px"] - 0.01 + 1e-6] if len(a) else a; out[0 if len(u) and (u[:, 3] == 1).any() else 1 if len(u) else 2] += 1
    return tuple(out)


def targets():
    """An extra check that isn't a rule: a profit target only counts if somebody really traded there."""
    import late_reports as LR
    p = lab.DATA + "/f1_target_tapes.pkl"; have = dict(pickle.load(open(p, "rb"))) if os.path.exists(p) else {}
    for name, f in (("best version, 2018-2024", "f1_real.pkl"), ("final test, 2025-2026", "final_real.pkl")):
        T = [t for t in pickle.load(open(lab.DATA + "/" + f, "rb")) if t["why"] == "target"]; k = lambda t: (t["day"], t["s"], t["x"]); todo = [t for t in T if k(t) not in have]
        with ThreadPoolExecutor(6) as P: have.update(zip(map(k, todo), P.map(lambda t: LR.tape(t["s"], t["day"], t["x"], t["x"]), todo)))
        print("%s: %d profit targets, %d really traded at least a cent past it on an exchange, %d only in off-exchange reports, %d not at all" % ((name, len(T)) + reached(T, lambda t: have[k(t)])))
    pickle.dump(list(have.items()), open(p, "wb"))


def blocks(T, days, size=10, start=25000.0):
    """[(first day, last day, trades, dollars, % of the account at the start of the block)] for trades with their dollars (lab.compound)."""
    out, eq = [], start
    for i in range(0, len(days), size):
        b = days[i:i + size]; X = [t["pnl"] for t in T if b[0] <= t["day"] <= b[-1]]; p = float(sum(X)); out.append((b[0], b[-1], len(X), p, 100 * p / eq)); eq += p
    return out


def two_weeks():
    """Side by side blocks, so every trade counts once. The final test only, after costs."""
    import replay as RP
    T = lab.compound(pickle.load(open(lab.DATA + "/replay_final.pkl", "rb"))); days = [d for d in R.sessions(True) if "2025" <= d <= RP.LAST and d not in RP.SKIP]; B = blocks(T, days)
    for a, b, n, p, r in B: print("%s to %s  %2d trades  %+9.2f  %+6.2f%%" % (a, b, n, p, r) if n else "%s to %s   no trades" % (a, b))
    up, down = [r for *_, n, _, r in B if n and r > 0], [r for *_, n, _, r in B if n and r <= 0]; print("%d blocks: %d made money (%+.2f%% on average), %d lost (%+.2f%%), %d had no trade. Total %+.2f" % (len(B), len(up), np.mean(up), len(down), np.mean(down), len(B) - len(up) - len(down), sum(b[3] for b in B)))


def in_common(d):
    """What the shorted moments of a day looked like, and a random 15% of all the others before 11:00."""
    m = R.moments(("k4", d))
    if m is None: return None
    k = np.array([(str(s), int(t)) in R.W["took"].get(d, ()) for s, t in zip(m["s"], m["t"])]); keep = k | ((m["t"] < 420) & (np.random.default_rng(int(d.replace("-", ""))).random(len(k)) < 0.15)); return m["X"][keep], k[keep]


def facts():
    """What the trades of the version with the best Sharpe have in common, against every other moment of the same stocks."""
    T1 = pickle.load(open(lab.DATA + "/f1.pkl", "rb"))["R"]; dev = [d for d in R.sessions() if d >= str(R.FIRST)]; v = best(T1, dev); R.W["took"] = {}
    for t in T1[v]: R.W["took"].setdefault(t["day"], set()).add((t["s"], t["k"]))
    with Pool(R.CPUS, R.init) as P: L = [x for x in P.imap(in_common, dev, chunksize=16) if x]
    X, k = (np.concatenate([l[i] for l in L]) for i in range(2)); f = lambda n: X[:, C.NAMES.index(n)]; print("%s, %s to %s: %d shorted moments and %d others, the middle value of each" % (" ".join(v), dev[0], dev[-1], k.sum(), (~k).sum()))
    for n, a, u in (("up on the day", 100 * np.expm1(f("up")), "%.0f%%"), ("under the day's high", -100 * f("from_high"), "%.0f%%"), ("shares that exist, millions", 10 ** (f("shares") - 6), "%.1f"), ("dollars it usually trades in a day, thousands", 10 ** (f("usual_dollars") - 3), "%.0f"), ("price", np.exp(f("price")), "$%.2f"),
                    ("over or under the 9 EMA", 100 * f("vs_ema9"), "%+.1f%%"), ("over or under VWAP", 100 * f("vs_vwap"), "%+.1f%%"), ("rank by dollars traded today", f("rank"), "%.0f"), ("minutes after the open", f("minute") - 330, "%.0f")): print("  %-46s shorted %9s   others %9s" % (n, u % np.nanmedian(a[k]), u % np.nanmedian(a[~k])))
    late = [d for d in dev if d >= "2019"]; print("\nhow long a paper test has to be to tell each version from luck (80% power), going by 2019-2024")
    for w, T in T1.items(): a = np.array([t["r"] for t in T if t["day"] >= "2019"]); need = (2.8 * a.std() / a.mean()) ** 2; a_week = 5 * len(a) / len(late); print("  %-26s %5.0f trades, at %.1f a week that is %4.0f weeks" % (" ".join(w), np.ceil(need), a_week, need / a_week))


def copied(T, exit_, dev, name):
    """The trades again, with the prices really paid at the way in and out."""
    T = [dict(t, target=exit_ == "2R" and not t["stopped"] and t["why"] == "" and t["x"] < 330 + cal.close_minute(t["day"]) - 5) for t in T]; p = lab.DATA + "/f1_prints.pkl"
    have = pickle.load(open(p, "rb")) if os.path.exists(p) else {}; want = sorted({(t["day"], t["s"], m) for t in T for m in ((t["k"],) if t["target"] else (t["k"], t["x"]))} - set(have))
    with ThreadPoolExecutor(6) as P:
        for k, x in zip(want, P.map(lambda k: F.prints(k[1], k[0], k[2], k[2], k[0][:4] + "-07-01")[:2], want)): have[k] = x
    pickle.dump(have, open(p, "wb")); N = [real_fill(t, lambda m, t=t: have[(t["day"], t["s"], m)]) for t in T]; gone = sum(n is None for n in N); N = [n for n in N if n]
    print("REAL FILLS, %s, %d trades (%d had no trade to copy)" % (name, len(N), gone)); a = lab.metrics(lab.compound(T), dev); b = lab.metrics(lab.compound(N), dev); print(lab.line("as tested", a)); print(lab.line("with the prices really paid", b))
    hf = 100 * np.mean([(t["cost"] - BORROW) / 2 for t in T]); si, so = 100 * np.array([n["slip_in"] for n in N]), 100 * np.array([n["slip_out"] for n in N if n["why"] == "stop"]); print("entry: %.2f%% under the minute's open on average (middle %.2f%%, worst 5%% of them %.2f%%), the test assumed %.2f%%" % (si.mean(), np.median(si), np.percentile(si, 95), hf))
    print("stops: %d, bought back %.2f%% over the test's price on average, which already has 1%% of slippage and before %.2f%% of spread" % (len(so), so.mean(), hf)); print("7. real fills, PF >= 1.10              PF %.2f            %s" % (b["pf"], "PASS" if b["pf"] >= 1.10 else "FAIL")); return N


if __name__ == "__main__": globals()[sys.argv[1]]()
