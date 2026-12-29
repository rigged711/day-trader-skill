"""Every version ever tested, straight from the saved outputs: python3 versions.py writes VERSIONS.md from results/*.txt (a test checks that the two still agree)."""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "VERSIONS.md")
LINE = re.compile(r"(.+?)\s+n=\s*(\d+) net \$\s*(-?\d+) \(\s*([+-][\d.]+)%,\s*([+-][\d.]+|[+-]?nan)%/yr\) win\s+(\d+)% .*? PF ([\d.]+|inf) maxDD\s+(-?[\d.]+)%")
ROUNDS = (("Round 1: any stock or fund, 2016-2024", (("s1", "S1. Index breakout", "band, fund, sides, minutes"), ("s2", "S2. Opening-range breakout", "stocks a day, stop, sides"), ("s3", "S3. Gapper short", "gap, minimum price, exit"), ("s4", "S4. Momentum's A+ long", "gap, VWAP rule, target"), ("s5", "S5. Gap reversal", "stocks a side, gap, sides"))),
          ("Round 2: small caps, 2016-2024", (("c1", "C1. Afternoon breakout", "start, distance from the high, exit"), ("c2", "C2. Day two", "up yesterday, breakout of, exit"), ("c3", "C3. Panic bounce", "drop, time, exit"), ("c4", "C4. First red day (short)", "run, open, exit"), ("c5", "C5. Small-cap index breakout", "band, fund, sides, minutes"))),
          ("Round 3: Momentum's way, small caps, 2018-2024 (K1 from 2016)", (("k1", "K1. Flush candle", "support, stocks, exit"), ("k2", "K2. The model picks the flush candles", "which ones, exit"), ("k3", "K3. The model buys at any minute", "which ones, exit"), ("k4", "K4. The model shorts", "which ones, exit"), ("k5", "K5. Waiting bid", "ranges under the price, stocks, target"), ("k6", "K6. The model places the bids", "ranges under the price, target, which ones"))),
          ("Round 4: the model's best shorts, small caps, 2018-2024", (("f1", "F1. Best shorts that can probably be borrowed", "scores, last entry, exit"),)),
          ("Round 5: a plan drawn the night before, small caps, 2016-2024", (("n1", "N1. The night plan", "up yesterday, stop, target"),)),
          ("Round 6: Momentum's way from his own articles, small caps, 2016-2024", (("h1", "H1. His way after the bell", "setup, room, exit"),)),
          ("Round 7: what the rest of his articles add, small caps, 2016-2024 (M4 and M5 from 2018)", (("m1", "M1. After a pause", "paused on the way, entry, exit"), ("m2", "M2. The wick", "chart, stocks, exit"), ("m3", "M3. The failed bounce (short)", "volume, stop, exit"),
                                                                                                       ("m4", "M4. The best shorts, second edition", "score, first entry, scores"), ("m5", "M5. Waiting bids, second edition", "ranges under the price, target, scores"))),
          ("Round 8: the plans he names each evening, small caps, 2016-2024", (("n2", "N2. Break, dip, hold", "stop, exit"),)))


def rows(text):
    """[(version, trades, net, a year, win, profit factor, worst drop, made money)] from one saved output."""
    a = text.index("EVERY VERSION"); b = re.search(r"\n\n|\nWALK-FORWARD", text[a:]); out = []
    for l in text[a:a + b.start()].splitlines()[1:]:
        m = LINE.match(l)
        if m: v, n, net, _, yr, win, pf, dd = m.groups(); net = int(net); out.append((v.strip(), "{:,}".format(int(n)), ("+" if net >= 0 else "-") + "${:,}".format(abs(net)), "-100.0%" if (net, yr) == (-25000, "+0.0") else yr + "%", win + "%", pf, dd + "%", net > 0))
    return out


def page(folder=os.path.join(HERE, "results")):
    total = made = ideas = 0; body = []
    for title, L in ROUNDS:
        body += ["", "## " + title]
        for k, name, what in L:
            p = os.path.join(folder, k + ".txt")
            if not os.path.exists(p): body += ["", "**%s**: not run yet" % name]; continue
            R = rows(open(p).read()); up = sum(r[-1] for r in R); total += len(R); made += up; ideas += 1
            body += ["", "**%s** (%s): %d versions, %d made money ([output](results/%s.txt))" % (name, what, len(R), up, k), "", "| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |", "|---|---|---|---|---|---|---|"] + ["| " + " | ".join(r[:-1]) + " |" for r in R]
    return "\n".join(["# Every version tested", "", "%d ideas, %d versions, %d of them made money. Costs included. $25,000 start, at most 0.5%% of the account at risk on a trade." % (ideas, total, made), "", "These are the tuning years, where every version was tried, so the best ones look better than they are. What counts is in [REPORT.md](REPORT.md).", "Made by `python3 versions.py` from the saved outputs."] + body) + "\n"


if __name__ == "__main__":
    with open(OUT, "w") as f: f.write(page())
    print("wrote", OUT, open(OUT).read().splitlines()[2])
