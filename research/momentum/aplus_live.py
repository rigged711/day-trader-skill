"""A+ live: Momentum's A+ long, watched live on the free Alpaca feed. Signals only, for practice.

THIS SETUP HAS NO PROVEN EDGE. The old results (+0.31R to +0.59R a trade) came from a backtest bug: when the entry candle also
hit the stop, the trade was dropped instead of counted as a loss. Replayed tick by tick it lost about 0.08R a trade over
2024-26 (../bot/REPORT.md). Don't put money on it.

It never places an order. Each minute from 9:30 to 10:30 ET it:
  1. reads the top gainers (Alpaca movers screener) and keeps stocks up 60%+ with a prior close of $1-20;
  2. reads their 1-minute bars from 4:00 ET on the free real-time IEX feed;
  3. looks for the A+ setup on the candle that just closed:
     trend   9 EMA > 20 EMA > 50 EMA and the candle before closed above the 9 EMA;
     flush   the candle's low is under the previous low and the 9 EMA, but above the lowest low of the 10 before;
     control the buy price is 10%+ above VWAP (from 4:00) and 60%+ above the prior close;
  4. prints the order to place right away:
     buy-stop at the reclaim (the higher of the previous low and the 9 EMA, + 1 cent), limit 5 cents above,
     good for 3 candles; stop 1 cent under the flush low (at most 10% away); sell all at 1.5R; size at 0.5% risk
     (the most allowed), at most 40% of the account;
  5. follows it: FILLED when price trades through the buy-stop (first setup per stock is then used up),
     CANCEL if price breaks the flush low first, EXPIRED after 3 candles (then it keeps watching that stock).

Safety: stops for the day at a 2% paper loss, on 3 feed errors in a row, on a kill switch (a file named KILL in the state
folder), on holidays, and skips any stock whose newest trade is over 3 minutes old (halted or stale).

Usage:
  python3 aplus_live.py --account 25000             run live (start before 9:30 ET; stops at 10:31)
  python3 aplus_live.py --replay 2026-12-11 --symbols YSXT,XTLB   replay a past day minute by minute
Options: --risk 0.005 (fraction of the account risked a trade, 0.005 at most). Alerts also go to ~/momentum_paper/aplus_live.jsonl.
Keys: APCA_API_KEY_ID and APCA_API_SECRET_KEY, or a file named by ALPACA_HDR holding the two header lines.
"""
import argparse, datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
DATA = "https://data.alpaca.markets"
STATE = os.path.expanduser(os.environ.get("MOMENTUM_PAPER", "~/momentum_paper"))        # outside the repo
LOG = os.path.join(STATE, "aplus_live.jsonl")
MAX_RISK, DAY_STOP, STALE = 0.005, 0.02, 3
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import market_calendar as cal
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


class FeedError(Exception):
    pass


def get(path, params):
    """One request. A failure raises, so it can't be mistaken for 'nothing traded'."""
    last = "no answer"
    url = DATA + path + "?" + urllib.parse.urlencode(params)
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(5); continue
            if e.code in (401, 403): sys.exit("Alpaca refused the request (%d): check the API keys." % e.code)
            raise FeedError("HTTP %d" % e.code)
        except (OSError, ValueError) as e:
            last = str(e)[:80]; time.sleep(2)
    raise FeedError(last)


def gainers(day):
    """{symbol: prior close} for movers up 60%+ with a prior close of $1-20. Until 9:30 the feed still holds the previous
    session's movers, so a list that wasn't updated today after the open is ignored."""
    out = {}; d = get("/v1beta1/screener/stocks/movers", {"top": 50})
    t = datetime.datetime.fromisoformat(d.get("last_updated", "2000-01-01T00:00:00")[:19] + "+00:00").astimezone(ET)
    if t.date().isoformat() != day or (t.hour, t.minute) < (9, 30): return out
    for g in d.get("gainers", []):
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
        self.account, self.risk, self.out = account, min(risk, MAX_RISK), out
        self.armed, self.used, self.seen, self.open, self.day_r = {}, set(), set(), {}, 0.0

    def halted(self):
        if os.path.exists(os.path.join(STATE, "KILL")): return "kill switch is on"
        if self.day_r <= -DAY_STOP + 1e-9: return "daily loss limit: %.1f%% on paper" % (100 * self.day_r)
        return None

    def result(self, day, j, s, a, ev, r):
        got = r * a["shares"] * (a["buy"] - a["stop"]) / self.account; self.day_r += got
        self.log(dict(day=day, t=hm(j), sym=s, ev=ev, pct=round(100 * got, 3), msg="%s %s %s: %+.2f%% of the account on paper, %+.2f%% on the day (before costs)." % (hm(j + 1), s, ev, 100 * got, 100 * self.day_r)))

    def log(self, rec):
        self.out(rec["msg"])
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f: f.write(json.dumps(rec) + "\n")

    def step(self, day, j, bars, pcs):
        """Candle j just closed: update armed orders, then look for new setups."""
        for s, a in list(self.open.items()):                  # paper trades already in: stop first, then target
            B = bars.get(s); b = B[j] if B else None
            if b is None: continue
            if b[2] <= a["stop"]: del self.open[s]; self.result(day, j, s, a, "STOPPED", -1.0)
            elif b[1] >= a["target"]: del self.open[s]; self.result(day, j, s, a, "TARGET", 1.5)
        for s, a in list(self.armed.items()):
            B = bars.get(s); b = B[j] if B else None
            if b is None: continue
            if b[2] <= a["stop"] and b[1] >= a["buy"]:         # both in one candle: assume it filled, then stopped
                self.used.add(s); del self.armed[s]; self.result(day, j, s, a, "FILLED AND STOPPED in one candle", -1.0)
            elif b[2] <= a["stop"]:
                self.log(dict(day=day, t=hm(j), sym=s, ev="CANCEL", msg="%s %s CANCEL: broke the flush low before the buy-stop." % (hm(j + 1), s))); del self.armed[s]
            elif b[1] >= a["buy"]:
                self.used.add(s); del self.armed[s]; self.open[s] = a
                self.log(dict(day=day, t=hm(j), sym=s, ev="FILLED", msg="%s %s TRADED THROUGH %.2f: if your order filled, stop %.2f and target %.2f stay as placed. Done with %s today." % (hm(j + 1), s, a["buy"], a["stop"], a["target"], s)))
            elif j >= a["until"]:
                self.log(dict(day=day, t=hm(j), sym=s, ev="EXPIRED", msg="%s %s EXPIRED: cancel the buy-stop; still watching." % (hm(j + 1), s))); del self.armed[s]
        if not (O <= j < END): return
        if self.halted():
            if not getattr(self, "told", None): self.told = True; self.log(dict(day=day, t=hm(j), sym="", ev="HALT", msg="%s HALT: %s. No more setups today." % (hm(j + 1), self.halted())))
            return
        for s, B in bars.items():
            if s in self.used or s in self.armed or s not in pcs: continue
            r = check(B, pcs[s], j)
            if not r: continue
            buy, stop = r; vw = vwap(B, j)
            if (s, j) in self.seen: continue
            self.seen.add((s, j))
            why = None
            if not any(b and b[4] > 0 for b in B[max(0, j - STALE + 1):j + 1]): why = "no trade in the last %d minutes (halted or stale data)" % STALE
            elif not 0 < (buy - stop) / buy <= 0.10: why = "stop %.1f%% away (over 10%%)" % (100 * (buy - stop) / buy)
            elif buy < 1.6 * pcs[s]: why = "under 60% above the prior close"
            elif vw and buy < 1.10 * vw: why = "only %.1f%% above VWAP %.2f (needs 10%%)" % (100 * (buy / vw - 1), vw)
            if why:
                self.log(dict(day=day, t=hm(j), sym=s, ev="SKIP", msg="%s %s flush seen, SKIP: %s." % (hm(j + 1), s, why))); continue
            tgt = round(buy + 1.5 * (buy - stop), 2)
            sh = int(min(self.risk * self.account / (buy - stop), 0.4 * self.account / buy))
            if sh < 1: continue
            self.armed[s] = dict(buy=buy, stop=stop, target=tgt, until=j + 3, shares=sh)
            self.log(dict(day=day, t=hm(j), sym=s, ev="ARM", buy=buy, stop=stop, target=tgt, shares=sh,
                          msg="%s %s A+ SETUP: BUY-STOP %.2f (limit %.2f), %d shares. Stop %.2f, target %.2f (1.5R). Good until %s. VWAP %.2f, prior close %.2f." % (
                              hm(j + 1), s, buy, buy + 0.05, sh, stop, tgt, hm(j + 4), vw or 0, pcs[s])))


def live(args):
    day = datetime.datetime.now(ET).date().isoformat()
    if not cal.is_session(day): print("%s: the market is closed. Try --replay on a past day." % day); return
    w = Watch(args.account, args.risk); pcs = {}; errors = 0
    print("A+ live %s: watching 9:30-10:30 ET. Signals only; place orders yourself (paper first)." % day)
    while True:
        now = datetime.datetime.now(ET); j = (now.hour - 4) * 60 + now.minute - 1     # the candle that just closed
        if j >= END + 4 and not w.armed: print("10:30 passed: done for today."); return
        if j >= O:
            try:
                new = [s for s in gainers(day) if s not in pcs]
                if new: pcs.update({s: v for s, v in prior_closes(new, day).items() if 1 <= v < 20})      # the official prior close
                if pcs: w.step(day, j, minute_bars(sorted(pcs), day, now.replace(second=0, microsecond=0)), pcs)
                errors = 0
            except FeedError as e:
                errors += 1; print("%s data problem %d of 3: %s" % (hm(j + 1), errors, e))
                if errors >= 3: w.log(dict(day=day, t=hm(j), sym="", ev="HALT", msg="%s HALT: 3 data errors in a row. Cancel any waiting order and check open trades by hand." % hm(j + 1))); return
        nxt = (now + datetime.timedelta(minutes=1)).replace(second=3, microsecond=0)
        time.sleep(max(1, (nxt - datetime.datetime.now(ET)).total_seconds()))


def replay(args):
    syms = args.symbols.split(",")
    pcs = {s: v for s, v in prior_closes(syms, args.replay).items() if 1 <= v < 20}; bars = minute_bars(syms, args.replay)
    print("Replay %s, prior closes %s" % (args.replay, {s: round(v, 2) for s, v in pcs.items()}))
    w = Watch(args.account, args.risk)
    for j in range(O - 1, END + 4): w.step(args.replay, j, bars, pcs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--account", type=float, default=25000)
    ap.add_argument("--risk", type=float, default=MAX_RISK, help="fraction of the account a trade, 0.005 at most")
    ap.add_argument("--replay", help="YYYY-MM-DD: replay a past day")
    ap.add_argument("--symbols", help="with --replay: comma-separated symbols")
    a = ap.parse_args()
    replay(a) if a.replay else live(a)
