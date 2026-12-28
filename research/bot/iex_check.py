"""Does the free real-time feed (IEX, a slice of the market) give the same signals as the full market (SIP)? S1 on both, on tuning
days only. Fills use full-market prices either way."""
import os, sys, warnings
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import feed as F, lab, s1_noise as s1
warnings.simplefilter("ignore")
def main(d0="2023-07-01", d1="2024-12-31"):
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
            print("%s %s %d min: full market %d trades %+.2f%%, IEX %d trades %+.2f%%, same entry %d (%.0f%%), same exit too %d; empty IEX minutes %d"
                  % (sym, v[2], v[3], len(sip), 100 * sum(t["r"] for t in sip.values()), len(iex), 100 * sum(t["r"] for t in iex.values()), len(both), 100 * len(both) / max(len(sip), 1), sum(sip[k]["x"] == iex[k]["x"] for k in both), gaps))
if __name__ == "__main__": main(*sys.argv[1:])
