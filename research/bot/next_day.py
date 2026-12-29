"""How far small caps got the day after a big jump: plain counts for the evening page. Daily bars, 2016-2024, delisted stocks included.
  python3 next_day.py > results/next_day.txt"""
import os
from multiprocessing import Pool
import numpy as np
import lab

JUMPS = (20, 50); HERE = os.path.dirname(os.path.abspath(__file__))


def pairs(T, sess):
    """[(next day's high over the jump day's close, the jump)] for every stock that closed up 20%+ on 1 million+ shares and was a small cap the next morning. T: one year's table, sess: {session: number}."""
    s = np.array(T["s"]); hot = (np.array(T["c"]) >= 1.2 * np.array(T["pc"])) & (np.array(T["v"]) >= 1e6); T = np.array(T[np.isin(s, np.unique(s[hot]))]); T = T[np.isin(T["d"], list(sess))]; T = T[np.lexsort((T["d"], T["s"]))]; t = np.array([sess[d] for d in T["d"]]); a, b = T[:-1], T[1:]
    ok = (a["s"] == b["s"]) & (np.diff(t) == 1) & (a["v"] >= 1e6) & (b["v"] > 0) & (a["c"] >= 1.2 * a["pc"]) & (b["rawpc"] >= 1) & (b["rawpc"] <= 20) & (b["dv14"] < 1e8) & (b["n"] >= 10) & ~b["etf"]; return np.stack([b["h"][ok] / b["pc"][ok], a["c"][ok] / a["pc"][ok]], 1).astype(float)


def year(y):
    return pairs(np.load("%s/table/%d.npy" % (lab.DATA, y), mmap_mode="r"), {str(d): i for i, d in enumerate(np.load(lab.DATA + "/idx/SPY.npz")["days"])})


def table(A):
    """The counts as text: one row for every percent over the close."""
    G = [A[A[:, 1] >= 1 + j / 100, 0] for j in JUMPS]; out = ["Small caps ($1 to $20, no funds, under $100 million a day) the day after they closed up on 1 million+ shares, 2016-2024: how many of 100 got at least this far over that close."] + ["jump of %d%%+: %d days" % (j, len(g)) for j, g in zip(JUMPS, G)] + ["over the close" + "".join("%10s" % ("%d%%+" % j) for j in JUMPS)]
    return "\n".join(out + ["%13d%%" % x + "".join("%10.2f" % (100 * float((g >= 1 + x / 100 - 1e-9).mean())) for g in G) for x in range(0, 301)])


def read(text=None):
    """({jump: days}, {jump: [of 100, for 0%, 1%, 2% and so on over the close]})"""
    L = (text or open(os.path.join(HERE, "results", "next_day.txt")).read()).splitlines(); n = {int(x.split("%")[0].split()[-1]): int(x.split(":")[1].split()[0]) for x in L if x.startswith("jump")}; rows = [x.split() for x in L if x.strip()[:1].isdigit() and "%" in x.split()[0]]; return n, {j: [float(r[1 + i]) for r in rows] for i, j in enumerate(JUMPS)}


def chance(T, jump, over):
    """Of 100 stocks that closed up `jump` (0.6 is 60%), how many got `over` above that close the next day, or None if the jump was under 20%."""
    j = max([j for j in JUMPS if 100 * jump >= j - 1e-6], default=None); return None if j is None else float(np.interp(100 * over, range(len(T[j])), T[j]))


if __name__ == "__main__":
    with Pool(3) as p: print(table(np.concatenate(p.map(year, range(2016, 2025), chunksize=1))))
