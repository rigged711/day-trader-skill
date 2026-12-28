"""RETIRED. Momentum bot (the 10:30 long and the 10:00 short), kept only to replay past days. Signals only.

Why it is retired: its paper record lost money (16 trades, -24% at its old sizes), its stock list left out delisted stocks, and
on the free data plan it can't see today's full-market prices until 15 minutes later, so it could never act at 10:00 or 10:30.
The paper trader that replaced it is ../bot/paper.py.

It never places an order. It prints what the rules say and keeps a paper record in trader/momentum_bot.json.
To act on a signal, take it to /trader-risk and /trader-broker, which ask for your yes (paper by default).

Rules (from the backtests, 2024-2026, 1-minute bars):
  LONG  (Momentum's screener + hot filter)
    Night before: Momentum's 5 filters (price $1-20, volume >= 5M, volume >= 2x its 20-day average,
    shares outstanding < 20M per SEC filings, market cap < $2B). Rank by how close each closed to its high.
    10:30 next day: walk down the list; the first pick whose 9:30-10:30 hour closed green is the signal.
    Buy at the 10:31 open, stop at the first-hour low (at most 20% away), sell half at +20%,
    then trail the rest under the last 15 minutes' low; flat by 15:25.
    Hot filter: take it only if the last 10 long signals (taken or not) were net profitable.
    Trend filter (Momentum's VWAP and EMAs, round 12): take it only if, on the 10:25-10:30 five-minute bar, the price
    is above VWAP (from 9:30) and the 9 EMA > 20 EMA > 50 EMA (5-minute bars from 4:00). Signals that fail still count
    in the hot filter's record, as in the backtest.
  SHORT (gap-ups that fail at the pre-market high; round 11 version)
    10:00: stocks with a prior close of $1-20 that opened 60%+ up at $3 or more and trade under their
    pre-market high. Signal on the one with the most pre-market dollar volume. Short the break of its
    9:55-10:00 low, stop above the high of day at entry (3% to 25% away), cover at 2R or 15:25.
    Needs shares to borrow; the backtest charged 1% a trade.
  SIZE: risk 0.5% of the account to the stop, and at most 40% (long) or 20% (short) of the account in the trade.

Commands (times are US Eastern; each takes --date YYYY-MM-DD to replay a past day):
  screen    after the close: run the 5 filters, save the ranked list for the next session
  long      at or after 10:31: the long signal for today, with the hot-filter verdict
  short     at or after 10:01: the short signal for today
  record    after 16:00: score today's signals by the rules (taken or not) and update the record
  status    the record, the hot filter and paper P&L
  backfill  --days N: replay the last N sessions (screen, long, short, record) to seed the record

Data: Alpaca market data (free plan, SIP). Keys come from APCA_API_KEY_ID and APCA_API_SECRET_KEY, or from a
file named by ALPACA_HDR holding the two header lines. A network proxy that adds the headers works too.
SEC shares outstanding need a User-Agent with your name and email: SEC_USER_AGENT or trader/config.json.
"""
import argparse, datetime, importlib.util, json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
_spec = importlib.util.spec_from_file_location("scan", os.path.join(REPO, "trader-scanner", "scan.py"))
scan = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(scan)

sys.path.insert(0, os.path.join(HERE, "..", "bot"))
import market_calendar as cal

STATE_DIR = os.path.expanduser(os.environ.get("MOMENTUM_BOT", "~/momentum_paper/old_bot"))      # outside the repo
STATE = os.path.join(STATE_DIR, "momentum_bot.json")
CACHE = os.path.join(STATE_DIR, "cache")
DATA = "https://data.alpaca.markets/v2/stocks/bars"
COST = 0.003          # a side, as in the backtests
BORROW = 0.01         # a short trade

# ---------------------------------------------------------------- plumbing
def headers():
    h = {}
    if os.environ.get("APCA_API_KEY_ID"):
        h = {"APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ.get("APCA_API_SECRET_KEY", "")}
    elif os.environ.get("ALPACA_HDR"):
        for line in open(os.environ["ALPACA_HDR"]):
            if ": " in line:
                k, v = line.strip().split(": ", 1); h[k] = v
    return h

def alpaca(params):
    url = DATA + "?" + urllib.parse.urlencode(params)
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(15); continue
            if e.code in (401, 403):
                why = e.read()[:150].decode("utf-8", "replace")
                sys.exit("Alpaca refused the request (%d): %s" % (e.code, "the free plan has no full-market data from the last 15 minutes" if "recent SIP" in why else "check the API keys. " + why))
            if e.code in (400, 422): return {}
            time.sleep(2 * (a + 1))
        except (OSError, ValueError):
            time.sleep(2 * (a + 1))
    sys.exit("Alpaca did not answer after 5 tries. Stopping: guessing with missing prices would pick the wrong stock.")

def bars(symbols, timeframe, start, end):
    out = {}; tok = None
    while True:
        p = dict(symbols=",".join(symbols), timeframe=timeframe, start=start, end=end, limit=10000, adjustment="split", feed="sip")
        if tok: p["page_token"] = tok
        d = alpaca(p)
        for s, b in (d.get("bars") or {}).items(): out.setdefault(s, []).extend(b)
        tok = d.get("next_page_token")
        if not tok: return out
        time.sleep(0.3)

def load_state():
    if os.path.exists(STATE): return json.load(open(STATE))
    return {"lists": {}, "signals": {}, "record": {"long": [], "short": []}}

def save_state(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(STATE, "w"), indent=1)

def et_offset(day):
    return scan.eastern_offset(datetime.datetime.combine(day, datetime.time(15)))   # hours, -4 or -5

def utc(day, hh, mm):
    return (datetime.datetime.combine(day, datetime.time(hh, mm)) - datetime.timedelta(hours=et_offset(day))).strftime("%Y-%m-%dT%H:%M:%SZ")

def minutes(blist, day):
    """1-minute bars -> {minute after 4:00 ET: (o, h, l, c, v)}"""
    off = et_offset(day); out = {}
    for b in blist:
        t = datetime.datetime.strptime(b["t"][:16], "%Y-%m-%dT%H:%M") + datetime.timedelta(hours=off)
        out[(t.hour - 4) * 60 + t.minute] = (b["o"], b["h"], b["l"], b["c"], b["v"])
    return out

OPEN, M1030, M1000, FLAT = 330, 390, 360, 685   # FLAT = 15:25, the exit time every backtest used
SHORT_GAP, SHORT_MIN_OPEN = 0.6, 3.0
LONG_SIZE, SHORT_SIZE, MAX_RISK = 0.40, 0.20, 0.005

def position(entry, stop, cap):
    """Fraction of the account to put in: 0.5% at risk to the stop, never more than cap."""
    dist = abs(entry - stop) / entry
    return min(MAX_RISK / dist, cap) if dist > 0 else 0.0

def filled(m, k0, k1):
    """forward-filled list of (o, h, l, c, v) for minutes k0..k1-1"""
    out = []; last = None
    for k in range(k0, k1):
        if k in m: out.append(m[k]); last = m[k][3]
        elif last is not None: out.append((last, last, last, last, 0))
        else: out.append(None)
    return out

def universe():
    os.makedirs(CACHE, exist_ok=True); f = os.path.join(CACHE, "symbols.json")
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < 7 * 86400: return json.load(open(f))
    texts = {n: scan.http_get(scan.NASDAQ_URL + n) for n in scan.NASDAQ_FILES}
    syms = sorted(s for s, _ in scan.build_universe(texts)[0] if s.isalpha())
    json.dump(syms, open(f, "w")); return syms

def sec_agent():
    ua = os.environ.get("SEC_USER_AGENT")
    cfg = os.path.join(STATE_DIR, "config.json")
    if not ua and os.path.exists(cfg): ua = json.load(open(cfg)).get("sec_user_agent")
    return ua

def shares_table(day):
    """ticker -> latest shares outstanding filed at least 14 days before day (SEC XBRL frames)"""
    ua = sec_agent()
    if not ua: return None
    os.makedirs(CACHE, exist_ok=True)
    tk = os.path.join(CACHE, "company_tickers.json")
    if not os.path.exists(tk) or time.time() - os.path.getmtime(tk) > 7 * 86400:
        req = urllib.request.Request("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": ua})
        open(tk, "wb").write(urllib.request.urlopen(req, timeout=60).read())
    cik_tk = {}
    for v in json.load(open(tk)).values(): cik_tk.setdefault(v["cik_str"], []).append(v["ticker"].upper())
    lim = (day - datetime.timedelta(days=14)).isoformat(); best = {}
    y, q = day.year, (day.month - 1) // 3 + 1
    for _ in range(5):
        name = "CY%dQ%dI.json" % (y, q); f = os.path.join(CACHE, name)
        if not os.path.exists(f) or (time.time() - os.path.getmtime(f) > 86400 and (y, q) >= (day.year, (day.month - 1) // 3)):
            try:
                req = urllib.request.Request("https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/" + name, headers={"User-Agent": ua})
                open(f, "wb").write(urllib.request.urlopen(req, timeout=60).read())
            except urllib.error.HTTPError:
                open(f, "w").write('{"data": []}')
        for r in json.load(open(f)).get("data", []):
            if r["end"] <= lim:
                for t in cik_tk.get(r["cik"], []):
                    if t not in best or r["end"] > best[t][0]: best[t] = (r["end"], r["val"])
        q -= 1
        if q == 0: y, q = y - 1, 4
    return {t: v for t, (e, v) in best.items()}

def daily_history(day, lookback=45):
    """{sym: [(date, o, h, l, c, v), ...]} up to and including day, for the whole universe"""
    syms = universe(); start = (day - datetime.timedelta(days=lookback)).isoformat()
    end = utc(day, 19, 59); out = {}
    for i in range(0, len(syms), 100):
        for s, b in bars(syms[i:i + 100], "1Day", start, end).items():
            out[s] = [(x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"]) for x in b]
        time.sleep(0.3)
    return out

def next_session(day):
    d = day + datetime.timedelta(days=1)
    while not cal.is_session(d): d += datetime.timedelta(days=1)
    return d

def prev_session(day):
    d = day - datetime.timedelta(days=1)
    while not cal.is_session(d): d -= datetime.timedelta(days=1)
    return d

# ---------------------------------------------------------------- the rules
def screen(day, st, hist=None, shares=None):
    hist = hist or daily_history(day)
    if shares is None and sec_agent(): shares = shares_table(day)
    picks = []
    for s, R in hist.items():
        if not R or R[-1][0] != day.isoformat() or len(R) < 22: continue
        d, o, h, l, c, v = R[-1]
        avg = sum(r[5] for r in R[-21:-1]) / 20
        if not (1 <= c < 20) or v < 5e6 or avg <= 0 or v < 2 * avg: continue
        sh = shares.get(s) if shares else None
        if shares is not None and (sh is None or sh >= 20e6 or sh * c >= 2e9): continue
        picks.append(dict(sym=s, close=c, near_high=round((c - l) / (h - l), 3) if h > l else 1.0,
                          day_gain=round(c / R[-2][4] - 1, 4), rel_vol=round(v / avg, 2), shares=sh))
    picks.sort(key=lambda p: -p["near_high"])
    nxt = next_session(day).isoformat()
    st["lists"][nxt] = dict(screened=day.isoformat(), picks=picks, float_checked=shares is not None)
    return picks, nxt

def long_signal(day, st):
    lst = st["lists"].get(day.isoformat())
    if not lst: return None, "no screener list for %s: run screen on the session before" % day
    syms = [p["sym"] for p in lst["picks"]]
    if not syms: return None, "the screener found no stocks"
    got = {}
    for i in range(0, len(syms), 50):
        got.update(bars(syms[i:i + 50], "1Min", utc(day, 4, 0), utc(day, 16, 0)))
    for p in lst["picks"]:
        m = minutes(got.get(p["sym"], []), day)
        if OPEN not in m or (M1030 - 1) not in m and not any(k in m for k in range(OPEN + 50, M1030)): continue
        hour = [x for x in filled(m, OPEN, M1030) if x]
        if not hour: continue
        o0 = hour[0][0]; c60 = hour[-1][3]; low = min(x[2] for x in hour)
        if c60 <= o0: continue
        entry = m[M1030][0] if M1030 in m else c60
        stop = max(low, entry * 0.8)
        if stop >= entry: continue
        tr = trend(m)
        return dict(rule="long", day=day.isoformat(), sym=p["sym"], entry=round(entry, 4), stop=round(stop, 4),
                    target_half=round(entry * 1.2, 4), screen=p, trend_ok=tr["ok"], trend=tr), None
    return None, "no pick had a green first hour"

def ema_last(xs, n):
    a = 2 / (n + 1); v = None
    for x in xs:
        if x is None: continue
        v = x if v is None else v + a * (x - v)
    return v

def trend(m):
    """Momentum's VWAP + EMA check on the 5-minute bar 10:25-10:30: above VWAP (from 9:30) and 9 > 20 > 50 EMA"""
    mins = filled(m, 0, M1030); closes = []; pv = vv = 0.0
    for j in range(M1030 // 5):
        seg = [x for x in mins[5 * j:5 * j + 5] if x]
        if not seg: closes.append(None); continue
        h = max(x[1] for x in seg); l = min(x[2] for x in seg); c = seg[-1][3]; v = sum(x[4] for x in seg)
        closes.append(c)
        if 5 * j >= OPEN: pv += (h + l + c) / 3 * v; vv += v
    c = closes[-1]; vwap = pv / vv if vv else None
    e9, e20, e50 = ema_last(closes, 9), ema_last(closes, 20), ema_last(closes, 50)
    ok = bool(c and vwap and e9 and e20 and e50 and c > vwap and e9 > e20 > e50)
    return dict(ok=ok, close=c, vwap=vwap and round(vwap, 4), ema9=e9 and round(e9, 4), ema20=e20 and round(e20, 4), ema50=e50 and round(e50, 4))

def hot(st):
    rec = [r["ret"] for r in st["record"]["long"]][-10:]
    return len(rec) >= 10 and sum(rec) > 0, rec

def short_signal(day, st, hist=None):
    hist = hist or daily_history(day, lookback=10)
    cands = []
    for s, R in hist.items():
        if len(R) < 2 or R[-1][0] != day.isoformat(): continue
        pc, op = R[-2][4], R[-1][1]
        if 1 <= pc < 20 and op >= (1 + SHORT_GAP) * pc and op >= SHORT_MIN_OPEN: cands.append((s, pc, op))
    if not cands: return None, "no gap-ups of 60% or more opening at $3+ today"
    got = {}
    syms = [c[0] for c in cands]
    for i in range(0, len(syms), 50):
        got.update(bars(syms[i:i + 50], "1Min", utc(day, 4, 0), utc(day, 16, 0)))
    best = None
    for s, pc, op in cands:
        m = minutes(got.get(s, []), day)
        pre = [m[k] for k in range(0, OPEN - 2) if k in m]
        if not pre or not any(k in m for k in range(M1000 - 5, M1000)): continue
        pmh = max(x[1] for x in pre); pdv = sum(x[3] * x[4] for x in pre)
        seg = [x for x in filled(m, OPEN, M1000) if x]
        if not seg or seg[-1][3] >= pmh: continue
        if best is None or pdv > best[0]: best = (pdv, s, pc, op, pmh, m)
    if not best: return None, "no 60% gap-up was under its pre-market high at 10:00"
    pdv, s, pc, op, pmh, m = best
    seg = filled(m, OPEN, M1000)
    lo = min(x[2] for x in seg[25:30] if x); hi = max(x[1] for x in seg if x)
    trig = None
    for k in range(M1000, OPEN + 90):
        if k in m and m[k][2] < lo: trig = (k, min(m[k][0], lo)); break
        if k in m: hi = max(hi, m[k][1])   # stop goes above the high of day at the moment of entry
    sig = dict(rule="short", day=day.isoformat(), sym=s, trigger_below=round(lo, 4), stop=round(min(max(hi, lo * 1.03), lo * 1.25), 4),
               gap=round(op / pc - 1, 3), premarket_high=pmh, premarket_dollars=round(pdv))
    if trig:
        e = trig[1]; stop = min(max(hi, e * 1.03), e * 1.25)
        sig.update(triggered_at=scan.clock_label(datetime.time(4 + trig[0] // 60, trig[0] % 60)),
                   entry=round(e, 4), stop=round(stop, 4), cover_2R=round(e - 2 * (stop - e), 4))
    return sig, None

def score_long(sig, day):
    m = minutes(bars([sig["sym"]], "1Min", utc(day, 9, 30), utc(day, 16, 0)).get(sig["sym"], []), day)
    e, st0 = sig["entry"], sig["stop"]; stop = st0; half = None; armed = False
    seq = filled(m, M1030, FLAT + 1)
    for i, x in enumerate(seq):
        if not x: continue
        o, h, l, c, v = x; k = M1030 + i
        if l <= stop:
            r = min(stop, o) / e - 1; return (r if half is None else 0.5 * half + 0.5 * r) - 2 * COST
        if half is None and h >= e * 1.2: half = 0.2; stop = max(stop, e); armed = True
        if armed and k >= M1030 + 3:
            win = [y[2] for y in seq[max(0, i - 15):i] if y]
            if win: stop = max(stop, min(win))
    last = [x for x in seq if x][-1][3]
    r = last / e - 1
    return (r if half is None else 0.5 * half + 0.5 * r) - 2 * COST

def score_short(sig, day):
    if "entry" not in sig: return None
    m = minutes(bars([sig["sym"]], "1Min", utc(day, 9, 30), utc(day, 16, 0)).get(sig["sym"], []), day)
    e, stop, tgt = sig["entry"], sig["stop"], sig["cover_2R"]
    k0 = next((k for k in range(M1000, FLAT) if k in m and m[k][2] < sig["trigger_below"]), None)
    if k0 is None: return None
    if m[k0][1] >= stop: return (e - stop) / e - 2 * COST - BORROW          # stopped inside the entry candle
    for k in range(k0 + 1, FLAT + 1):
        if k not in m: continue
        o, h, l, c, v = m[k]
        if h >= stop: return (e - max(stop, o)) / e - 2 * COST - BORROW
        if l <= tgt: return (e - min(tgt, o)) / e - 2 * COST - BORROW
    last = max(k for k in m if k <= FLAT)
    return (e - m[last][3]) / e - 2 * COST - BORROW

# ---------------------------------------------------------------- commands
def show_long(sig, why, st):
    ok, rec = hot(st)
    if not sig: print("LONG  no signal: %s" % why); return
    verdict = "TAKE IT (hot filter on: last 10 net %+.1f%%)" % (100 * sum(rec)) if ok else \
              "SKIP, paper only (hot filter off: %s)" % ("only %d signals on record" % len(rec) if len(rec) < 10 else "last 10 net %+.1f%%" % (100 * sum(rec)))
    print("LONG  %s %s: buy about %.4g at 10:31, stop %.4g, sell half at %.4g (+20%%), trail the rest under the last 15 min low, flat 15:25"
          % (sig["day"], sig["sym"], sig["entry"], sig["stop"], sig["target_half"]))
    t = sig.get("trend") or {}
    tv = ("trend filter %s: close %.4g vs VWAP %s, 9/20/50 EMA %s/%s/%s" % ("passed" if sig.get("trend_ok") else "FAILED", t.get("close") or 0, t.get("vwap"), t.get("ema9"), t.get("ema20"), t.get("ema50")))
    if ok and not sig.get("trend_ok", True): verdict = "SKIP, paper only (below VWAP or 9/20/50 EMAs not stacked)"
    print("      %s" % verdict)
    print("      %s" % tv)
    print("      size: %.1f%% of the account (0.5%% at risk); screened %s, close at %.0f%% of its range, day +%.0f%%, rel vol %.1fx"
          % (100 * position(sig["entry"], sig["stop"], LONG_SIZE), st["lists"][sig["day"]]["screened"], 100 * sig["screen"]["near_high"], 100 * sig["screen"]["day_gain"], sig["screen"]["rel_vol"]))

def show_short(sig, why):
    if not sig: print("SHORT %s" % ("no signal: " + why)); return
    if "entry" in sig:
        print("SHORT %s %s: short about %.4g (broke %.4g), stop %.4g, cover at %.4g (2R) or 15:25. Gap %+.0f%%, pre-market $%s"
              % (sig["day"], sig["sym"], sig["entry"], sig["trigger_below"], sig["stop"], sig["cover_2R"], 100 * sig["gap"], "{:,}".format(sig["premarket_dollars"])))
    else:
        print("SHORT %s %s: watch for a break under %.4g (stop near %.4g). Gap %+.0f%%, under its pre-market high %.4g"
              % (sig["day"], sig["sym"], sig["trigger_below"], sig["stop"], 100 * sig["gap"], sig["premarket_high"]))
    print("      size: %.1f%% of the account (0.5%% at risk). Needs shares to borrow; the backtest assumed 1%% a trade (at 3%% it still made money, with deeper drops)." % (100 * position(sig.get("entry", sig["trigger_below"]), sig["stop"], SHORT_SIZE)))

def cmd_record(day, st):
    sigs = st["signals"].get(day.isoformat(), {})
    for kind, scorer in (("long", score_long), ("short", score_short)):
        sig = sigs.get(kind)
        if not sig or any(r["day"] == day.isoformat() for r in st["record"][kind]): continue
        r = scorer(sig, day)
        if r is None: continue
        taken = (sig.get("hot", True) and sig.get("trend_ok", True)) if kind == "long" else True
        st["record"][kind].append(dict(day=day.isoformat(), sym=sig["sym"], ret=round(r, 5), taken=bool(taken),
                                       size=round(position(sig["entry"], sig["stop"], LONG_SIZE if kind == "long" else SHORT_SIZE), 5)))
        print("RECORD %-5s %s %s %+.2f%%%s" % (kind, day, sig["sym"], 100 * r, "" if taken else " (skipped by the filters: paper only)"))

def cmd_status(st):
    ok, rec = hot(st)
    print("Hot filter: %s (last %d long signals net %+.1f%%)" % ("ON" if ok else "OFF", len(rec), 100 * sum(rec)))
    for kind, size in (("long", LONG_SIZE), ("short", SHORT_SIZE)):
        R = st["record"][kind]; taken = [r for r in R if r["taken"]]
        eq = 1.0
        for r in taken: eq *= 1 + r.get("size", size) * r["ret"]
        print("%-5s signals %3d, taken %3d, avg taken %+.2f%%, paper account x%.3f"
              % (kind, len(R), len(taken), 100 * (sum(r["ret"] for r in taken) / len(taken) if taken else 0), eq))
        for r in R[-5:]: print("      %s %-6s %+6.2f%% %s" % (r["day"], r["sym"], 100 * r["ret"], "taken" if r["taken"] else "skipped"))

def run_day(day, st, hist, quiet=False):
    """the full cycle for one session, as replayed after the fact"""
    sig, why = long_signal(day, st)
    if sig: sig["hot"] = hot(st)[0]
    ssig, swhy = short_signal(day, st, hist)
    st["signals"][day.isoformat()] = {k: v for k, v in (("long", sig), ("short", ssig)) if v}
    if not quiet: show_long(sig, why, st); show_short(ssig, swhy)
    cmd_record(day, st)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("screen", "long", "short", "record", "status", "backfill"))
    ap.add_argument("--date", help="session date YYYY-MM-DD (default: today, US Eastern)")
    ap.add_argument("--days", type=int, default=30, help="backfill: sessions to replay")
    a = ap.parse_args(argv)
    now = scan.to_eastern(datetime.datetime.now(datetime.timezone.utc))
    day = datetime.date.fromisoformat(a.date) if a.date else now.date()
    st = load_state()
    if a.command == "status": cmd_status(st); return
    if a.command in ("long", "short", "record", "screen") and not cal.is_session(day):
        sys.exit("%s is not a trading day" % day)
    if a.command in ("long", "short", "record", "screen") and (day > now.date() or day == now.date() and now.time() < datetime.time(16, 20)):
        sys.exit("This bot is retired: the free plan's full-market prices are 15 minutes late, so it can't trade today. "
                 "Replay a past day with --date, or use research/bot/paper.py.")
    if a.command == "screen":
        picks, nxt = screen(day, st)
        print("Screened %s for %s: %d stocks pass%s" % (day, nxt, len(picks), "" if st["lists"][nxt]["float_checked"] else
              " (float and market cap NOT checked: set SEC_USER_AGENT to your name and email)"))
        for p in picks[:10]: print("  %-6s close %.4g  at %3.0f%% of range  day %+5.0f%%  rel vol %4.1fx  shares %s"
                                    % (p["sym"], p["close"], 100 * p["near_high"], 100 * p["day_gain"], p["rel_vol"], "{:,}".format(p["shares"]) if p["shares"] else "?"))
    elif a.command == "long":
        sig, why = long_signal(day, st)
        if sig: sig["hot"] = hot(st)[0]; st["signals"].setdefault(day.isoformat(), {})["long"] = sig
        show_long(sig, why, st)
    elif a.command == "short":
        sig, why = short_signal(day, st)
        if sig: st["signals"].setdefault(day.isoformat(), {})["short"] = sig
        show_short(sig, why)
    elif a.command == "record":
        cmd_record(day, st)
    elif a.command == "backfill":
        days = []; d = prev_session(day) if day >= now.date() else day
        while len(days) < a.days + 1: days.append(d); d = prev_session(d)
        days.reverse()
        full = daily_history(days[-1], lookback=int(1.6 * len(days)) + 45)
        print("Replaying %d sessions, %s to %s%s" % (len(days) - 1, days[1], days[-1], "" if sec_agent() else " (no SEC_USER_AGENT: float not checked)"))
        for i, d in enumerate(days):
            iso = d.isoformat(); hist = {s: [r for r in R if r[0] <= iso] for s, R in full.items()}
            if i > 0: run_day(d, st, hist, quiet=True)
            screen(d, st, hist, shares_table(d) if sec_agent() else None)
            save_state(st)
        cmd_status(st)
    save_state(st)

if __name__ == "__main__":
    main()
