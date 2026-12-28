"""Tomorrow's charts. In the evening: lay out up to three stocks for the next session, with the buy, stop and sell lines of the night plan (PROTOCOL.md, round 5). The evening after: write down how each plan went.

  python3 tonight.py FOLDER TICKER [TICKER TICKER]     the owner's picks
  python3 tonight.py FOLDER                            an example night: the three stocks the tested rule would pick

FOLDER becomes the private page: index.html, indicator.txt, nights.json (every plan and how it went) and n/DAY.json (the candles). Put the last evening's nights.json in it first, or the record starts again.
The picks are the owner's and the candles are the exchanges': both stay in FOLDER and on the private page, never in this public repository. Read only: there is no broker login and no order code here."""
import bisect, csv, datetime, json, os, shutil, sys
import numpy as np
import data_fetch as F, filings as FI, market_calendar as cal, newday, shares as SH, smallcaps as C, stocks as S

HERE = os.path.dirname(os.path.abspath(__file__)); ET = F.ET; UTC = datetime.timezone.utc
STOP, TIMES = 0.10, 1.5                                        # the version of N1 that lost the least: stop 10% under the buy line, sell at 1.5 times the risk
RISK = 25                                                      # dollars at risk on a plan, for the record
MARKET = dict(Q="Nasdaq", N="the NYSE", A="NYSE American", P="NYSE Arca", Z="Cboe", V="IEX"); LATE = dict(D="it breaks a listing rule", E="its reports are late", H="it breaks a listing rule and its reports are late", Q="it is bankrupt", G="it is bankrupt", J="it is bankrupt", K="it is bankrupt")


def evening(now=None):
    """(the session that just ended, the next one). Today counts from 16 minutes after the close, when the free plan shows the last trades."""
    t = (now or datetime.datetime.now(UTC)).astimezone(ET); d = t.date().isoformat()
    if cal.is_session(d):
        m = t.hour * 60 + t.minute - 570
        if 0 <= m < cal.close_minute(d) + 16: raise SystemExit("The market is open, or closed less than 16 minutes ago. Tomorrow's lines need today's final prices: run this again after %s New York time." % (datetime.datetime(2000, 1, 1, 9, 30) + datetime.timedelta(minutes=cal.close_minute(d) + 16)).strftime("%-I:%M %p"))
        if m >= 0: return d, after(d)
    last = cal.previous_sessions(d, 1)[0]; return last, after(last)


def after(d):
    x = datetime.date.fromisoformat(d)
    while True:
        x += datetime.timedelta(days=1)
        if cal.is_session(x): return x.isoformat()


def lines(high):
    """The plan's four prices from the last session's high."""
    b = round(high + 0.01, 2); return dict(buy=b, most=round(C.CHASE * b, 2), stop=round((1 - STOP) * b, 2), sell=round((1 + TIMES * STOP) * b, 2))


def listing(text=None):
    """{ticker: dict(name, market, late, fund)} for everything listed today."""
    text = text or SH.web(newday.LIST).decode("latin1"); out = {}
    for r in csv.DictReader(text.splitlines(), delimiter="|"):
        s = r.get("Symbol") or ""; name = r.get("Security Name") or ""
        if s and r.get("Test Issue") == "N": out[s] = dict(name=name.split(" - ")[0].strip(), market=r["Listing Exchange"], late=(r.get("Financial Status") or "").strip(), fund=r["ETF"] == "Y" or bool(F.ETF.search(name)))
    return out


def tested(s, R, A, fund, n):
    """(is it the kind of stock N1 was tested on, why not, the day's row). R, A: raw and split-adjusted daily bars up to the last session; n: the next session."""
    c, a = R[-1][4], A[-1][4]; rows = np.array(F.rows_of(s, R + [(n, c, c, c, c, 0, 0)], A + [(n, a, a, a, a, 0, 0)], fund, max(len(R) - 1, 1)), dtype=F.ROW)
    if len(rows) < 2: return False, ["it only just started trading"], None
    y, t = rows[-2], rows[-1]; why = []; where = (y["c"] - y["l"]) / max(y["h"] - y["l"], 1e-9)
    if fund: why.append("it's a fund")
    if not 1 <= t["rawpc"] <= 20: why.append("it isn't between $1 and $20")
    if t["dv14"] >= 1e8: why.append("it trades over $100 million a day")
    if t["n"] < 10: why.append("it has traded for less than 10 days")
    if y["c"] < 1.2 * y["pc"]: why.append("it didn't close up 20% or more")
    if where < 0.75: why.append("it closed well under its high")
    if not (y["av14"] > 0 and y["v"] >= 5 * y["av14"]): why.append("its volume was under 5 times normal")
    if y["v"] < 1e6: why.append("it traded under 1 million shares")
    return not why, why, y


def rule(raw, adj, L, n):
    """The three stocks N1 would trade in the next session: the tested kind, most dollars traded first."""
    out = []
    for s, R in raw.items():
        A = adj.get(s)
        if not A or len(A) != len(R) or len(R) < 2 or R[-1][4] < 1.0 or R[-1][4] < 1.1 * R[-2][4] * A[-1][4] / max(R[-1][4], 1e-9) / max(A[-2][4] / max(R[-2][4], 1e-9), 1e-9) * 0 : continue
        ok, _, y = tested(s, R, A, L.get(s, {}).get("fund", False), n)
        if ok: out.append((float(y["c"] * y["v"]), s))
    return [s for _, s in sorted(out, reverse=True)[:3]]
