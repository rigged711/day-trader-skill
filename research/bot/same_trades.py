"""Does the paper account's own code make the trades of the backtest? Runs round 4's version for one tuning year the way the paper account will (same model as the backtest had for that year) and compares trade by trade.

  python3 same_trades.py 2024 "top 2%" "until 11:00" 2R          needs run_round3.py k4 and run_round4.py f1 first
  python3 same_trades.py live 2026-06-09 2026-10-01         after the final test: those days built from scratch, exactly like a new paper day, against the final test's trades (downloads, needs the data keys)"""
import json, os, pickle, sys, time, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, freeze as Z, lab, paper_small as PS, replay as RP, run_round3 as R, run_round4 as R4
warnings.simplefilter("ignore")


def live(days):
    import newday
    if not lab.holdout_open("small caps"): raise lab.HoldoutLocked("the final test hasn't run yet")
    cfg = PS.load_config(); P = PS.coach(cfg); final = pickle.load(open(lab.DATA + "/replay_final.pkl", "rb")); show = lambda t: "%s short %.4f at %s, out %.4f at %s, %+.4f%% of the account" % (t["s"], t["e"], PS.hm(t["k"]), t["px"], PS.hm(t["x"]), 100 * t["r"]); same = 0
    for d in days:
        t = time.time(); x = newday.build(d, shorts=True); day = PS.prepare(d, x); log, got = PS.signals(cfg, d, day, P); by = lambda L: sorted(show(t) for t in L); a, b = by(got), by([t for t in final if t["day"] == d]); same += a == b
        print("%s: built in %.0f s, %s\n  %s" % (d, time.time() - t, "SAME as the final test" if a == b else "DIFFERENT, the final test had %s" % (b or "no trade"), "\n  ".join(a) or "no trade: " + log[0][2]), flush=True)
    print("%d of %d days are identical" % (same, len(days)))


def main():
    if sys.argv[1] == "live": return live(sys.argv[2:])
    y, v = int(sys.argv[1]), tuple(sys.argv[2:]); top = int(v[0][4:-1]); folder = lab.DATA + "/same"; os.makedirs(folder, exist_ok=True)
    X, res, year, use = Z.lessons("k4", v[2]); a, b = use & (year < y), use & (year < y - 1); need = float(np.percentile(C.expect(C.learn(X[b], res[b], 200), X[year == y - 1]), 100 - top)); np.savez_compressed(folder + "/coach.npz", **C.pack(C.learn(X[a], res[a], 200)))
    cfg = dict(account=25000, idea="k4", rule=v[0], exit=v[2], need=need, slip=0.0, coach=folder + "/coach.npz", sides="short", text="", note="", last=R4.LASTS[v[1]], borrow_check=True)
    with open(folder + "/cfg.json", "w") as f: json.dump(cfg, f)
    load = PS.load_config; PS.load_config = lambda path=folder + "/cfg.json": load(path); days = [d for d in R.sessions() if d[:4] == str(y)]
    with Pool(R.CPUS, RP.start, (2024, False)) as P: T = [t for L in P.imap(RP.one_day, days, chunksize=4) for t in L]
    B = [t for t in pickle.load(open(lab.DATA + "/f1.pkl", "rb"))["R"][v] if t["day"][:4] == str(y)]; key = lambda t: (t["day"], t["s"], int(t["k"])); A, B = {key(t): t for t in T}, {key(t): t for t in B}; both = sorted(set(A) & set(B))
    same = [k for k in both if A[k]["x"] == B[k]["x"] and abs(A[k]["e"] - B[k]["e"]) < 1e-4 and abs(A[k]["px"] - B[k]["px"]) < 1e-4 and abs(A[k]["r"] - B[k]["r"]) < 1e-6]
    print("%d, %s: backtest %d trades, paper account's code %d. In both: %d, of those identical in time, prices and result: %d" % (y, " ".join(v), len(B), len(A), len(both), len(same)))
    for name, x, O in (("only in the backtest", set(B) - set(A), B), ("only in the paper code", set(A) - set(B), A)): print("  %s:" % name, sorted(x)[:8])
    print("  different:", [(k, {f: (round(float(A[k][f]), 5), round(float(B[k][f]), 5)) for f in ("x", "e", "px", "r")}) for k in both if k not in same][:5]); print("  sum of results: backtest %+.3f%%, paper code %+.3f%%" % (100 * sum(t["r"] for t in B.values()), 100 * sum(t["r"] for t in A.values())))


if __name__ == "__main__": main()
