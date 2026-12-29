"""The paper account's own code on stored days (rules in PROTOCOL.md).

  python3 replay.py 2022-2024      tuning years. K1 and K5 have no model, so this must give the backtest's trades. A frozen coach has already seen these years, so its profit here means nothing.
  python3 replay.py --final        the one look at small caps from January 2025 to December 24, 2026, without December 9 to 11, 2026 (the videos' trades)
  python3 replay.py --once         after --final: the same days with every company counted once. The test data has a company under its old and its new ticker after a change of name; a live run sees it once.
                                   Nothing is chosen with this, it only shows how much the double names matter
  python3 replay.py --books FOLDER   after --final: the same days once more, written as books, so that dashboard/share_page.py can show every trade on its chart"""
import os, pickle, sys, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, data_fetch as F, lab, market_calendar as cal, paper_small as PS, regsho, run_round3 as R, run_round4 as R4
from final_s1 import spy
warnings.simplefilter("ignore")
SKIP = ("2026-12-09", "2026-12-10", "2026-12-11"); LAST = "2026-12-24"; B = {}


def start(last, final, once=False, config=None):
    """Each worker loads the stored facts and filings, and the frozen rule (F1's, or the one in config). once: no company twice, in the day's list and in how the last days' gainers held up."""
    R.W.clear(); R.init(last); R.W["final"] = final; B.update({k: R.W[k] for k in ("daily", "heat", "prev", "who", "filed")}); B["cfg"] = PS.load_config(config) if config else PS.load_config(); B["P"] = PS.coach(B["cfg"]); B["once"] = once
    if once:
        H = {}
        for y in range(last - 2, last + 1):
            H.update(pickle.load(open("%s/facts/%d.pkl" % (lab.DATA, y), "rb"))[1])
            for d, r in F.by_day(F.all_movers(y)[1]).items():
                if (bad := F.twice(r)): H[d] = F.held(r[[str(s) not in bad for s in r["s"]]])
        B["heat"] = C.heat_before(H, [d for d in R.sessions(final) if d >= str(last - 2)])
    if B["cfg"].get("borrow_check"): B["lists"], B["yesterday"] = pickle.load(open(regsho.PATH, "rb")), R4.yesterday(range(2016, last + 1))
    if B["cfg"]["idea"] in ("m4", "m5"):
        assert not final, "2025 and 2026 are used up: only new days can prove round 7's rules"
        B["past"], B["fails"] = pickle.load(open("%s/facts/past_%d.pkl" % (lab.DATA, last), "rb")), pickle.load(open(lab.DATA + "/sec/fails.pkl", "rb"))


def gainers(d):
    X = F.movers(d); bad = F.twice([x["row"] for x in X.values()]) if B.get("once") else (); return {s: x for s, x in X.items() if s not in bad}


def one_day(d, log=False):
    """Hand a stored day to the paper account the way newday.build does after a close, and get its trades (or the log and the trades)."""
    M = gainers(d); y = int(d[:4]); p = "%s/prints/%s.pkl" % (lab.DATA, d); company = lambda s: B["who"].get((s, str(y))) or B["who"].get((s, str(y - 1)))
    day = PS.prepare(d, dict(day=d, X=M, daily=B["daily"].get(d, {}), heat=B["heat"][d], filed={s: B["filed"].get(company(s)) for s in M}, prints=pickle.load(open(p, "rb")) if os.path.exists(p) else None,
                             past=B["past"].get(d) if "past" in B else None, fails=B.get("fails"), threshold=regsho.listed(B["lists"], d) if "lists" in B else None, yesterday={s: B["yesterday"][(d, s)] for s in M if (d, s) in B["yesterday"]} if "yesterday" in B else None)); out = PS.signals(B["cfg"], d, day, B["P"]); return out if log else out[1]


def watched(d):
    """Every minute the rule was looking at: (day, stock, minute, half the spread)."""
    k, c = B["cfg"]["idea"], B["cfg"]
    if k in ("k1", "k2"): return R.watched(d)
    if k in ("k5", "k6"): return R.waiting((d, (c["rule"][0], c["rule"][1] if k == "k5" else "any", 1.0)))
    day = R.load(d)
    if not day.n: return []
    i, t = R.times(k, day, 330 + cal.close_minute(d) - 5); ok = t < c.get("last", 720)
    if c.get("borrow_check") and len(i): R.W["lists"], R.W["yesterday"] = B["lists"], B["yesterday"]; ok &= R4.blocked_day((d, np.array([day.names[a] for a in i]), t)) == 0
    i, t = i[ok], t[ok]; return [(d, int(a), int(b), float(h)) for a, b, h in zip(i, t, R.half(day, i, t))] if len(i) else []


def chance(T, days, P, cfg):
    """1,000 runs that swap every trade for a random moment of the same year the rule was looking at. Returns their totals."""
    U = {}
    for L in P.imap(watched, days, chunksize=8):
        for u in L: U.setdefault(u[0][:4], []).append(u)
    k = cfg["idea"]; by = R.draws(T, U.get, lambda t: t["up"] if k in ("k5", "k6") else t["tg"] if k in ("k1", "k2") else cfg["exit"])
    if k in ("k1", "k2"): return sum(P.map(R.random_flush, [(d, r, cfg["slip"]) for d, r in by.items()], chunksize=4))
    return sum(P.map(R.random_bids, list(by.items()), chunksize=4)) if k in ("k5", "k6") else sum(P.map(R.random_moments, [(k, d, r) for d, r in by.items()], chunksize=4))


def show(T, days, tot, cfg):
    print(lab.line("after costs", lab.metrics(lab.compound(T), days)))
    for m in sorted({d[:7] for d in days}): print(lab.line("  " + m, lab.metrics(lab.compound([t for t in T if t["day"][:7] == m]), [d for d in days if d[:7] == m])))
    if not T: return
    print(lab.line("without its 5 best trades", lab.metrics(lab.compound(sorted(T, key=lambda t: -t["r"])[5:]), days))); s = lab.stretches(T, days); print("two-week stretches: %.0f%% of %d ended in profit, typical %+.2f%%, worst %+.1f%%" % (100 * s[0], s[3], 100 * s[1], 100 * s[2]))
    r = np.array([t["r"] for t in T]); real = r.sum(); print("random entries (%d runs): bot %+.1f%%, random mean %+.1f%%, 95th percentile %+.1f%%, bot beats %.1f%%" % (R.RUNS, 100 * real, 100 * tot.mean(), 100 * np.percentile(tot, 95), 100 * (tot < real).mean()))
    b = spy(days) if len(days) > 1 else None; print("buy and hold SPY with dividends: %+.1f%%, Sharpe %+.2f, worst drop %.1f%%" % (100 * b["ret"], b["sharpe"], 100 * b["maxdd"]))
    bs = np.random.default_rng(0).choice(r, (10000, len(r))).sum(1); print("95%% range for the true total, by resampling trades: %+.1f%% to %+.1f%%; chance the edge is zero or less: %.0f%%" % (*(100 * np.percentile(bs, [2.5, 97.5])), 100 * (bs <= 0).mean()))


def books(folder):
    """The final test's days, booked like paper days and marked as a practice run. Refuses before the test has run, and stops if a trade differs from it."""
    if not lab.holdout_open("small caps"): raise lab.HoldoutLocked("the final test hasn't run yet")
    import paper
    start(2026, True); want = pickle.load(open(lab.DATA + "/replay_final.pkl", "rb")); tr = paper.Trader(folder, B["cfg"], "practice", lambda *a: None); key = lambda t: (t["day"], t["s"], int(t["k"]), int(t["x"]), round(float(t["px"]), 4)); got = []
    for d in [d for d in R.sessions(True) if "2025" <= d <= LAST and d not in SKIP]: log, T = one_day(d, True); PS.save_charts(folder, d, F.movers(d) if T else {}, T); PS.book_day(tr, d, None, log, T); got += [key(t) for t in T]
    assert sorted(got) == sorted(map(key, want)), "not the final test's trades"; print("%d trades in %s, the same as in the final test. Whole shares, so the account ends at $%.2f" % (len(got), folder, tr.books[0].s["equity"]))


def once():
    if not lab.holdout_open("small caps"): raise lab.HoldoutLocked("the final test hasn't run yet")
    days = [d for d in R.sessions(True) if "2025" <= d <= LAST and d not in SKIP]; F0 = pickle.load(open(lab.DATA + "/replay_final.pkl", "rb")); k = lambda t: (t["day"], t["s"], int(t["k"]))
    with Pool(R.CPUS, start, (2026, True, True)) as P: T = [t for L in P.imap(one_day, days, chunksize=4) for t in L]
    pickle.dump(T, open(lab.DATA + "/replay_once.pkl", "wb")); print(lab.line("final test", lab.metrics(lab.compound(F0), days))); print(lab.line("every company once", lab.metrics(lab.compound(T), days)))
    for y in ("2025", "2026"): print(lab.line("  " + y, lab.metrics(lab.compound([t for t in T if t["day"][:4] == y]), [d for d in days if d[:4] == y])))
    A, B_ = {k(t): t for t in T}, {k(t): t for t in F0}; print("the same trades: %d of %d" % (len(set(A) & set(B_)), len(B_)))
    for name, x, O in (("only in the final test", set(B_) - set(A), B_), ("only with every company once", set(A) - set(B_), A)): print("%s: %s" % (name, ", ".join("%s %s %s %+.2f%%" % (d, PS.hm(m), s, 100 * O[(d, s, m)]["r"]) for d, s, m in sorted(x)) or "none"))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--books": return books(sys.argv[2])
    if sys.argv[1:] == ["--once"]: return once()
    if len(sys.argv) != 2: sys.exit(__doc__)
    cfg = PS.load_config(); final = sys.argv[1] == "--final"
    if final: lab.open_holdout("%s, config %s" % (cfg["idea"], cfg["id"]), "small caps, flush candle" if cfg["idea"] in ("k1", "k2") else "small caps"); y0, y1 = 2025, 2026          # one look each, as PROTOCOL.md says
    else: y0, y1 = map(int, sys.argv[1].split("-")); assert y1 < 2025, "2025 and 2026 need --final"
    days = [d for d in R.sessions(final) if str(y0) <= d[:4] <= str(y1) and d <= LAST and d not in SKIP]
    with Pool(R.CPUS, start, (y1 if final else 2024, final)) as P:
        T = [t for L in P.imap(one_day, days, chunksize=4) for t in L]
    with Pool(R.CPUS, start, (y1 if final else 2024, final)) as P: tot = chance(T, days, P, cfg) if T else None
    print("%s %s to %s, %d sessions, config %s: %s" % ("FINAL TEST" if final else "REPLAY", days[0], days[-1], len(days), cfg["id"], cfg["text"])); show(T, days, tot, cfg); pickle.dump(T, open("%s/replay_%s.pkl" % (lab.DATA, "final" if final else sys.argv[1]), "wb")); return T


if __name__ == "__main__": main()
