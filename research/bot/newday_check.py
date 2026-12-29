"""Does the paper account see the same day as the backtest? Builds past days with newday.py, live sources and all, and compares them with the stored test data, the 31 signs from his articles included: python3 newday_check.py 2024-03-05 2021-06-09"""
import pickle, sys, time
import numpy as np
import coach as C, data_fetch as F, flush as FL, lab, newday, run_round3 as R, run_round7 as Z, signs as SG

Z.init(); who = R.W["who"]
for d in sys.argv[1:]:
    if d >= lab.HOLDOUT: raise lab.HoldoutLocked(d)
    y = d[:4]; T = np.load("%s/table/%s.npy" % (F.D, y)); T = T[T["d"] == d]; t = time.time(); U = {str(s): bool(e) for s, e in zip(T["s"], T["etf"])}
    x = newday.build(d, U, {s: who.get((s, y)) or who.get((s, str(int(y) - 1))) for s in U if (who.get((s, y)) or who.get((s, str(int(y) - 1))))}, signs=True, asof=y + "-07-01"); M = F.movers(d); both = sorted(set(M) & set(x["X"]))
    A, B = FL.Day(d, {s: M[s] for s in both}), FL.Day(d, {s: x["X"][s] for s in both}); want = R.facts(d, A); R.W["new"] = {}; filed = {s: R.FI.known(x["filed"][s], d, R.FI.minute(R.W["prev"][d], 330 + R.cal.close_minute(R.W["prev"][d]))) for s in both}; got = C.facts(B, x["daily"], x["heat"], filed)
    q = A.q; same = np.isclose(want[q], got[q], rtol=1e-3, atol=1e-5, equal_nan=True); off = {n: "%.1f%%" % (100 * (1 - same[:, i].mean())) for i, n in enumerate(C.NAMES) if not same[:, i].all()}
    print("%s: %d stocks in the test data, %d built now, %d in both; candles identical: %s; facts equal in %.2f%% of %d cells (%.0f s)" % (d, len(M), len(x["X"]), len(both), np.array_equal(A.A, B.A, equal_nan=True), 100 * same.mean(), same.size, time.time() - t)); print("   only in one: %s; facts that differ somewhere: %s" % (sorted(set(M) ^ set(x["X"])), off))
    want, got = Z.signs(d, A)[q], SG.signs(B, d, x["past"], {s: (np.nan, x["fails"].get(s)) for s in both}, R.W["b"])[q]; same = np.isclose(want, got, rtol=1e-3, atol=1e-5, equal_nan=True)
    print("   his signs: equal in %.2f%% of %d cells; signs that differ somewhere: %s" % (100 * same.mean(), same.size, {n: "%.1f%%" % (100 * (1 - same[:, i].mean())) for i, n in enumerate(SG.NAMES) if not same[:, i].all()}), flush=True)
