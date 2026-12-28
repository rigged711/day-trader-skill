"""What separated the better night-plan trades from the worse ones? Ten things known by the open, picked before looking (PROTOCOL.md, round 5): python3 night_signs.py
Also: does it matter that the page draws the stop and target from the buy line, while the test measured them from the price paid?
Every trade of N1's version "up 20%, stop 10%, sell at 1.5 times the risk", 2016-2024, after costs. The result is per dollar at risk: +0.10 means 10 cents made for each dollar risked."""
import pickle
import numpy as np
import lab, market_calendar as cal, run_small as R, smallcaps as C
from stocks import O4

VERSION = (1.2, 0.10, 1.5)


def rows():
    """[(result per dollar at risk, {sign: yes or no})] for every trade."""
    W = pickle.load(open(lab.DATA + "/n1.pkl", "rb"))["R"][VERSION]; R.init("n1"); sess = [str(d) for d in np.load(lab.DATA + "/idx/SPY.npz")["days"]]; ix = {d: i for i, d in enumerate(sess)}; need = sorted({t["s"] for t in W} | {"SPY"}); H = {}
    for y in range(2015, 2025):
        try: T = np.load("%s/table/%d.npy" % (lab.DATA, y))
        except FileNotFoundError: continue
        T = T[np.isin(T["s"], need)]
        for s in np.unique(T["s"]): H[(str(s), y)] = {str(r["d"]): r for r in T[T["s"] == s]}
    day = lambda s, d: H.get((s, int(d[:4])), {}).get(d)
    def split(s, d):                                                         # adjusted over raw price falls when a company turns 10 old shares into 1 new one
        y, back = int(d[:4]), sess[max(ix[d] - 250, 0)]; L = [[float(r["f"]) for k, r in sorted(H.get((s, q), {}).items()) if back <= k < d] for q in (y - 1, y)]; return any(f and max(f) >= 1.5 * f[-1] for f in L)
    out = []
    for t in W:
        d, s = t["day"], t["s"]; y1, y2 = sess[ix[d] - 1], sess[ix[d] - 2]; x = next(p for p in R.load("n1", d) if p["s"] == s); a, b, spy = day(s, y1), day(s, y2), day("SPY", y1)
        out.append((t["r"] / (t["w"] * VERSION[1]), {"up 80%+ yesterday": x["up"] >= 1.8, "usually under $1 million a day": a["dv14"] < 1e6, "under $5": t["e"] < 5, "$50 million+ traded yesterday": x["ydv"] >= 5e7, "closed within 5% of the high": a["c"] >= 0.95 * a["h"],
                                                       "up on the day before that too": b is not None and b["c"] > b["pc"], "a reverse split in the last year": split(s, d), "opens over yesterday's close": x["A"][O4, 0] > x["pc"],
                                                       "passes the line in the first 15 minutes": t["k"] < O4 + 15, "SPY was up yesterday": spy["c"] > spy["pc"]}))
    return out


def drawn():
    """The same trades with the stop and target where the page draws them, and what they made before costs: [(result per dollar at risk, before costs)]."""
    W = pickle.load(open(lab.DATA + "/n1.pkl", "rb"))["R"][VERSION]; R.init("n1"); out = []
    for t in W:
        x = next(p for p in R.load("n1", t["day"]) if p["s"] == t["s"]); u = C.night(x, *VERSION[1:], cal.close_minute(t["day"]) - 10, drawn=True); out.append((u["r"] / (u["w"] * VERSION[1]), (u["r"] / u["w"] + u["cost"]) / VERSION[1]))
    return np.array(out)


def table(L):
    r = np.array([q for q, _ in L]); out = [head(r), "%-42s %-16s  %-16s  gap in standard errors" % ("sign", "yes", "no")]
    for k in L[0][1]:
        m = np.array([bool(z[k]) for _, z in L]); a, b = r[m], r[~m]; g = (a.mean() - b.mean()) / (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** 0.5
        out.append("%-42s %+.3f (%4d)     %+.3f (%4d)     %+.1f  %s" % (k, a.mean(), len(a), b.mean(), len(b), g, "better" if g >= 3 else "worse" if g <= -3 else "can't tell"))
    return "\n".join(out)


def head(r): return "%d trades: %+.3f per dollar at risk (+/- %.3f), %.0f%% won" % (len(r), r.mean(), r.std(ddof=1) / len(r) ** 0.5, 100 * (r > 0).mean())


if __name__ == "__main__": D = drawn(); print("As tested\n%s\n\nWith the stop and target drawn the evening before\n%s\n  without fees and spread: %s" % (table(rows()), head(D[:, 0]), head(D[:, 1])))
