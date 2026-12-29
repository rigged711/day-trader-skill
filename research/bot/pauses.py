"""Trading pauses (halts) as the candles show them, and what the bid-ask spread looks like right after one. Read only.
A stock that moves too far too fast is paused for five minutes (limit up, limit down). On 1-minute candles that is four or more minutes in a row without a trade in a stock that was busy just before.

  python3 pauses.py check 5        5 random days a year against Nasdaq's own list of halts (downloads)
  python3 pauses.py spread 200     the real spread after 200 random pauses -> results/pause_spread.txt (downloads, needs ALPACA_HDR)"""
import collections, datetime, pickle, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
import numpy as np
import data_fetch as F, lab, market_calendar as cal, run_round3 as R

OPEN, SILENT, BUSY, MONEY, LONG = 330, 4, 5, 1e5, 60            # minutes from 4:00 ET; at least 4 silent minutes, after 5 of the 6 before had trades and $100,000 changed hands in the last 5; at most an hour
FEED = "https://www.nasdaqtrader.com/rss.aspx?feed=tradehalts&haltdate=%s"


def pauses(v, c, end):
    """[(last minute with trades, first minute with trades after it, move over the 5 minutes before)] of one stock. A pause is only known at its second number, when trading is back."""
    on = np.asarray(v[:end]) > 0; x = np.nonzero(np.diff(np.concatenate([[True], on[OPEN + 1:], [True]]).astype(np.int8)))[0].reshape(-1, 2) + OPEN + 1; out = []          # where each silence starts and ends
    for a, t in x.tolist():
        if t < end and SILENT <= t - a <= LONG and on[a - 6:a].sum() >= BUSY and float((v[a - 5:a] * c[a - 5:a]).sum()) >= MONEY: out.append((a - 1, t, float(c[a - 1] / c[a - 6] - 1)))
    return out


def on_list(day, i, end):
    """The pauses that hit a stock while it was on the list (up 30%+, $1 to $20, 500,000+ shares)."""
    return [p for p in pauses(day.v[i], day.c[i], end) if day.q[i, p[0] + 1]]


def seen(d):
    day = R.load(d); return [(d, day.names[i], a, t, move) for i in range(day.n) for a, t, move in on_list(day, i, 330 + cal.close_minute(d))]


def everything():
    with Pool(R.CPUS) as P: return [x for l in P.imap(seen, R.sessions(), chunksize=16) for x in l]


def official(d, tries=8):
    """[(ticker, code, minute it stopped, minute it traded again or None)] from Nasdaq's list for one day. The site sometimes answers with an empty list for a day that has one: that is asked again and never counts as "no halts"."""
    g = lambda k, i: (re.search("<ndaq:%s>([^<]*)" % k, i) or [None, ""])[1].strip(); m = lambda s: (int(s[:2]) - 4) * 60 + int(s[3:5]) if s else None
    for a in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(FEED % (d[5:7] + d[8:] + d[:4]), headers={"User-Agent": "day-trader-skill research"}), timeout=40).read().decode("utf-8-sig")
            if "<item>" in b: return [(g("IssueSymbol", i), g("ReasonCode", i), m(g("HaltTime", i)), m(g("ResumptionTradeTime", i))) for i in b.split("<item>")[1:]]
        except OSError: pass
        time.sleep(1.5 * (a + 1))
    raise RuntimeError("no list of halts from Nasdaq for " + d)


def check(n=5):
    by = collections.defaultdict(list); rng = np.random.default_rng(3)
    for x in everything(): by[x[0]].append(x)
    days = [D[i] for y in range(2016, 2025) for D in [sorted(d for d in by if d[:4] == str(y))] for i in sorted(rng.permutation(len(D))[:int(n)])]; hit = same = total = 0
    with ThreadPoolExecutor(3) as P: lists = dict(zip(days, P.map(official, days)))
    for d in days:
        L = lists[d]
        for _, s, a, t, _ in by[d]: x = [o for o in L if o[0] == s and o[2] is not None and abs(o[2] - a) <= 1]; total += 1; hit += bool(x); same += bool(x) and x[0][3] == t
    print("pauses in the candles on %d random days: %d. On Nasdaq's list, stopped within a minute of it: %d. Trading again in the same minute: %d" % (len(days), total, hit, same))


AFTER = (5, 30, 60, 180, 600, 1800)
def spread(n=200, seed=7):
    """Half the spread as a share of the price at each of AFTER seconds after the first trade, against the usual spread for that price and activity."""
    L = everything(); rng = np.random.default_rng(seed); L = [L[i] for i in sorted(rng.permutation(len(L))[:int(n)])]; ts = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S.%fZ"); R.init()
    def one(x):
        d, s, _, t, _ = x; t0 = datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(4, 0), F.ET).astimezone(datetime.timezone.utc) + datetime.timedelta(minutes=t); q = "%s-07-01" % d[:4]
        a = F.get("/v2/stocks/%s/trades" % s, start=ts(t0), end=ts(t0 + datetime.timedelta(minutes=1)), limit=1, feed="sip", asof=q).get("trades") or []
        if not a: return None
        first = datetime.datetime.fromisoformat(a[0]["t"][:19] + "+00:00"); out = []
        for k in AFTER:
            b = F.get("/v2/stocks/%s/quotes" % s, start=ts(first), end=ts(first + datetime.timedelta(seconds=k)), limit=1, sort="desc", feed="sip", asof=q).get("quotes") or []; out.append((b[0]["ap"] - b[0]["bp"]) / (b[0]["ap"] + b[0]["bp"]) if b and b[0]["ap"] > b[0]["bp"] > 0 else np.nan)
        return out
    with ThreadPoolExecutor(8) as P: Q = list(P.map(one, L))
    pickle.dump((L, Q), open(lab.DATA + "/pause_spread.pkl", "wb")); table()


def table():
    """The saved quotes as a table. "usual" is the usual spread for the price and activity in the last minute before the pause."""
    R.init(); L, Q = pickle.load(open(lab.DATA + "/pause_spread.pkl", "rb")); rows = []
    for (d, s, a, _, _), q in zip(L, Q):
        if q is not None: day = R.load(d); rows.append(q + [float(R.half(day, [day.names.index(s)], [a + 1])[0])])
    A = np.array(rows, float); u = A[:, -1]; out = ["half the bid-ask spread as % of the price after a trading pause, 2016-2024", "%d of %d random pauses had quotes" % (len(A), len(L)), "%-28s %6s %8s %8s %8s %8s" % ("after the first trade", "n", "typical", "average", "usual", "times")]
    for j, k in enumerate(AFTER):
        x = A[:, j]; ok = np.isfinite(x) & (x < 0.25); out.append("%-28s %6d %7.2f%% %7.2f%% %7.2f%% %8.1f" % ("%d seconds" % k if k < 60 else "%d minute%s" % (k // 60, "s" * (k > 60)), ok.sum(), 100 * np.median(x[ok]), 100 * x[ok].mean(), 100 * u[ok].mean(), x[ok].mean() / u[ok].mean()))
    open(lab.HERE + "/results/pause_spread.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
