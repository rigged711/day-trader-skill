"""The best shorts in plain words: how do big gainers end the day, by how many of five warning signs they show? One look a stock and day, at 9:45 New York time, and again at 10:30. No model, no tuning: the signs are the ones the
model's best shorts had in common on 2018-2024, with round numbers.

  python3 warning_signs.py              2018-2024
  python3 warning_signs.py --final      January 2025 to December 24, 2026, only together with or after replay.py --final"""
import sys, warnings
from multiprocessing import Pool
import numpy as np
import coach as C, lab, market_calendar as cal, replay as RP, run_round3 as R
warnings.simplefilter("ignore")
N = {n: i for i, n in enumerate(C.NAMES)}; TIMES = {345: "9:45", 390: "10:30"}
SIGNS = (("up 80% or more on the day", lambda X: np.expm1(X[:, N["up"]]) >= 0.80),          # the model sees this one as a logarithm
         ("15% or more under the day's high", lambda X: X[:, N["from_high"]] <= -0.15), ("price under the 9 EMA", lambda X: X[:, N["vs_ema9"]] < 0),
         ("usually trades under $1 million a day", lambda X: X[:, N["usual_dollars"]] < 6), ("under 10 million shares exist", lambda X: X[:, N["shares"]] < 7))


def look(d):
    """For each stock on the list at those times: (signs, change to 15:55, highest price on the way). Entry at the open of the next minute, no costs."""
    m = R.moments(("k4", d))
    if m is None: return None
    k = np.isin(m["t"], list(TIMES)); day = R.load(d); end = 330 + cal.close_minute(d) - 5
    if not k.any(): return None
    S = np.stack([np.nan_to_num(f(m["X"][k]), nan=0).astype(bool) for _, f in SIGNS], 1); out = []
    for i, t in zip(m["i"][k], m["t"][k]):
        A = day.A[i]; e = A[t, 0]; last = A[t:end + 1]; last = last[last[:, 4] > 0]; c = A[end, 0] if A[end, 4] > 0 else last[-1, 3]; out.append((c / e - 1, last[:, 1].max() / e - 1))
    return S, np.array(out), m["t"][k], m["hf"][k]


def main():
    final = "--final" in sys.argv; days = [d for d in R.sessions(final) if ("2025" <= d <= RP.LAST and d not in RP.SKIP if final else d >= "2018")]
    if final and not lab.holdout_open("small caps"): sys.exit("2025-2026 is still closed: run replay.py --final first")
    if final:
        with Pool(R.CPUS, RP.start, (2026, True)) as P: L = [x for x in P.imap(look, days, chunksize=8) if x]
    else:
        with Pool(R.CPUS, R.init) as P: L = [x for x in P.imap(look, days, chunksize=8) if x]
    S, Y, t, hf = (np.concatenate([l[j] for l in L]) for j in range(4)); print("small caps up 30%%+ on 500,000+ shares, $1 to $20, %s to %s. Change from then to 15:55, before costs" % (days[0], days[-1]))
    for k, clock in TIMES.items():
        a = t == k; n = S[a].sum(1); y = Y[a]; print("\nat %s New York time: %d stock-days, average %+.1f%%, fell %.0f%%" % (clock, a.sum(), 100 * y[:, 0].mean(), 100 * (y[:, 0] < 0).mean()))
        for g in range(len(SIGNS) + 1):
            b = n == g
            if b.sum() >= 5: print("  %d signs   %5d stock-days   average change %+6.1f%%   middle %+6.1f%%   fell %3.0f%%   first rose 10%%+ from there %3.0f%%" % (g, b.sum(), 100 * y[b, 0].mean(), 100 * np.median(y[b, 0]), 100 * (y[b, 0] < 0).mean(), 100 * (y[b, 1] >= 0.10).mean()))
        for j, (name, _) in enumerate(SIGNS): b = S[a][:, j]; print("  %-40s yes: %+5.1f%% (%d)   no: %+5.1f%% (%d)" % (name, 100 * y[b, 0].mean(), b.sum(), 100 * y[~b, 0].mean(), (~b).sum()))


if __name__ == "__main__": main()
