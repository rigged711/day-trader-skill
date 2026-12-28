"""Does the free real-time feed (IEX, a slice of the market) give the same signals as the full market (SIP)? S1 on both, on tuning
days only. Fills use full-market prices either way."""
import os, sys, warnings
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import feed as F, lab, s1_noise as s1
warnings.simplefilter("ignore")
def main(d0="2023-07-01", d1="2024-12-31"):
    pool = {}                                                                                 # {day: [trades, IEX result minus full-market result, trades in both]} over the paper test's books
    for sym in ("QQQ", "SPY"):
        d, B = s1.load(sym); d = [str(x) for x in d]; P = s1.prepare(B); idx = [i for i, x in enumerate(d) if d0 <= x <= d1]
        ch = [idx[i:i + 20] for i in range(0, len(idx), 20)]
        with ThreadPoolExecutor(4) as p: got = {k: v for x in p.map(lambda c: F.day_bars(sym, [d[i] for i in c], "iex"), ch) for k, v in x.items()}
        X = B.copy(); gaps = 0
        for i in idx:
            a = got[d[i]]; gaps += int(np.isnan(a[:s1.cal.close_minute(d[i]), 3]).sum()); X[i] = s1.fill_forward(a[None], [d[i]])[0] if not np.isnan(a[0, 3]) else np.nan
        for v in ((1.0, sym, "both", 30), (1.0, sym, "long", 60)):
            full = [t for i in idx for t in s1.day_trades(B[i], P["o"][i], P["pc"][i], P["noise"][i], P["atr"][i], P["vwap"][i], P["last"][i], v[0], v[2], v[3])]
            sip = {}; iex = {}
            for i in idx:
                if np.isnan(X[i, 0, 0]): continue
                Q = X[i]; tp = Q[:, 1:4].mean(1); vol = np.nan_to_num(Q[:, 4]); vw = np.cumsum(np.nan_to_num(tp) * vol) / np.maximum(np.cumsum(vol), 1)
                M = Q.copy(); M[:, 0] = B[i][:, 0]; M[:, 1:3] = B[i][:, 1:3]                  # signals from IEX closes and VWAP, fills and stops from the full market
                for t in s1.day_trades(B[i], P["o"][i], P["pc"][i], P["noise"][i], P["atr"][i], P["vwap"][i], P["last"][i], v[0], v[2], v[3]): sip[(d[i], t["k"], t["side"])] = t
                for t in s1.day_trades(M, Q[0, 0], P["pc"][i], P["noise"][i], P["atr"][i], vw, P["last"][i], v[0], v[2], v[3]): iex[(d[i], t["k"], t["side"])] = t
            both = set(sip) & set(iex)
            if v in ((1.0, "QQQ", "long", 60), (1.0, "QQQ", "both", 30), (1.0, "SPY", "both", 30)):
                for i in idx:
                    p = pool.setdefault(d[i], [0, 0.0, 0]); a = [t["r"] for k, t in iex.items() if k[0] == d[i]]; b = [t["r"] for k, t in sip.items() if k[0] == d[i]]
                    p[0] += max(len(a), len(b)); p[1] += 100 * (sum(a) - sum(b)); p[2] += sum(k[0] == d[i] for k in both)
            print("%s %s %d min: full market %d trades %+.2f%%, IEX %d trades %+.2f%%, same entry %d (%.0f%%), same exit too %d; empty IEX minutes %d"
                  % (sym, v[2], v[3], len(sip), 100 * sum(t["r"] for t in sip.values()), len(iex), 100 * sum(t["r"] for t in iex.values()), len(both), 100 * len(both) / max(len(sip), 1), sum(sip[k]["x"] == iex[k]["x"] for k in both), gaps))
    rng = np.random.default_rng(0); L = np.array(list(pool.values())); out = []
    for _ in range(20000):
        x = np.zeros(3)
        while x[0] < 100: x += L[rng.integers(len(L))]
        out.append((x[1] / x[0], 100 * x[2] / x[0]))
    q = np.percentile(out, [1, 5, 50, 95], axis=0); print("\n100-trade stretches of the paper test's three books, IEX signals against the full market:")
    print("  %% of the account a trade: 1st pct %+.4f, 5th %+.4f, middle %+.4f, 95th %+.4f\n  same entries: 1st pct %.0f%%, 5th %.0f%%, middle %.0f%%" % (*q[:, 0], *q[:3, 1]))
if __name__ == "__main__": main(*sys.argv[1:])
