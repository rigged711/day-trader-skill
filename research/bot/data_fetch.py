"""Downloads for the clean backtests, stage by stage (Alpaca market data, read only; SEC fails-to-deliver files).

  python3 data_fetch.py ftd       every ticker the SEC saw, 2016-2026, delisted ones included -> ftd_symbols.json
  python3 data_fetch.py index     SPY and QQQ 1-minute bars -> idx/, SPY daily with dividends -> spy_tr.json
  python3 data_fetch.py daily     daily bars, raw and split-adjusted, by year (asof = July 1 of that year) -> daily/
  python3 data_fetch.py table     one table a year with everything known before the open -> table/
  python3 data_fetch.py gappers   1-minute bars from 4:00 for small caps up 30%+ -> gap/
  python3 data_fetch.py cheap     the same for stocks that closed under $1 and then ran past $1 -> gap_low/
  python3 data_fetch.py early     the same for stocks that were up 30%+ only before the open -> gap_early/
  python3 data_fetch.py prints    every trade in the minutes that may hold a flush candle -> prints/
  python3 data_fetch.py spread    real bid-ask spreads at random moments -> spread.pkl
  python3 data_fetch.py history   last year's daily bars of each mover, also from before it changed its ticker -> daily/YYYY_before.pkl
  python3 data_fetch.py facts     what the daily chart and SEC reports said about each mover -> facts/ (needs history, and shares.py)
  python3 data_fetch.py first5    first 5-minute bar of every liquid stock -> first5/
  python3 data_fetch.py picks     1-minute bars for the stocks S2 and S5 could trade -> picks/
  python3 data_fetch.py small     1-minute bars from 4:00 for the stocks C2, C3 and C4 could trade, and IWM -> small/, idx/
Needs the data keys (see feed.py) and BOT_DATA (the folder to fill). Years: --years 2016-2024."""
import argparse, collections, datetime, json, os, pickle, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np
import feed, flush as FL, lab, market_calendar as cal

ET = ZoneInfo("America/New_York"); D = lab.DATA
_lock = threading.Lock(); _next = [0.0]
SEC_UA = os.environ.get("SEC_USER_AGENT", "day-trader-skill backtest research admin@example.org")


def get(path, **p):
    url = "https://data.alpaca.markets" + path + "?" + urllib.parse.urlencode(p)
    for a in range(8):
        with _lock:                                          # 200 requests a minute on the free plan
            t = max(time.time(), _next[0]); _next[0] = t + 0.315
        time.sleep(max(0, t - time.time()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=feed.headers()), timeout=90) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(10); continue
            if e.code in (400, 401, 403, 404, 422): raise RuntimeError("%d %s" % (e.code, e.read()[:200]))
            time.sleep(2 * (a + 1))
        except OSError: time.sleep(2 * (a + 1))
    raise RuntimeError("no answer from Alpaca after 8 tries: " + path)      # never an empty result that looks like "no data"


def bars(syms, tf, start, end, adj="raw", feed="sip", **kw):
    out = {}; tok = None
    while syms:
        p = dict(symbols=",".join(syms), timeframe=tf, start=start, end=end, limit=10000, adjustment=adj, feed=feed, **kw)
        if tok: p["page_token"] = tok
        d = get("/v2/stocks/bars", **p)
        for s, b in (d.get("bars") or {}).items(): out.setdefault(s, []).extend(b)
        tok = d.get("next_page_token")
        if not tok: break
    return out


def utc(day, h, m):
    t = datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time(h, m), ET).astimezone(datetime.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def grid(blist, h0, n):
    """1-minute bars -> [n, 5] array of o h l c v counted from h0:00 ET (nothing filled in)."""
    A = np.full((n, 5), np.nan, np.float32)
    for x in blist:
        t = datetime.datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(ET); k = int((t.hour - h0) * 60 + t.minute)
        if 0 <= k < n: A[k] = [x["o"], x["h"], x["l"], x["c"], x["v"]]
    return A


def stage_ftd(years):
    """{ticker: [first seen, last seen, rows, name]} from the SEC's half-month fails-to-deliver files: a list made at the time, so stocks that died later are in it."""
    def web(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": SEC_UA}), timeout=60) as r: return r.read()
    page = web("https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data").decode("utf-8", "replace"); os.makedirs(D + "/ftd", exist_ok=True); sym = {}
    L = sorted(set(re.findall(r'href="([^"]*cnsfails(\d{6})[ab]?[^"]*\.zip)"', page)), key=lambda x: x[1]); L = [x for x in L if "%d12" % (years[0] - 1) <= x[1] <= "%d12" % years[-1]]
    for u, _ in L:
        p = D + "/ftd/" + os.path.basename(u)
        if not os.path.exists(p):
            z = web(u if u.startswith("http") else "https://www.sec.gov" + u); open(p + ".tmp", "wb").write(z); os.replace(p + ".tmp", p); time.sleep(0.2)
        with zipfile.ZipFile(p) as z: t = z.read(z.namelist()[0]).decode("latin1")
        for ln in t.splitlines()[1:]:
            x = ln.split("|")
            if len(x) < 6 or not x[0].isdigit(): continue
            d = "%s-%s-%s" % (x[0][:4], x[0][4:6], x[0][6:]); r = sym.setdefault(x[2].strip(), [d, d, 0, ""]); r[0] = min(r[0], d); r[2] += 1
            if d >= r[1]: r[1], r[3] = d, x[4].strip()
    json.dump(sym, open(D + "/ftd_symbols.json", "w")); print("ftd", len(L), "files,", len(sym), "symbols", flush=True)


def stage_index(years, funds=("SPY", "QQQ")):
    """1-minute regular-session bars of the index funds, and SPY daily bars with dividends for the buy-and-hold comparison."""
    os.makedirs(D + "/idx", exist_ok=True); today = datetime.datetime.now(ET).date(); last = lambda a: min(a, today - datetime.timedelta(days=1)).isoformat()
    def month(a):
        s, y, m = a; end = datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1); out = []
        if datetime.date(y, m, 1) >= today: return out
        for x in bars([s], "1Min", "%d-%02d-01" % (y, m), last(end) + "T23:59:00Z").get(s, []):
            t = datetime.datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(ET); k = (t.hour - 9) * 60 + t.minute - 30
            if 0 <= k < 390: out.append((t.date().isoformat(), k, x["o"], x["h"], x["l"], x["c"], x["v"], x.get("vw", x["c"])))
        return out
    with ThreadPoolExecutor(6) as P:
        for s in funds:
            rows = [r for rs in P.map(month, [(s, y, m) for y in years for m in range(1, 13)]) for r in rs]; days = sorted({r[0] for r in rows}); ix = {d: i for i, d in enumerate(days)}; A = np.full((len(days), 390, 6), np.nan)
            for r in rows: A[ix[r[0]], r[1]] = r[2:]
            np.savez_compressed("%s/idx/%s.npz" % (D, s), days=np.array(days), bars=A); print(s, len(days), "days", days[0], days[-1], flush=True)
    if "SPY" not in funds: return
    b = bars(["SPY"], "1Day", "%d-01-01" % years[0], last(datetime.date(years[-1], 12, 31)), adj="all")["SPY"]; json.dump([[x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"]] for x in b], open(D + "/spy_tr.json", "w"))


def stage_daily(years):
    """Daily bars, raw and split-adjusted, of every ticker the SEC saw that year. asof maps a ticker to whoever used it that July."""
    S = json.load(open(D + "/ftd_symbols.json")); p = D + "/extra_symbols.json"; extra = json.load(open(p)) if os.path.exists(p) else []; os.makedirs(D + "/daily", exist_ok=True)      # extra: tickers from another list, 2024 on
    with ThreadPoolExecutor(16) as P:
        for y in years:
            syms = {s for s, r in S.items() if s.isalpha() and len(s) <= 5 and s.isupper() and r[0] <= "%d-12-31" % y and r[1] >= "%d-01-01" % y} | ({s for s in extra if s.isalpha()} if y >= 2024 else set()); syms = sorted(syms)
            for adj in ("raw", "split"):
                p = "%s/daily/%d_%s.pkl" % (D, y, adj); out = {}
                if os.path.exists(p): continue
                for r in P.map(lambda c: bars(sorted(c), "1Day", "%d-01-01" % y, "%d-12-31" % y, adj=adj, asof="%d-07-01" % y), [c for c in (syms[i::60] for i in range(60)) if c]):
                    for s, b in r.items(): out[s] = [(x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"], x.get("vw", 0)) for x in b]
                pickle.dump(out, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); print("daily", y, adj, "asked", len(syms), "got", len(out), flush=True)


def load_daily(y, adj):
    return pickle.load(open("%s/daily/%d_%s.pkl" % (D, y, adj), "rb"))


ETF = re.compile(r"\b(ETF|ETN|ETV|ISHARES|PROSHARES|DIREXION|SPDR|VANGUARD|WISDOMTREE|INVESCO (?!LTD)|POWERSHARES|GRANITESHARES|VANECK|GLOBAL X|ULTRAPRO|FUND|INDEX|"
                 r"VELOCITYSHARES|PROSHS|SELECT SECTOR|FIRST TRUST EXCH|ARK |ROUNDHILL|YIELDMAX|TIDAL|DEFIANCE|2X|3X|LEVERAGED|TRUST UNITS|BITCOIN TR|GOLD TR|SILVER TR)\b", re.I)


ROW = [("d", "U10"), ("s", "U5"), ("o", "f8"), ("h", "f8"), ("l", "f8"), ("c", "f8"), ("v", "f8"), ("rawpc", "f8"), ("pc", "f8"), ("gap", "f8"), ("av14", "f8"), ("atr", "f8"), ("dv14", "f8"), ("n", "i2"), ("etf", "?"), ("f", "f8")]


def rows_of(s, R, S, etf, first):
    """One row a day from day number `first` on. R, S: raw and split-adjusted daily bars (date, o, h, l, c, v, vwap). Averages use the 14 sessions before the day; prices are in that day's own money."""
    r = np.array([x[1:6] for x in R], float); a = np.array([x[1:6] for x in S], float); out = []
    f = a[:, 3] / np.maximum(r[:, 3], 1e-12)                                    # split-adjusted price = raw price x f
    pc = np.concatenate([[np.nan], a[:-1, 3]]); tr = np.maximum(a[:, 1], pc) - np.minimum(a[:, 2], pc)
    for i in range(first, len(R)):
        w = slice(max(0, i - 14), i); k = i - max(0, i - 14)
        out.append((R[i][0], s, r[i, 0], r[i, 1], r[i, 2], r[i, 3], r[i, 4], r[i - 1, 3], a[i - 1, 3] / f[i], a[i, 0] / a[i - 1, 3],
                    a[w, 4].mean() * f[i], (tr[w].mean() if k >= 14 and np.isfinite(tr[w]).all() else np.nan) / f[i], (r[w, 4] * r[w, 3]).mean(), k, etf, f[i]))
    return out


def stage_table(years):
    """Per year: rows known before the open of each stock-day, in that day's own (raw) prices."""
    sec = json.load(open(D + "/ftd_symbols.json")); os.makedirs(D + "/table", exist_ok=True); prev = None
    for y in years:
        raw, adj = load_daily(y, "raw"), load_daily(y, "split")
        if prev is None and y > 2016: prev = (load_daily(y - 1, "raw"), load_daily(y - 1, "split"))
        rows = []; seen = {}; dup = 0
        for s, R in raw.items():
            S = adj.get(s)
            if not S or len(S) != len(R): continue
            key = (R[-1][0], R[-1][1:6], len(R))
            if key in seen and R[-1][5] > 0: dup += 1; continue                 # the same company under its old and new ticker
            seen[key] = s
            n0 = 0
            if prev and s in prev[0] and s in prev[1] and len(prev[0][s]) == len(prev[1][s]):
                a = prev[1][s][-1][4] / max(S[0][1], 1e-9)
                if 0.2 < a < 5: R = prev[0][s][-25:] + R; S = prev[1][s][-25:] + S; n0 = len(R) - len(raw[s])
            rows += rows_of(s, R, S, bool(ETF.search(sec.get(s, ["", "", 0, ""])[3])), max(n0, 1))
        T = np.array(rows, dtype=ROW)
        T.sort(order=["d", "s"]); np.save("%s/table/%d.npy" % (D, y), T); print("table", y, len(T), "rows,", len(raw), "symbols,", dup, "renamed duplicates dropped", flush=True)
        prev = (raw, adj)


def by_day(T):
    d, i = np.unique(T["d"], return_index=True); return {str(a): T[b:c] for a, b, c in zip(d, i, list(i[1:]) + [len(T)])}


def save_days(job, days, folder):
    os.makedirs("%s/%s" % (D, folder), exist_ok=True); todo = [d for d in days if not os.path.exists("%s/%s/%s.pkl" % (D, folder, d))]
    def one(d):
        x = job(d); p = "%s/%s/%s.pkl" % (D, folder, d); pickle.dump(x, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); return len(x)
    with ThreadPoolExecutor(8) as P:
        n = 0
        for i, k in enumerate(P.map(one, todo)):
            n += k
            if i % 250 == 0: print(folder, i, "of", len(todo), todo[i], n, flush=True)
    print(folder, "DONE", len(todo), "days", n, "stock-days", flush=True)


def stage_gappers(years, low=1.0, folder="gap"):
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); T = T[(T["rawpc"] >= low) & (T["rawpc"] < (20 if low == 1 else 1)) & (T["h"] >= np.maximum(1.0, 1.3 * T["pc"])) & (T["v"] >= 5e5) & ~T["etf"]]; B = by_day(T)
        def job(d):
            m = {s: r for s, r in zip(B[d]["s"].tolist(), B[d])}
            return {s: dict(row=m[s], bars=grid(b, 4, 720)) for s, b in bars(sorted(m), "1Min", utc(d, 4, 0), utc(d, 15, 59), asof="%d-07-01" % y).items()}
        save_days(job, sorted(B), folder)


def stage_cheap(years):
    """The same for stocks that closed under $1 and then traded at $1 or more, up 30%+: many of the stocks Momentum trades started there."""
    stage_gappers(years, 0.05, "gap_low")


def stage_early(years):
    """Stocks that were up 30%+ before the open and never again after it. The daily bar's high leaves out pre-market trades, so the two lists above miss them, and they're the worst ones to have bought at 8:30.
    Looks at every small stock with 500k+ shares that day in half-hour bars, then gets 1-minute bars for those that qualify -> gap_early/"""
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); T = T[~T["etf"] & (T["rawpc"] >= 0.05) & (T["rawpc"] < 20) & (T["v"] >= 5e5) & (T["av14"] > 0) & ~mover_mask(T)]; B = by_day(T)
        def job(d):
            m = {s: r for s, r in zip(B[d]["s"].tolist(), B[d])}; S = sorted(m); hit = []
            for c in (S[i:i + 700] for i in range(0, len(S), 700)):
                for s, b in bars(c, "30Min", utc(d, 4, 0), utc(d, 9, 0), asof="%d-07-01" % y).items():
                    if max(x["h"] for x in b) >= max(1.0, 1.3 * m[s]["pc"]) and sum(x["v"] for x in b) >= 5e5: hit.append(s)
            return {s: dict(row=m[s], bars=grid(b, 4, 720)) for s, b in bars(sorted(hit), "1Min", utc(d, 4, 0), utc(d, 15, 59), asof="%d-07-01" % y).items()} if hit else {}
        save_days(job, sorted(B), "gap_early")


LISTS = ("gap", "gap_low", "gap_early")


def twice(rows):
    """Tickers that are a company's second name on this day: same open, high, low, close and volume, but a shorter history. After a change of ticker the test data has a company under both names."""
    g = {}; out = set()
    for r in rows: g.setdefault(tuple(round(float(r[k]), 4) for k in "ohlcv"), []).append(r)
    for v in g.values(): out |= {str(r["s"]) for r in sorted(v, key=lambda r: -int(r["n"]))[1:]}
    return out


def movers(d):
    """All the day's big gainers, those that closed under $1 the day before and those that faded before the open included."""
    out = {}
    for f in LISTS:
        p = "%s/%s/%s.pkl" % (D, f, d)
        if os.path.exists(p): out.update(pickle.load(open(p, "rb")))
    return out


def prints(s, d, j0, j1, asof):
    """Trades from minute j0 to j1 (from 4:00, both included) that count for the high and low: (milliseconds from j0, price, shares)."""
    t0 = datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(4, 0), ET).astimezone(datetime.timezone.utc) + datetime.timedelta(minutes=j0); t1 = t0 + datetime.timedelta(minutes=j1 - j0 + 1)
    m0 = t0.hour * 60 + t0.minute; out = []; tok = None
    while True:
        p = dict(start=t0.strftime("%Y-%m-%dT%H:%M:%SZ"), end=t1.strftime("%Y-%m-%dT%H:%M:%SZ"), limit=10000, feed="sip", asof=asof)
        if tok: p["page_token"] = tok
        r = get("/v2/stocks/%s/trades" % s, **p)
        for x in r.get("trades") or []:
            t = x["t"]
            if not FL.SKIP.intersection(x.get("c") or ()) and not (x.get("z") in "AB" and "B" in (x.get("c") or ())): out.append((int(((int(t[11:13]) * 60 + int(t[14:16]) - m0) * 60 + float(t[17:-1])) * 1000), round(x["p"], 4), x["s"]))
        tok = r.get("next_page_token")
        if not tok: break
    a = np.array([x for x in out if 0 <= x[0] < (j1 - j0 + 1) * 60000], float).reshape(-1, 3); a = a[np.argsort(a[:, 0], kind="stable")]; return a[:, 0].astype(np.int32), a[:, 1], a[:, 2].astype(np.int64)


def listed_days(years): return sorted({f[:10] for k in LISTS if os.path.isdir("%s/%s" % (D, k)) for f in os.listdir("%s/%s" % (D, k)) if f.endswith(".pkl") and int(f[:4]) in years})


def stage_prints(years):
    """Every real trade in each minute that may hold a flush candle (flush.py) -> prints/{day}.pkl = {(ticker, minute): (ms, price, shares)}. Only asks for minutes it doesn't have yet."""
    os.makedirs(D + "/prints", exist_ok=True); days = listed_days(years); total = [0, 0]
    def job(d):
        day = FL.Day(d, movers(d)); C = {}; p = "%s/prints/%s.pkl" % (D, d); out = pickle.load(open(p, "rb")) if os.path.exists(p) else {}; n = 0
        for i, j, _, _ in day.candles():
            if (day.names[i], j) not in out: C.setdefault(i, []).append(j)
        for i, js in C.items():
            g = [[js[0]]]                                       # neighbouring minutes in one request, up to about 8,000 trades
            for j in js[1:]:
                if j - g[-1][-1] <= 3 and day.v[i, g[-1][0]:j + 1].sum() < 8e5: g[-1].append(j)
                else: g.append([j])
            for w in g:
                ms, px, sz = prints(day.names[i], d, w[0], w[-1], "%s-07-01" % d[:4]); n += len(w)
                for j in w: k = (ms >= (j - w[0]) * 60000) & (ms < (j - w[0] + 1) * 60000); out[(day.names[i], j)] = (ms[k] - (j - w[0]) * 60000, px[k], sz[k])
        if n or not os.path.exists(p): pickle.dump(out, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p)
        return n
    with ThreadPoolExecutor(8) as P:
        for i, n in enumerate(P.map(job, days)):
            total[0] += n
            if i % 250 == 0: print("prints", i, "of", len(days), days[i], total[0], "minutes", flush=True)
    print("prints DONE", len(days), "days,", total[0], "new minutes", flush=True)


def stage_spread(years, seed=7):
    """The real bid and ask at 1,600 random moments when a mover could have been traded: 700 from 8:00 to 9:29, 600 to 10:59, 300 to 2:59 -> spread.pkl"""
    rng = np.random.default_rng(seed); rows = []; days = listed_days(years)
    for d in days:
        m = movers(d); day = FL.Day(d, m)
        if day.n: rows += [(d, day.names[i], int(j), float(day.c[i, j - 1]), float((day.v[i, j - 5:j] * day.c[i, j - 5:j]).sum())) for i, j in zip(*np.nonzero(day.q & (day.v > 0))) if 240 <= j < 660]
    J = np.array([r[2] for r in rows]); pick = np.concatenate([rng.choice(np.nonzero((J >= a) & (J < b))[0], n, replace=False) for a, b, n in ((240, 330, 700), (330, 420, 600), (420, 660, 300))])
    def one(k):
        d, s, j, px, usd = rows[k]; t = datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(4, 0), ET).astimezone(datetime.timezone.utc) + datetime.timedelta(minutes=j)
        q = get("/v2/stocks/%s/quotes" % s, start=(t - datetime.timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ"), end=(t + datetime.timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%SZ"), limit=1, sort="desc", feed="sip", asof="%s-07-01" % d[:4]).get("quotes") or []
        return dict(d=d, s=s, j=j, px=px, usd5=usd, bid=q[0]["bp"], ask=q[0]["ap"], bs=q[0]["bs"], asz=q[0]["as"]) if q else None
    with ThreadPoolExecutor(8) as P: out = [x for x in P.map(one, pick.tolist()) if x]
    pickle.dump(out, open(D + "/spread.pkl", "wb")); print("spread: %d stock-minutes to draw from, asked %d, got %d" % (len(rows), len(pick), len(out)), flush=True)


def mover_mask(T): return (T["h"] >= np.maximum(1.0, 1.3 * T["pc"])) & (T["v"] >= 5e5) & ~T["etf"] & (T["rawpc"] >= 0.05) & (T["rawpc"] < 20)


FACTS = ("hi5", "hi20", "hi60", "hi250", "yday_high", "chg1", "chg5", "listed", "shares", "merged")


def chart(B, d, f):
    """The first 8 FACTS from the split-adjusted daily bars before day d (a stock's 260 last sessions with trades, at most 400 days back), in that day's prices."""
    old = (datetime.date.fromisoformat(d) - datetime.timedelta(days=400)).isoformat(); a = np.array([x[1:6] for x in [x for x in B if old <= x[0] < d and x[5] > 0][-260:]], float).reshape(-1, 5); n = len(a); hi = lambda k: float(a[-k:, 1].max() / f) if n else np.nan
    return hi(5), hi(20), hi(60), hi(250), hi(1), float(a[-1, 3] / a[-2, 3] - 1) if n > 1 else np.nan, float(a[-1, 3] / a[-6, 3] - 1) if n > 5 else np.nan, float(n)


def merged(hist, d, f):
    """How far shares were merged (reverse split) in the year before d: 1.0 means 1 for 10, 0 none, below 0 a normal split. hist: [(day, split factor)], oldest first."""
    old = (datetime.date.fromisoformat(d) - datetime.timedelta(days=365)).isoformat(); x = [v for e, v in hist if old <= e <= d and v > 0]; return float(np.log10(x[0] / f)) if x else np.nan


def held(r):
    """How one day's movers did: how many, their average close over their high, and their average close over the price that put them on the list (log)."""
    return len(r), float(np.mean(r["c"] / r["h"])), float(np.mean(np.log(np.maximum(r["c"], 1e-4) / np.maximum(1.0, 1.3 * r["pc"]))))


def early_keys(y):
    p = D + "/gap_early"; return ["%s%s" % (f[:10], s) for f in (os.listdir(p) if os.path.isdir(p) else []) if f.startswith(str(y)) and f.endswith(".pkl") for s in pickle.load(open(p + "/" + f, "rb"))]


def all_movers(y):
    T = np.load("%s/table/%d.npy" % (D, y)); m = mover_mask(T); return T, T[m], T[m | np.isin(np.char.add(T["d"], T["s"]), early_keys(y))]


def stage_history(years):
    """{ticker: (split-adjusted bars, split factor by day)} of the year before, asked for as of this July: a company that changed its ticker keeps its past, as it does on the live chart."""
    for y in years:
        S = sorted(set(all_movers(y)[2]["s"].tolist())); L = [S[i:i + 150] for i in range(0, len(S), 150)]; got = []
        with ThreadPoolExecutor(12) as P:
            for adj in ("raw", "split"):
                x = {}
                for r in P.map(lambda c: bars(c, "1Day", "%d-01-01" % (y - 1), "%d-12-31" % (y - 1), adj=adj, asof="%d-07-01" % y), L): x.update(r)
                got.append(x)
        raw, adj = got; out = {s: ([(x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"], x.get("vw", 0)) for x in b], [(x["t"][:10], x["c"] / r["c"]) for x, r in zip(b, raw[s]) if r["c"] > 0]) for s, b in adj.items() if len(raw.get(s, ())) == len(b)}
        p = "%s/daily/%d_before.pkl" % (D, y); pickle.dump(out, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); print("history", y, "asked", len(S), "got", len(out), flush=True)


def facts_year(y):
    """What the daily chart and the SEC reports showed before the open, for every mover (FACTS, in that day's own prices), and how each day's movers held up (judged on the regular session)."""
    T, M, ALL = all_movers(y); adj = load_daily(y, "split"); before = pickle.load(open("%s/daily/%d_before.pkl" % (D, y), "rb")) if y > 2016 else {}; SH = pickle.load(open(D + "/sec/shares.pkl", "rb")); out = {}; heat = {}
    for d, r in by_day(M).items(): heat[d] = held(r)
    byd = collections.defaultdict(list)
    for d, s, f in zip(T["d"], T["s"], T["f"]): byd[str(s)].append((str(d), float(f)))
    for s, (_, F) in before.items(): byd[s] += F
    for v in byd.values(): v.sort()
    for r in ALL:
        d, s = str(r["d"]), str(r["s"]); S = adj.get(s) or []; O = before.get(s, ([],))[0]
        f = float(r["f"])
        sh = np.nan; rep = SH.get((s, str(y))) or SH.get((s, str(y - 1))) or {}; lim = (datetime.date.fromisoformat(d) - datetime.timedelta(days=10)).isoformat(); past = [e for e in rep if e <= lim]      # 10 days: the report must have been filed
        if past:
            e = max(past)
            if (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(e)).days <= 400:
                q = [x[1] for x in byd[s] if x[0] <= e][-1:] or [x[1] for x in byd[s]][:1]; sh = rep[e] * f / q[0] if q and q[0] > 0 else np.nan        # splits since then
        out[(d, s)] = chart(O + S, d, f) + (sh, merged(byd[s], d, f))
    os.makedirs(D + "/facts", exist_ok=True); pickle.dump((out, heat), open("%s/facts/%d.pkl" % (D, y), "wb")); print("facts", y, len(out), "stock-days, shares known for", sum(np.isfinite(v[8]) for v in out.values()), flush=True)


def stage_facts(years):
    from multiprocessing import Pool
    with Pool(3) as P: P.map(facts_year, list(years), chunksize=1)


def liquid(T, loose=False):
    k = (0.8, 0.7, 0.8) if loose else (1, 1, 1)
    return T[(T["pc"] > 5 * k[0]) & (T["av14"] >= 1e6 * k[1]) & (T["atr"] > 0.5 * k[2]) & ~T["etf"]]


def stage_first5(years):
    for y in years:
        B = by_day(liquid(np.load("%s/table/%d.npy" % (D, y)), True))
        def job(d):
            ss = sorted(B[d]["s"].tolist()); out = {}
            for i in range(0, len(ss), 900):
                for s, b in bars(ss[i:i + 900], "5Min", utc(d, 9, 30), utc(d, 9, 34), asof="%d-07-01" % y).items(): out[s] = (b[0]["o"], b[0]["h"], b[0]["l"], b[0]["c"], b[0]["v"])
            return out
        save_days(job, sorted(B), "first5")


def spy_gap():
    z = np.load(D + "/idx/SPY.npz"); days, B = z["days"], z["bars"]; o = B[:, 0, 0]; c = [B[i][cal.close_minute(str(d)) - 1, 3] for i, d in enumerate(days)]
    return {str(d): float(o[i] / c[i - 1] - 1) for i, d in enumerate(days) if i}


def choose(years):
    """What S2 and S5 could trade each day, from data known at 9:35. {day: (S2 ranked by relative volume, S5 sorted by gap)}"""
    out = {}; hist = collections.defaultdict(list); sg = spy_gap()
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); B = by_day(T)
        for d in sorted(B):
            if d not in sg: continue
            t = B[d]; U = t[(t["n"] >= 14) & np.isfinite(t["atr"])]; p5 = "%s/first5/%s.pkl" % (D, d); warm = not len(liquid(t, True))       # the first 14 sessions have no averages yet, so no file
            f5 = {} if warm else pickle.load(open(p5, "rb")); fac = dict(zip(t["s"].tolist(), t["f"].tolist())); a = []
            for r in liquid(U):
                s = str(r["s"]); b = f5.get(s); h = [v * r["f"] for v in hist[s][-14:]]
                if b and len(h) >= 10 and b[4] >= np.mean(h) > 0: a.append(dict(s=s, rel=float(b[4] / np.mean(h)), o=b[0], h=b[1], l=b[2], c=b[3], atr=float(r["atr"])))
            a.sort(key=lambda p: -p["rel"])
            big = U[(U["pc"] > 10) & ~U["etf"]]; big = big[np.argsort(-big["dv14"])][:500]
            g = [dict(s=str(r["s"]), net=float(r["gap"] - 1 - sg[d]), atr=float(r["atr"])) for r in big if abs(r["gap"] - 1 - sg[d]) >= 0.02]; g.sort(key=lambda p: p["net"])
            out[d] = (a[:20], g[:10] + [p for p in g[10:] if p in g[-10:]])
            for s, b in f5.items():
                if s in fac: hist[s].append(b[4] / fac[s])                       # volume in split-adjusted shares
    return out


def stage_picks(years):
    C = choose(years); pickle.dump(C, open(D + "/choices.pkl", "wb")); print("choices", len(C), "days", flush=True)
    def job(d):
        ss = sorted({p["s"] for x in C[d] for p in x}); return {s: grid(b, 9.5, 390) for s, b in bars(ss, "1Min", utc(d, 9, 30), utc(d, 15, 59), asof="%s-07-01" % d[:4]).items()} if ss else {}
    save_days(job, sorted(C), "picks")


def small_choices(years):
    """What C2, C3 and C4 could trade each day (PROTOCOL.md, round 2). C2 and C4 use only what was known before the open. C3 lists every stock that got 25% down at some
    point; the test waits until it really is. {day: {idea: [dict(s, pc, yh, up, ...)]}}, prices in that day's own terms."""
    out = {}; last = None; sess = [str(d) for d in np.load(D + "/idx/SPY.npz")["days"]]; ix = {d: i for i, d in enumerate(sess)}
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); N = T
        if last is not None: T = np.concatenate([last, T])
        last = N[N["d"] >= "%d-12-10" % y]; T = T[np.isin(T["d"], sess)]; T.sort(order=["s", "d"]); t = np.array([ix[d] for d in T["d"]]); adj = T["c"] * T["f"]
        run = np.ones(len(T), bool); lo = np.full(len(T), np.inf)                    # run: the same stock, really traded every session (some tickers hold a flat placeholder price before an IPO); lo: lowest of the 5 closes before yesterday
        for k in range(1, 7):
            p = np.roll(np.arange(len(T)), k); same = (T["s"][p] == T["s"]) & (t - t[p] == k) & (T["v"][p] > 0); run &= same
            if k == 1: y1, ok1 = p, same.copy()
            else: lo = np.minimum(lo, np.where(same, adj[p], np.inf))
        Y = T[y1]; sc = Y["f"] / T["f"]; small = (T["rawpc"] >= 1) & (T["rawpc"] <= 20) & (T["dv14"] < 1e8) & (T["n"] >= 10) & ~T["etf"] & ok1 & (T["d"] >= "%d" % y)
        rng = np.maximum(Y["h"] - Y["l"], 1e-9); up = Y["c"] / np.maximum(Y["pc"], 1e-9); ydv = Y["c"] * Y["v"]
        c2 = small & (Y["av14"] > 0) & (up >= 1.2) & ((Y["c"] - Y["l"]) / rng >= 0.75) & (Y["v"] >= 5 * Y["av14"]) & (Y["v"] >= 1e6)
        c3 = small & (T["l"] <= 0.75 * T["pc"]) & (T["v"] >= 1e6)
        c4 = small & run & (adj[y1] >= 1.5 * lo) & (ydv >= 5e6)
        for name, m in (("c2", c2), ("c3", c3), ("c4", c4)):
            for i in np.nonzero(m)[0]:
                out.setdefault(str(T["d"][i]), {}).setdefault(name, []).append(dict(s=str(T["s"][i]), pc=float(T["pc"][i]), yh=float(Y["h"][i] * sc[i]), up=float(up[i]), run=float(adj[y1[i]] / lo[i]) if run[i] else 0.0, ydv=float(ydv[i])))
    for x in out.values():
        for k, v in x.items():
            v.sort(key=lambda p: -p["ydv"])
            if k != "c3": key, hi = ("up", 1.4) if k == "c2" else ("run", 2.0); big = [p for p in v if p[key] >= hi][:5]; x[k] = [p for i, p in enumerate(v) if i < 5 or p in big]      # the five biggest at each level
    return out


def stage_small(years):
    stage_index(years, ("IWM",)); C = small_choices(years); pickle.dump(C, open(D + "/small_choices.pkl", "wb")); print("small choices", len(C), "days", {k: sum(len(x.get(k, ())) for x in C.values()) for k in ("c2", "c3", "c4")}, flush=True)
    def job(d):
        ss = sorted({p["s"] for k, v in C[d].items() for p in v}); return {s: grid(b, 4, 720) for s, b in bars(ss, "1Min", utc(d, 4, 0), utc(d, 15, 59), asof="%s-07-01" % d[:4]).items()}
    save_days(job, sorted(C), "small")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("stage"); ap.add_argument("--years", default="2016-2024"); a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-")); globals()["stage_" + a.stage](range(y0, y1 + 1))
