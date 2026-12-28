"""Market data for the paper trader: Alpaca's data host only, read only. There is no order or account code in this folder.
Keys: APCA_API_KEY_ID and APCA_API_SECRET_KEY, or a file named by ALPACA_HDR with the two header lines."""
import datetime, json, os, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import numpy as np

HOST = "https://data.alpaca.markets"
ET = ZoneInfo("America/New_York")


class FeedError(Exception):
    pass


def headers():
    if os.environ.get("APCA_API_KEY_ID"):
        return {"APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ.get("APCA_API_SECRET_KEY", "")}
    p = os.environ.get("ALPACA_HDR")
    if p and os.path.exists(p): return dict(l.strip().split(": ", 1) for l in open(p) if ": " in l)
    raise FeedError("no data keys: set APCA_API_KEY_ID and APCA_API_SECRET_KEY, or ALPACA_HDR")


def get(path, tries=3, **p):
    """One GET. A failure always raises; it never looks like 'no data'."""
    url = HOST + path + "?" + urllib.parse.urlencode(p); last = ""
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=20) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            last = "HTTP %d" % e.code
            if e.code in (400, 401, 403, 404, 422): raise FeedError("Alpaca refused the request (%d): %s" % (e.code, e.read()[:120].decode("utf-8", "replace")))
            time.sleep(1 + 2 * a)
        except (OSError, ValueError) as e: last = str(e)[:80]; time.sleep(1 + a)
    raise FeedError("Alpaca did not answer: " + last)


def stamp(day, minute):
    t = datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time(9, 30), ET) + datetime.timedelta(minutes=minute)
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def day_bars(sym, days, feed):
    """{day: [390, 6] array of open high low close volume vwap, minutes from 9:30; empty minutes are NaN}."""
    out = {d: np.full((390, 6), np.nan) for d in days}; tok = None
    while True:
        p = dict(symbols=sym, timeframe="1Min", start=stamp(days[0], 0), end=stamp(days[-1], 389), limit=10000, adjustment="split", feed=feed)
        if tok: p["page_token"] = tok
        d = get("/v2/stocks/bars", **p)
        for x in (d.get("bars") or {}).get(sym, []):
            t = datetime.datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(ET); k = (t.hour - 9) * 60 + t.minute - 30; day = t.date().isoformat()
            if day in out and 0 <= k < 390: out[day][k] = [x["o"], x["h"], x["l"], x["c"], x["v"], x.get("vw", x["c"])]
        tok = d.get("next_page_token")
        if not tok: return out


def quote(sym, now=None):
    """(bid, ask, age in seconds) from the real-time IEX quote."""
    q = get("/v2/stocks/%s/quotes/latest" % sym, feed="iex")["quote"]
    t = datetime.datetime.fromisoformat(q["t"][:19] + "+00:00"); now = now or datetime.datetime.now(datetime.timezone.utc)
    return float(q["bp"]), float(q["ap"]), (now - t).total_seconds()
