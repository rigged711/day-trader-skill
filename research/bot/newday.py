"""One new day for the small-cap paper account, built with the same functions as the test data. The free full-market data is 15 minutes late, so this runs after the close or the next morning.

  python3 newday.py 2026-12-29           -> days/2026-12-29.pkl in the paper folder: the day's big gainers, their 1-minute candles, and what the daily charts and SEC filings said before the open

Tickers come from the exchange's own list (nasdaqtrader.com), prices from Alpaca, shares outstanding from the SEC. Read only: there is no broker login and no order code here."""
import csv, datetime, json, os, pickle, sys, urllib.request
import numpy as np
import data_fetch as F, filings as FI, flush as FL, market_calendar as cal, regsho, shares as SH

LIST = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt"; BACK = 9            # sessions of movers to look back on (the coach uses five)


def tickers(text=None):
    """{ticker: is it a fund} for everything listed today, test symbols and dotted tickers left out."""
    text = text or SH.web(LIST).decode("latin1"); out = {}
    for r in csv.DictReader(text.splitlines(), delimiter="|"):
        s = r.get("Symbol") or ""
        if r.get("Test Issue") == "N" and s.isalpha() and s.isupper() and len(s) <= 5: out[s] = r["ETF"] == "Y" or bool(F.ETF.search(r["Security Name"]))
    if len(out) < 5000: raise RuntimeError("the exchange's ticker list looks wrong: only %d tickers" % len(out))
    return out


def until(d, now=None):
    """Where a request for daily bars up to day d has to end. The free plan refuses anything that reaches into the last 15 minutes, so on the day itself that's 16 minutes ago. By then the day's bar is there, closing auction included."""
    t = (now or datetime.datetime.now(datetime.timezone.utc)) - datetime.timedelta(minutes=16); return d if d < t.astimezone(F.ET).date().isoformat() else t.strftime("%Y-%m-%dT%H:%M:%SZ")


def daily(syms, d0, d1, adj, **kw):
    out = {}; syms = sorted(syms); n = 400 if d0 >= (datetime.date.fromisoformat(d1) - datetime.timedelta(days=40)).isoformat() else 150; d1 = until(d1)          # an answer holds 10,000 bars
    with F.ThreadPoolExecutor(8) as P:
        for r in P.map(lambda c: F.bars(c, "1Day", d0, d1, adj=adj, **kw), [syms[i:i + n] for i in range(0, len(syms), n)]):
            for s, b in r.items(): out[s] = [(x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"], x.get("vw", 0)) for x in b]
    return out


def covers(d):
    """{company: {date on the cover page: shares outstanding}} from the SEC's quarterly tables, the source the test used. They hold one report a quarter for each company, so a few newer reports are missing, as in the test."""
    out = {}; n = int(d[:4]) * 4 + (int(d[5:7]) - 1) // 3
    for k in range(n - 5, n + 1):
        b = SH.web("https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY%dQ%dI.json" % (k // 4, k % 4 + 1))
        for r in json.loads(b)["data"] if b else []: out.setdefault(r["cik"], {})[r["end"]] = r["val"]
    if len(out) < 1000: raise RuntimeError("the SEC's tables of shares outstanding look wrong: only %d companies" % len(out))
    return out


def shares_now(rep, d, f_of):
    """Shares outstanding on the last cover page dated at least 10 days before d, adjusted for splits since. NaN when unknown."""
    day = datetime.date.fromisoformat(d); past = [e for e in rep or () if e <= (day - datetime.timedelta(days=10)).isoformat()]
    if not past or (day - datetime.date.fromisoformat(max(past))).days > 400: return np.nan
    q = f_of(max(past)); return rep[max(past)] * f_of(d) / q if q else np.nan


def companies(now=None, table=None):
    """{ticker: the SEC's company number}, as in the test. The test went by company names and found about 7 in 10, so a stock it couldn't place stays unknown here too (paper_small_companies.csv).
    Only tickers that are newer than that list are looked up in the SEC's own."""
    now = now or {x["ticker"]: x["cik_str"] for x in json.loads(SH.web("https://www.sec.gov/files/company_tickers.json")).values()}; test = dict(ln.split(",") for ln in open(table or SH.COMPANIES).read().split()[1:])
    return {**{s: c for s, c in now.items() if s not in test}, **{s: int(c) for s, c in test.items() if c}}


def build(d, universe=None, ciks=None, tape=False, shorts=False, known=None, signs=False, **kw):
    """dict(X: {ticker: dict(row, bars)}, daily: {ticker: FACTS}, heat: (yesterday's movers, how they held, the same over five days), filed: {ticker: SEC filings}, prints: the trades of every minute that
    may hold a flush candle, only with tape=True, yesterday: {ticker: (yesterday's low, the close before it)}, threshold: tickers on Nasdaq's list of the evening before, only with shorts=True, own: this day's gainers, for the days after it,
    past: {ticker: its own past from the daily chart} and fails: {ticker: undelivered shares}, only with signs=True, made: which of these were asked for).
    known: {session: what own was on that evening}. A stock that has vanished since then (delisted, say) isn't on today's list any more, but it was one of that day's gainers. So the longer of the two lists counts."""
    U = universe or tickers(); day = datetime.date.fromisoformat(d); past = cal.previous_sessions(d, BACK + 15); no = regsho.evening(past[-1]) if shorts else set()
    if no is None: raise RuntimeError("Nasdaq has no threshold list for %s, so nobody knows which stocks can't be borrowed" % past[-1])         # it never missed a session from 2018 to 2026
    raw, adj = (daily([s for s, e in U.items() if not e], past[0], d, a, **kw) for a in ("raw", "split")); rows = []
    for s, R in raw.items():
        S = adj.get(s)
        if S and len(S) == len(R) and len(R) > 1: rows += F.rows_of(s, R, S, False, 1)
    T = np.array(rows, dtype=F.ROW); T.sort(order=["d", "s"]); now = T[T["d"] == d]; heat = {x: F.held(r) for x, r in F.by_day(T[F.mover_mask(T)]).items()}; own = heat.get(d, (0, np.nan, 0))
    heat.update({x: tuple(np.nan if q is None else q for q in v) for x, v in (known or {}).items() if past[0] <= x < d and v[0] > heat.get(x, (0,))[0]})
    if len(now) < 0.5 * len(raw): raise RuntimeError("only %d of %d stocks have a daily bar for %s: the day isn't complete yet" % (len(now), len(raw), d))
    M = {str(r["s"]): r for r in now[F.mover_mask(now)]}; M.update(early(d, now, **kw)); X = {}
    if M: X = {s: dict(row=M[s], bars=F.grid(b, 4, 720)) for s, b in F.bars(sorted(M), "1Min", F.utc(d, 4, 0), F.utc(d, 15, 59), **kw).items()}
    H = daily(list(X), (day - datetime.timedelta(days=400)).isoformat(), d, "split", **kw) if X else {}; HR = daily(list(X), (day - datetime.timedelta(days=400)).isoformat(), d, "raw", **kw) if X else {}
    ciks = companies() if ciks is None else ciks; reports = covers(d) if X else {}; facts = {}
    for s, x in X.items():
        fac = {a[0]: a[4] / r[4] for a, r in zip(H[s], HR[s]) if r[4]}; f_of = lambda e: ([fac[k] for k in sorted(fac) if k <= e][-1:] or [fac[min(fac)]])[0]
        f = float(x["row"]["f"]); facts[s] = F.chart(H[s], d, f) + (shares_now(reports.get(ciks.get(s)), d, f_of), F.merged(sorted(fac.items()), d, f))
    P = None
    if tape:
        day = FL.Day(d, X); P = {}
        for i, j, _, _ in day.candles(): P[(day.names[i], j)] = F.prints(day.names[i], d, j, j, kw.get("asof", d))
    old = lost = None
    if signs: import fails, signs as SG; every = fails.recent(d); old, lost = {s: SG.own_past(H.get(s, ()), d) for s in X}, {s: every.get(s) for s in X}
    w = [heat[x] for x in past[-5:] if x in heat and heat[x][0]]; y = heat.get(past[-1], (0, np.nan, 0)); Y = {str(r["s"]): (float(r["l"]), float(r["pc"])) for r in T[T["d"] == past[-1]] if str(r["s"]) in X}
    return dict(day=d, made=dict(tape=tape, shorts=shorts, signs=signs), past=old, fails=lost, X=X, yesterday=Y, threshold=no, daily=facts, filed={s: FI.company(ciks[s]) if s in ciks else None for s in X}, prints=P, own=[own[0], own[1] if own[0] else None], heat=(y[0], y[1], float(np.mean([h[1] for h in w])) if w else np.nan), listed=len(U), built=datetime.datetime.now(datetime.timezone.utc).isoformat()[:19])


def early(d, now, **kw):
    """Stocks that were up 30%+ on 500k+ shares before the open but not after it (see stage_early)."""
    t = now[~F.mover_mask(now) & (now["rawpc"] >= 0.05) & (now["rawpc"] < 20) & (now["v"] >= 5e5) & (now["av14"] > 0)]; m = {str(r["s"]): r for r in t}; S = sorted(m); out = {}
    for c in (S[i:i + 700] for i in range(0, len(S), 700)):
        for s, b in F.bars(c, "30Min", F.utc(d, 4, 0), F.utc(d, 9, 0), **kw).items():
            if max(x["h"] for x in b) >= max(1.0, 1.3 * m[s]["pc"]) and sum(x["v"] for x in b) >= 5e5: out[s] = m[s]
    return out


if __name__ == "__main__":
    d = sys.argv[1]; x = build(d); p = os.path.join(os.path.expanduser(os.environ.get("PAPER_DIR", "~/momentum_paper")), "days"); os.makedirs(p, exist_ok=True); pickle.dump(x, open("%s/%s.pkl" % (p, d), "wb"))
    print("%s: %d big gainers among %d stocks. Yesterday %s." % (d, len(x["X"]), x["listed"], x["heat"][0]))
