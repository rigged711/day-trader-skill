"""A+ live: Momentum's A+ long (README, "The best version"), watched live on the free Alpaca feed. Signals only.

It never places an order. Each minute from 9:30 to 10:30 ET it:
  1. reads the top gainers (Alpaca movers screener) and keeps stocks up 60%+ with a prior close of $1-20;
  2. reads their 1-minute bars from 4:00 ET on the free real-time IEX feed;
  3. looks for the A+ setup on the candle that just closed:
     trend   9 EMA > 20 EMA > 50 EMA and the candle before closed above the 9 EMA;
     flush   the candle's low is under the previous low and the 9 EMA, but above the lowest low of the 10 before;
     control the buy price is 10%+ above VWAP (from 4:00) and 60%+ above the prior close;
  4. prints the order to place right away:
     buy-stop at the reclaim (the higher of the previous low and the 9 EMA, + 1 cent), limit 5 cents above,
     good for 3 candles; stop 1 cent under the flush low (at most 10% away); sell all at 1.5R; size at 1% risk,
     at most 40% of the account;
  5. follows it: FILLED when price trades through the buy-stop (first setup per stock is then used up),
     CANCEL if price breaks the flush low first, EXPIRED after 3 candles (then it keeps watching that stock).

Backtest of this exact rule (round 44): setups found on IEX bars, filled on the full market with the 5-cent limit:
2024-25 73 trades +0.31R, 2026 42 trades +0.59R after costs. IEX sees part of the volume, so it catches about
80% of the setups the full feed shows. FILLED is read from IEX bars: check your broker for the real fill.

Usage:
  python3 aplus_live.py --account 25000             run live (start before 9:30 ET; stops at 10:31)
  python3 aplus_live.py --replay 2026-12-11 --symbols YSXT,XTLB   replay a past day minute by minute
Options: --risk 0.01 (fraction of the account risked a trade). Alerts are also written to trader/aplus_live.jsonl.
Keys: APCA_API_KEY_ID and APCA_API_SECRET_KEY, or a file named by ALPACA_HDR holding the two header lines.
"""
import argparse, datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
DATA = "https://data.alpaca.markets"
LOG = os.path.join(os.getcwd(), "trader", "aplus_live.jsonl")
O = 330                     # minute index of 9:30 ET, counting from 4:00 ET
END = O + 60                # flushes from 9:30 up to 10:29


def headers():
    h = {}
    if os.environ.get("APCA_API_KEY_ID"):
        h = {"APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ.get("APCA_API_SECRET_KEY", "")}
    elif os.environ.get("ALPACA_HDR"):
        for line in open(os.environ["ALPACA_HDR"]):
            if ": " in line:
                k, v = line.strip().split(": ", 1); h[k] = v
    return h


def get(path, params):
    url = DATA + path + "?" + urllib.parse.urlencode(params)
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(5); continue
            if e.code in (401, 403): sys.exit("Alpaca refused the request (%d): check the API keys." % e.code)
            return {}
        except Exception:
            time.sleep(2)
    return {}


def gainers():
    """{symbol: prior close} for movers up 60%+ with a prior close of $1-20."""
    out = {}
    for g in get("/v1beta1/screener/stocks/movers", {"top": 50}).get("gainers", []):
        pc = g["price"] - g["change"]
        if g["percent_change"] >= 60 and 1 <= pc < 20: out[g["symbol"]] = pc
    return out


def prior_closes(symbols, day):
    """Prior session's close from full-market daily bars (used in replay; free once the data is 15+ minutes old)."""
    start = (datetime.date.fromisoformat(day) - datetime.timedelta(days=10)).isoformat()
    d = get("/v2/stocks/bars", dict(symbols=",".join(symbols), timeframe="1Day", start=start, end=(datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat(), feed="sip", adjustment="split", limit=1000))
    out = {}
    for s, b in (d.get("bars") or {}).items():
        b = [x for x in b if x["t"][:10] < day]
        if b: out[s] = b[-1]["c"]
    return out


def minute_bars(symbols, day, until_utc=None):
    """{symbol: list of 720 [o,h,l,c,v] from 4:00 ET, forward-filled (volume 0) where nothing traded}."""
    start = datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time(4, 0), ET)
    end = until_utc or (start + datetime.timedelta(hours=12))
    out, tok = {s: [None] * 720 for s in symbols}, None
    while True:
        p = dict(symbols=",".join(symbols), timeframe="1Min", start=start.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
                 end=end.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z"), feed="iex", adjustment="split", limit=10000)
        if tok: p["page_token"] = tok
        d = get("/v2/stocks/bars", p)
        for s, bars in (d.get("bars") or {}).items():
            for x in bars:
                t = datetime.datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(ET)
                k = (t.hour - 4) * 60 + t.minute
                if 0 <= k < 720: out[s][k] = [x["o"], x["h"], x["l"], x["c"], x["v"]]
        tok = d.get("next_page_token")
        if not tok: break
    for s in out:
        last = None
        for k in range(720):
            if out[s][k] is None:
                if last is not None: out[s][k] = [last, last, last, last, 0]
            else: last = out[s][k][3]
    return out


def ema(xs, n):
    out, a, v = [], 2 / (n + 1), None
    for x in xs:
        if x is not None: v = x if v is None else v + a * (x - v)
        out.append(v)
    return out


def check(B, pc, j):
    """The A+ setup on candle j (closed). Returns (trigger, stop) or None."""
    if j < 61 or B[j] is None or B[j - 1] is None: return None
    c = [b[3] if b else None for b in B]
    e9, e20, e50 = ema(c, 9), ema(c, 20), ema(c, 50)
    o, h, l, cl, v = B[j]; pl = B[j - 1][2]
    if None in (e9[j - 1], e20[j - 1], e50[j - 1]): return None
    if not (e9[j - 1] > e20[j - 1] > e50[j - 1] and c[j - 1] > e9[j - 1] and c[j - 1] >= 1.3 * pc): return None
    lows = [b[2] for b in B[j - 11:j - 1] if b]
    if not lows or not (l < pl and l < e9[j] and l > min(lows)): return None
    return round(max(pl, e9[j]) + 0.01, 2), round(l - 0.01, 2)


def vwap(B, j):
    pv = vol = 0.0
    for b in B[:j + 1]:
        if b: pv += (b[1] + b[2] + b[3]) / 3 * b[4]; vol += b[4]
    return pv / vol if vol else None


def hm(k): return "%02d:%02d" % (4 + k // 60, k % 60)


class Watch:
    def __init__(self, account, risk, out=print):
        self.account, self.risk, self.out = account, risk, out
        self.armed, self.used, self.seen = {}, set(), set()

    def log(self, rec):
        self.out(rec["msg"])
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f: f.write(json.dumps(rec) + "\n")

    def step(self, day, j, bars, pcs):
        """Candle j just closed: update armed orders, then look for new setups."""
        for s, a in list(self.armed.items()):
            B = bars.get(s); b = B[j] if B else None
            if b is None: continue
            if b[2] <= a["stop"]:
                self.log(dict(day=day, t=hm(j), sym=s, ev="CANCEL", msg="%s %s CANCEL: broke the flush low before the buy-stop." % (hm(j + 1), s))); del self.armed[s]
            elif b[1] >= a["buy"]:
                self.used.add(s); del self.armed[s]
                self.log(dict(day=day, t=hm(j), sym=s, ev="FILLED", msg="%s %s TRADED THROUGH %.2f: if your order filled, stop %.2f and target %.2f stay as placed. Done with %s today." % (hm(j + 1), s, a["buy"], a["stop"], a["target"], s)))
            elif j >= a["until"]:
                self.log(dict(day=day, t=hm(j), sym=s, ev="EXPIRED", msg="%s %s EXPIRED: cancel the buy-stop; still watching." % (hm(j + 1), s))); del self.armed[s]
        if not (O <= j < END): return
        for s, B in bars.items():
            if s in self.used or s in self.armed or s not in pcs: continue
            r = check(B, pcs[s], j)
            if not r: continue
            buy, stop = r; vw = vwap(B, j)
            if (s, j) in self.seen: continue
            self.seen.add((s, j))
            why = None
            if not 0 < (buy - stop) / buy <= 0.10: why = "stop %.1f%% away (over 10%%)" % (100 * (buy - stop) / buy)
            elif buy < 1.6 * pcs[s]: why = "under 60% above the prior close"
            elif vw and buy < 1.10 * vw: why = "only %.1f%% above VWAP %.2f (needs 10%%)" % (100 * (buy / vw - 1), vw)
            if why:
                self.log(dict(day=day, t=hm(j), sym=s, ev="SKIP", msg="%s %s flush seen, SKIP: %s." % (hm(j + 1), s, why))); continue
            tgt = round(buy + 1.5 * (buy - stop), 2)
            sh = int(min(self.risk * self.account / (buy - stop), 0.4 * self.account / buy))
            self.armed[s] = dict(buy=buy, stop=stop, target=tgt, until=j + 3)
            self.log(dict(day=day, t=hm(j), sym=s, ev="ARM", buy=buy, stop=stop, target=tgt, shares=sh,
                          msg="%s %s A+ SETUP: BUY-STOP %.2f (limit %.2f), %d shares. Stop %.2f, target %.2f (1.5R). Good until %s. VWAP %.2f, prior close %.2f." % (
                              hm(j + 1), s, buy, buy + 0.05, sh, stop, tgt, hm(j + 4), vw or 0, pcs[s])))


def live(args):
    day = datetime.datetime.now(ET).date().isoformat()
    if datetime.datetime.now(ET).weekday() >= 5: print("Weekend: the market is closed. Try --replay on a past day."); return
    w = Watch(args.account, args.risk); pcs = {}
    print("A+ live %s: watching 9:30-10:30 ET. Signals only; place orders yourself (paper first)." % day)
    while True:
        now = datetime.datetime.now(ET); j = (now.hour - 4) * 60 + now.minute - 1     # the candle that just closed
        if j >= END + 4 and not w.armed: print("10:30 passed: done for today."); return
        if j >= O - 5:
            pcs.update(gainers())
            if pcs:
                cut = now.replace(second=0, microsecond=0)
                w.step(day, j, minute_bars(sorted(pcs), day, cut), pcs)
        nxt = (now + datetime.timedelta(minutes=1)).replace(second=3, microsecond=0)
        time.sleep(max(1, (nxt - datetime.datetime.now(ET)).total_seconds()))


def replay(args):
    syms = args.symbols.split(",")
    pcs = prior_closes(syms, args.replay); bars = minute_bars(syms, args.replay)
    print("Replay %s, prior closes %s" % (args.replay, {s: round(v, 2) for s, v in pcs.items()}))
    w = Watch(args.account, args.risk)
    for j in range(O - 1, END + 4): w.step(args.replay, j, bars, pcs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--account", type=float, default=25000)
    ap.add_argument("--risk", type=float, default=0.01)
    ap.add_argument("--replay", help="YYYY-MM-DD: replay a past day")
    ap.add_argument("--symbols", help="with --replay: comma-separated symbols")
    a = ap.parse_args()
    replay(a) if a.replay else live(a)
