"""Tomorrow's charts. In the evening: lay out up to three stocks for the next session, with the buy, stop and sell lines of the night plan (PROTOCOL.md, round 5). The evening after: write down how each plan went.

  python3 tonight.py FOLDER TICKER [TICKER TICKER]     the owner's picks
  python3 tonight.py FOLDER                            an example night: the stocks the tested rule would pick, Nasdaq only, because the owner's account can't trade others

FOLDER becomes the private page: index.html and night.json (the charts, every earlier plan and how it went, and chart/breakwater.pine, a TradingView indicator, with the evening's plans in it as one line). Put the last evening's night.json in it first, or the record starts again.
What was read by hand in the filings goes into FOLDER/notes.json before the run and onto the cards: {"2026-12-29": {"TICKER": {"shares": 1500000, "notes": [[true, "a warning"], [false, "a fact"]], "drop": ["words of an automatic line that a note replaces"]}}}.
A plan somebody else named for a stock goes there too, and then the page shows it instead of the night plan: "plan": {"whose": "...", "break": 3.0, "hold": 2.8, "before": 2.5, "targets": [3.6, 4.0]}. "status": "..." replaces the line that says where the price is, for picks that come in after the open.
Next to the days it can hold "account": {"balance": 5000, "floor": 4800, "on": "2026-12-29"}, and then the page says how much room is left before the account closes.
The picks are the owner's and the candles are the exchanges': both stay in FOLDER and on the private page, never in this public repository. Read only: there is no broker login and no order code here."""
import bisect, csv, datetime, json, os, re, shutil, sys
import numpy as np
import data_fetch as F, filings as FI, market_calendar as cal, newday, next_day as ND, shares as SH, smallcaps as C, stocks as S

HERE = os.path.dirname(os.path.abspath(__file__)); ET = F.ET; UTC = datetime.timezone.utc
STOP, TIMES = 0.10, 1.5                                        # the version of N1 that lost the least: stop 10% under the buy line, sell at 1.5 times the risk
MARKET = dict(Q="Nasdaq", N="the NYSE", A="NYSE American", P="NYSE Arca", Z="Cboe", V="IEX"); LATE = dict(D="it breaks a listing rule", E="its reports are late", H="it breaks a listing rule and its reports are late", Q="it is bankrupt", G="it is bankrupt and breaks a listing rule", J="it is bankrupt and its reports are late", K="it is bankrupt, breaks a listing rule and its reports are late")
EXAMPLE = '"1/2 ABCD 3.00 2.80 3.60 4.00"'                       # the plan line in chart/breakwater.pine
FRESH = 140                                                    # days a share count stays usable: a US company gives a new one every quarter, a foreign one often only once a year
FROM, TO = 270, 720                                            # the chart: 8:30 to 16:00, in minutes from 4:00


def evening(now=None):
    """(the session that just ended, the next one). Today counts from 16 minutes after the close, when the free plan shows the last trades."""
    t = (now or datetime.datetime.now(UTC)).astimezone(ET); d = t.date().isoformat()
    if cal.is_session(d):
        m = t.hour * 60 + t.minute - 570
        if 0 <= m < cal.close_minute(d) + 16: raise SystemExit("The market is open, or closed less than 16 minutes ago. Tomorrow's lines need today's final prices: run this again after %s New York time." % (datetime.datetime(2000, 1, 1, 9, 30) + datetime.timedelta(minutes=cal.close_minute(d) + 16)).strftime("%H:%M"))
        if m >= 0: return d, after(d)
    last = cal.previous_sessions(d, 1)[0]; return last, after(last)


def after(d):
    x = datetime.date.fromisoformat(d)
    while True:
        x += datetime.timedelta(days=1)
        if cal.is_session(x): return x.isoformat()


def cents(v):
    """Rounded to the cent, half a cent up. chart/breakwater.pine does the same sum, so the page and the chart can't be a cent apart."""
    return int(100 * v + 0.5 + 1e-6) / 100


def lines(high):
    """The plan's four prices from the last session's high."""
    b = round(high + 0.01, 2); return dict(buy=b, most=cents(C.CHASE * b), stop=round((1 - STOP) * b, 2), sell=round((1 + TIMES * STOP) * b, 2))


def theirs(p):
    """A plan somebody else named, in the page's terms: wait for the break, buy the dip while it holds, sell at the targets. The stop just under the hold, the most to pay and selling half at 1.5 times the risk are added here, because such plans don't name them."""
    b, h, G = p["break"], p["hold"], p["targets"]; stop = int(100 * (h - max(0.02, 0.01 * h)) + 1e-6) / 100; half = cents(b + TIMES * (b - stop))
    if not 0 < stop < h < b < G[0] or G != sorted(G) or (p.get("before") or 0) > h: raise SystemExit("These levels are out of order: %s" % p)
    return dict(buy=b, most=cents(C.CHASE * b), stop=stop, sell=G[0], goals=G, hold=h, before=p.get("before"), half=half if half < G[0] else None, whose=p["whose"])


def pasted(day, plans):
    """The evening's plans as the one line that chart/breakwater.pine reads: the date, then for each stock the break, the hold and up to two targets, or OVER with the buy, the stop and the sell price."""
    one = lambda s, p: [s, p["buy"], p["hold"]] + p["goals"][:2] if p.get("whose") else [s, "OVER", p["buy"], p["stop"], p["sell"]]
    return " ".join(["%d/%d" % (int(day[5:7]), int(day[8:]))] + [x if isinstance(x, str) else "%.2f" % x for s, p in plans for x in one(s, p)])


def indicator(line):
    """The TradingView script with the evening's line already in it."""
    s = open(os.path.join(HERE, "chart", "breakwater.pine")).read(); assert s.count(EXAMPLE) == 1; return s.replace(EXAMPLE, '"%s"' % line)


def listing(text=None):
    """{ticker: dict(name, market, late, fund)} for everything listed today."""
    text = text or SH.web(newday.LIST).decode("latin1"); out = {}
    for r in csv.DictReader(text.splitlines(), delimiter="|"):
        s = r.get("Symbol") or ""; name = r.get("Security Name") or ""
        if s and r.get("Test Issue") == "N": out[s] = dict(name=name.split(" - ")[0].strip(), market=r["Listing Exchange"], late=(r.get("Financial Status") or "").strip(), fund=r["ETF"] == "Y" or bool(F.ETF.search(name)))
    return out


def tested(s, R, A, fund, n):
    """(is it the kind of stock N1 was tested on, why not, the day's row). R, A: raw and split-adjusted daily bars up to the last session; n: the next session."""
    if len(R) < 2 or len(R) != len(A): return False, ["it only just started trading"], None
    c, a = R[-1][4], A[-1][4]; rows = np.array(F.rows_of(s, R + [(n, c, c, c, c, 0, 0)], A + [(n, a, a, a, a, 0, 0)], fund, len(R) - 1), dtype=F.ROW); y, t = rows[-2], rows[-1]; why = []; where = (y["c"] - y["l"]) / max(y["h"] - y["l"], 1e-9)
    if fund: why.append("it's a fund")
    if not 1 <= t["rawpc"] <= 20: why.append("it isn't between $1 and $20")
    if t["dv14"] >= 1e8: why.append("it trades over $100 million a day")
    if t["n"] < 10: why.append("it has traded for less than 10 days")
    if y["c"] < 1.2 * y["pc"]: why.append("it didn't close up 20% or more")
    if where < 0.75: why.append("it closed well under its high")
    if not (y["av14"] > 0 and y["v"] >= 5 * y["av14"]): why.append("its volume was under 5 times its two-week average")
    if y["v"] < 1e6: why.append("it traded under 1 million shares")
    if lines(float(y["h"]))["buy"] < C.MIN_PRICE: why.append("its buy price is under $2")
    return not why, why, y


def runner(R, A, fund, b):
    """(is it the kind of stock the break-and-dip plan was tested on, why not): C4's list. R, A: raw and split-adjusted daily bars up to the last session, b: the price to break."""
    if len(R) < 6 or len(R) != len(A): return False, ["it only just started trading"]
    c = R[-1][4]; why = []; dv = np.mean([a[4] * a[5] for a in R[-14:]])
    if fund: why.append("it's a fund")
    if not 1 <= c <= 20: why.append("it isn't between $1 and $20")
    if dv >= 1e8: why.append("it trades over $100 million a day")
    if len(R) < 10: why.append("it has traded for less than 10 days")
    if A[-1][4] < 1.5 * min(a[4] for a in A[-6:-1]): why.append("it isn't up 50% in the last five days")
    if c * R[-1][5] < 5e6: why.append("it traded under $5 million")
    if b + 0.01 < C.MIN_PRICE: why.append("its break price is under $2")
    return not why, why


def rule(raw, adj, L, n, markets=None):
    """The three stocks of the tested kind for session n, most dollars traded first. markets: only these listings, for an account that can't trade the others. (N1 itself took its three first and then skipped the ones under $2.)"""
    out = []; last = max((R[-1][0] for R in raw.values() if R), default="")
    for s, R in raw.items():
        l = L.get(s, {})
        if R and R[-1][0] == last and s in adj and (not markets or l.get("market") in markets):
            ok, _, y = tested(s, R, adj[s], l.get("fund", False), n)
            if ok: out.append((-float(y["c"] * y["v"]), s))
    return [s for _, s in sorted(out)[:3]]


def chart(days, last):
    """5-minute candles of the last session from an hour before the bell, with the 9, 20 and 50 EMA and VWAP. days: [960 minutes x o h l c v] of the sessions up to and with the last one, 4:00 to 20:00, so the averages have a run-up."""
    out, e = [], [None] * 3
    for d, A in days:
        pv = vv = 0.0
        for k in range(0, 960, 5):
            b = A[k:k + 5]; b = b[b[:, 4] > 0]
            if not len(b): continue
            o, h, l, c, v = float(b[0, 0]), float(b[:, 1].max()), float(b[:, 2].min()), float(b[-1, 3]), float(b[:, 4].sum()); e = [c if x is None else x + 2 / (n + 1) * (c - x) for x, n in zip(e, (9, 20, 50))]
            pv += float((b[:, 1:4].mean(1) * b[:, 4]).sum()); vv += v
            if d == last and FROM <= k < TO: out.append([k, o, h, l, c, int(v)] + [round(x, 4) for x in e] + [round(pv / vv, 4)])
    return out


def paper(c, t0):
    """What the company told the SEC, in plain words, newest first: [(is it a warning, sentence)]. t0: now, in UTC seconds."""
    if c is None: return [(True, "The SEC's list doesn't know this company, so its filings weren't checked")]
    ks = list(FI.KINDS); out = []; ago = lambda t: "today" if (n := int((t0 - t) // 86400)) == 0 else "yesterday" if n == 1 else "%d days ago" % n
    for k, days, words in ((ks.index("offer"), 90, "It filed a deal to sell new shares %s"), (ks.index("register"), 90, "It registered new shares for sale %s"), (ks.index("resale"), 90, "Big holders got the right to sell their shares %s"), (FI.WARNING, 365, "It got a warning about its listing %s")):
        t = c["T"][(c["K"] == k) & (c["T"] <= t0)]
        if len(t) and t0 - t[-1] <= days * 86400: out.append((-int(t[-1]), (True, words % ago(int(t[-1])))))
    return [x for _, x in sorted(out)] or [(False, "No filing to sell new shares in the last 90 days")]


def today(y):
    """The last session in a few words."""
    if y is None: return "It only just started trading"
    n = y["v"] / y["av14"] if y["av14"] > 0 else 0; m = 100 * (y["c"] / y["pc"] - 1); return "%s %.0f%% on %s shares%s" % ("Up" if m >= 0 else "Down", abs(m), big(y["v"]), ", %s times its two-week average" % "{:,.0f}".format(n) if n >= 1.5 else "")


def on_the_way(A, plan):
    """(day, high) of the busiest of the ten sessions before the last one whose high lies between the buy and the sell line, or None. A: split-adjusted daily bars up to the last session."""
    X = [(a[5], a[0], a[2]) for a in A[-11:-1] if plan["buy"] < a[2] < plan["sell"]]; return max(X)[1:] if X else None


def checks(l, shares, merged, filed, plan, t0, wall=None):
    """Everything worth knowing about one stock before the open: [(is it a warning, sentence)]."""
    q = l.get("market"); out = [(q != "Q", "Listed on %s%s" % (MARKET.get(q, "no exchange I know"), "" if q == "Q" else ". Trade The Pool's Flex account only takes Nasdaq stocks"))]
    if l.get("late") in LATE: out.append((True, "Nasdaq says " + LATE[l["late"]]))
    if np.isfinite(shares): out.append((shares < 1e7, "%s shares exist%s" % (big(shares), ", so it can move fast both ways" if shares < 1e7 else "")))
    else: out.append((True, "I have no fresh count of its shares"))
    if np.isfinite(merged) and merged > 0.02: out.append((True, "Reverse splits turned every %s old shares into 1 in the last year" % "{:,.0f}".format(10 ** merged)))
    out += paper(filed, t0)
    if wall: out.append((True, "The high of %s, %.2f, is on the way to your sell price" % (datetime.date.fromisoformat(wall[0]).strftime("%A, %B ") + str(int(wall[0][8:])), wall[1])))
    if plan.get("whose") and plan["stop"] > 0.93 * plan["buy"]: out.append((True, "The stop is only %.0f%% away. In my test, stops that close lost more than twice as much as stops 10%% away" % (100 * (1 - plan["stop"] / plan["buy"]))))
    if plan["sell"] - plan["buy"] < 0.10: out.append((True, "The target is under 10 cents a share, too small to count on Trade The Pool"))
    return out


def big(v): return "%.0f million" % (v / 1e6) if v >= 1e7 else "%.1f million" % (v / 1e6) if v >= 1e6 else "{:,.0f}".format(v)


def numbers():
    """{ticker: the SEC's company number}, straight from the SEC. (newday.companies leaves out what the backtest couldn't place. Here every company that can be found should be checked.)"""
    return {x["ticker"]: x["cik_str"] for x in json.loads(SH.web("https://www.sec.gov/files/company_tickers.json")).values()}


def news(s, since, **kw):
    """The newest headline since the morning of that day in New York, or None."""
    for x in F.get("/v1beta1/news", symbols=s, limit=10, sort="desc", start=F.utc(since, 0, 0), **kw).get("news") or []:
        if len(x.get("symbols") or []) <= 3: return dict(words=x["headline"], at=int(datetime.datetime.fromisoformat(x["created_at"].replace("Z", "+00:00")).timestamp()), url=x["url"] if str(x.get("url", "")).startswith("https://") else "")
    return None


def score(A, plan, close=390):
    """How a plan went on its day. A: [720 x o h l c v] from 4:00. The same code as the test, read from the drawn lines. {what, bought, sold, times: profit in units of risk}, without costs."""
    t = C.night(dict(s="", A=A, yh=plan["buy"] - 0.01), STOP, TIMES, close - 5 - 5, 0.0, drawn=True)
    if t is None: return dict(what="no trade", times=0.0)
    e, x = t["e"], t["px"]; return dict(what="stopped" if t["stopped"] else "sold" if x >= plan["sell"] - 0.006 else "out at the end", bought=round(e, 2), sold=round(x, 2), times=round((x - e) / (plan["buy"] - plan["stop"]), 2))


def score_dip(A, plan, close=390):
    """The same for a break-and-dip plan, with the code of its test (N2) and the plan's own prices. It can't see whether a candle with a wick showed up."""
    line = plan["buy"] + 0.01; w = A[S.O4:S.O4 + 90]; t = C.dip(dict(s="", A=S.ff(A), yh=plan["buy"]), 1 - plan["stop"] / line, "half" if plan["half"] else "3R", close - 5 - 5, 0.0, plan["half"], plan["sell"])
    if t is None: return dict(what="broke, but no dip to buy" if np.nanmax(np.append(w[:, 1], 0)) >= line - 1e-4 else "no break", times=0.0)
    e, x = t["e"], t["px"]; a, b = t.get("parts", (x, x)); what = "stopped" if t["stopped"] else "hit the target" if b >= plan["sell"] - 0.006 else "half sold, the rest at the buy price" if a >= (plan["half"] or 1e9) - 0.006 and b <= e + 0.006 else "out at the end"
    return dict(what=what, bought=round(e, 2), sold=round(x, 2), times=round((x - e) / (line - plan["stop"]), 2))


def record(idea="n1", text=None):
    """An idea's own test, from its results file: trades, profit, share won, first and last year, and how many of its versions made money."""
    text = text or open(os.path.join(HERE, "results", idea + ".txt")).read(); v = re.findall(r"n=\s*\d+ net \$\s*(-?\d+)", text.split("WALK-FORWARD")[0]); m = re.search(r"walk-forward (\d{4})-(\d{4})\s+n=\s*(\d+) net \$\s*(-?\d+) \(\s*([+-][\d.]+)%.*?win (\d+)%", text); return dict(years=[int(m[1]), int(m[2])], n=int(m[3]), net=int(m[4]), ret=float(m[5]), won=int(m[6]), versions=len(v), made=sum(float(x) > 0 for x in v))


def minutes(syms, d, **kw):
    """{ticker: 960 one-minute bars from 4:00 to 20:00}, as far as the free plan shows them."""
    end = min(datetime.datetime.now(UTC) - datetime.timedelta(minutes=16), datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(19, 59), ET)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"); B = F.bars(sorted(syms), "1Min", F.utc(d, 4, 0), end, **kw); return {s: F.grid(B.get(s, []), 4, 960) for s in syms}


def night(folder, picks, now=None):
    d, n = evening(now); t0 = int((now or datetime.datetime.now(UTC)).timestamp()); L = listing(); before = cal.previous_sessions(d, 35)[0]; own = bool(picks)
    if own:
        bad = [s for s in picks if s not in L]
        if bad: raise SystemExit("Not on any US exchange's list today: " + ", ".join(bad))
        raw, adj = (newday.daily(picks, before, d, a) for a in ("raw", "split"))
        bad = [s for s in picks if not raw.get(s) or raw[s][-1][0] != d]
        if bad: raise SystemExit("No trades on %s: %s" % (d, ", ".join(bad)))
    else:
        U = [s for s, x in L.items() if s.isalpha() and s.isupper() and len(s) <= 5 and not x["fund"]]; raw, adj = (newday.daily(U, before, d, a) for a in ("raw", "split")); picks = rule(raw, adj, L, n, "Q")
        if not picks: raise SystemExit("No stock on Nasdaq fits the tested rule tonight.")
    days = cal.previous_sessions(d, 2) + [d]; M = {x: minutes(picks, x) for x in days}; old = (datetime.date.fromisoformat(d) - datetime.timedelta(days=400)).isoformat(); H, HR = (newday.daily(picks, old, d, a) for a in ("split", "raw")); ciks, reports, out = numbers(), newday.covers(d), []
    try: notes = json.load(open(os.path.join(folder, "notes.json")))
    except FileNotFoundError: notes = {}
    hand = notes.get(n, {})
    T = ND.read(); recent = (datetime.date.fromisoformat(d) - datetime.timedelta(days=FRESH)).isoformat()
    for s in picks:
        ok, why, y = tested(s, raw[s], adj[s], L[s]["fund"], n); plan = lines(raw[s][-1][2]); fac = {a[0]: a[4] / r[4] for a, r in zip(H[s], HR[s]) if r[4]}; f_of = lambda e: ([fac[k] for k in sorted(fac) if k <= e][-1:] or [fac[min(fac)]])[0]
        cik = ciks.get(s); mine = hand.get(s, {}); c0 = raw[s][-1][4]; jump = adj[s][-1][4] / adj[s][-2][4] - 1 if len(adj[s]) > 1 else 0; sh = mine.get("shares") or newday.shares_now({k: v for k, v in (reports.get(cik) or {}).items() if k >= recent}, d, f_of); merged = F.merged(sorted(fac.items()), d, fac[max(fac)]); A = M[d][s]; late = A[720:]; late = late[late[:, 4] > 0]
        if mine.get("plan"): plan = theirs(mine["plan"]); ok, why = runner(raw[s], adj[s], L[s]["fund"], plan["buy"])
        levels = [("Break" if plan.get("whose") else "Buy", plan["buy"])] + ([("Half", plan["half"])] if plan.get("half") else []) + [("Target" if plan.get("whose") else "Sell", g) for g in plan.get("goals", [plan["sell"]])]; odds = [(w, g, ND.chance(T[1], jump, g / c0 - 1)) for w, g in levels]
        out.append(dict(s=s, status=mine.get("status"), odds=odds if odds[0][2] is not None else [], kind=50 if jump >= 0.5 - 1e-8 else 20, days=T[0][50 if jump >= 0.5 - 1e-8 else 20], name=L[s]["name"], ok=ok, why=why, close=raw[s][-1][4], high=raw[s][-1][2], now=float(late[-1, 3]) if len(late) else raw[s][-1][4], plan=plan, candles=chart([(x, M[x][s]) for x in days], d), today=today(y), checks=[(bool(w), str(t)) for w, t in mine.get("notes", [])] + [x for x in checks(L[s], sh, merged, FI.company(cik) if cik else None, plan, t0, on_the_way(adj[s], plan)) if not any(w in x[1] for w in mine.get("drop", []))], news=news(s, days[0])))
    os.makedirs(folder, exist_ok=True); p = os.path.join(folder, "night.json"); N = json.load(open(p))["nights"] if os.path.exists(p) else []
    for x in N:                                                     # write down how the earlier plans went
        for q in x["plans"]:
            if "went" not in q and x["day"] <= d: q["went"] = (score_dip if q["plan"].get("whose") else score)(minutes([q["s"]], x["day"])[q["s"]][:720], q["plan"], cal.close_minute(x["day"]))
    N = [x for x in N if x["day"] != n] + [dict(day=n, own=own, plans=[dict(s=x["s"], plan=x["plan"]) for x in out])]
    line = pasted(n, [(x["s"], x["plan"]) for x in out]); json.dump(dict(line=line, pine=indicator(line), account=notes.get("account"), day=n, last=d, since=days[0], own=own, made=t0, flat=330 + cal.close_minute(n) - 10, record=record("n2" if any(x["plan"].get("whose") for x in out) else "n1"), stocks=out, nights=N), open(p, "w"), separators=(",", ":")); shutil.copy(os.path.join(HERE, "tonight.html"), os.path.join(folder, "index.html")); return out


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-") or len(sys.argv) > 5: raise SystemExit(__doc__)
    for x in night(sys.argv[1], [s.upper() for s in sys.argv[2:]]): print("%-6s buy over %.2f (at most %.2f)  stop %.2f  sell %.2f  %s\n       %s" % (x["s"], x["plan"]["buy"], x["plan"]["most"], x["plan"]["stop"], x["plan"]["sell"], "the tested kind" if x["ok"] else "not the tested kind: " + ", ".join(x["why"]), "\n       ".join(("! " if w else "  ") + t for w, t in x["checks"])))
