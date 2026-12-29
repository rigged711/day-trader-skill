"""Turns the paper bot's files into what the dashboard shows. Only reads; nothing here writes to the bot's folder.

  state.json      each book's equity and open trade
  trades.csv      every closed trade, its costs and both reasons
  decisions.jsonl every check the bot made
  equity.csv      account value every 5 minutes
  heartbeat.json  what the bot saw on its last pass

The small-cap accounts (paper_small.py) write the same files plus days/, the candles of each day they booked. They run once a day after the close, so they never show an open trade."""
import calendar, csv, datetime, json, os, sys, threading, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import feed as F, judge, lab, market_calendar as cal, paper          # noqa: E402
from risk import DAY_STOP                                            # noqa: E402

STALE_AFTER = 150                 # seconds without a heartbeat while the bot should be running
TF = {"1m": (1, 2), "5m": (5, 5), "15m": (15, 10)}                   # minutes per bar, sessions shown


def chart_time(day, hhmm):
    """New York clock time as seconds. The chart library only knows UTC, so it is handed New York time as if it were UTC."""
    y, m, d = map(int, day.split("-")); h, mi = map(int, hhmm.split(":")); return calendar.timegm((y, m, d, h, mi, 0))


def read_json(path):
    try:
        with open(path) as f: return json.load(f)
    except (OSError, ValueError): return None


def alive(d):
    try:
        with open(os.path.join(d, "running.pid")) as f: return paper.process_alive(int(f.read()))
    except (OSError, ValueError): return False


def has_data(d): return os.path.exists(os.path.join(d, "state.json"))


def bot_status(d, book, hb, now, demo=False):
    """(code, label, reason, stale). Codes: running, paused, halted, waiting, done, off."""
    et = datetime.datetime.fromtimestamp(now, F.ET); day = et.date().isoformat(); k = (et.hour - 9) * 60 + et.minute - 30
    age = now - hb["beat"] if hb else None; up = demo or alive(d); open_now = cal.is_session(day) and 0 <= k < cal.close_minute(day)
    stale = None
    if hb and up and age > STALE_AFTER: stale = "The bot hasn't reported for %s." % ago(age)
    elif hb and up and hb["feed"] == "error": stale = "The bot's last price request failed. It halts after three in a row."
    elif hb and up and hb["feed"] in ("block", "halt"): stale = "The newest price is over 3 minutes old, so the bot won't open trades."
    halt = (hb or {}).get("halts", {}).get(book) if hb and (up or hb["day"] == day) else None
    if os.path.exists(os.path.join(d, "KILL")): return "halted", "Halted", "The kill switch is on.", stale
    if halt: return "halted", "Halted", halt[0].upper() + halt[1:] + ".", stale
    if os.path.exists(os.path.join(d, "PAUSE")): return "paused", "Paused", "No new trades. An open trade still follows its rules.", stale
    if up and hb and hb["status"] == "waiting": return "waiting", "Waiting", "Waiting for the 9:30 open.", stale
    if up and hb and hb["status"] != "done": return "running", "Running", "Checking prices every minute.", stale
    if hb and hb["status"] == "done" and hb["day"] == day: return "done", "Done today", "Finished today's session.", None
    return "off", "Not running", "The market is open but the bot is off." if open_now else "Start it before 10:00 ET on a trading day.", "The bot is off, so these numbers aren't updating." if open_now else None


def ago(s):
    s = int(s)
    return "%d seconds" % s if s < 90 else "%d minutes" % round(s / 60) if s < 5400 else "%d hours" % round(s / 3600) if s < 129600 else "%d days" % round(s / 86400)


def trade_out(t):
    return dict(id=t["id"], day=t["day"], symbol=t["symbol"], side=t["side"], shares=t["shares"], entry=t["entry"], exit=t["exit"], stop=t["stop"], entry_time=t["entry_time"], exit_time=t["exit_time"],
                why_in=t["why_in"], why_out=t["why_out"], pnl=t["pnl"], pnl_pct=t["pnl_pct"], costs=t["costs"], mode=t["mode"])


PLAIN = (("recent SIP data", "The price service said no: its free plan holds back the last 15 minutes. Nothing was booked on that try."), ("Too Many Requests", "Too many requests to the price service at once. Nothing was booked on that try."),
         ("timed out", "The price service didn't answer in time. Nothing was booked on that try."), ("isn't complete", "The day's prices weren't complete yet. Nothing was booked on that try."))


def said(L):
    """The log for people, newest line first. An error that came several times in a row is one line, and the usual ones are in plain words. The full text stays in decisions.jsonl."""
    out = []
    for x in reversed(L):
        r = {k: x[k] for k in ("day", "time", "what", "msg", "mode")}
        if x["what"] == "error":
            r["msg"] = next((b for a, b in PLAIN if a in x["msg"]), x["msg"])
            if out and out[-1][0] == r: out[-1][1] += 1; continue
        out.append([r, 1])
    return [{**r, "msg": r["msg"] if n == 1 else "%s (%d times)" % (r["msg"], n)} for r, n in out]


def state(d, cfg, book=None, now=None, source="bot"):
    now = now or time.time(); T, L, S = judge.read(d); names = [b["name"] for b in cfg["books"] if b["name"] in S["books"]]; book = book if book in names else names[0]
    conf = next(b for b in cfg["books"] if b["name"] == book); s = S["books"][book]; hb = read_json(os.path.join(d, "heartbeat.json")); sym = conf["symbol"]
    code, label, reason, stale = bot_status(d, book, hb, now, source == "demo"); T = [t for t in T if t["book"] == book]; L = [x for x in L if x["book"] in ("", book)]
    view = (hb or {}).get("view", {}).get(sym) or {}; p = s["pos"]; price = view.get("price") if p and view.get("day") == p["day"] else None
    value = p["shares"] * (price or p["entry"]) if p else 0.0; opn = p["side"] * (price - p["entry"]) * p["shares"] if p and price else 0.0 if not p else None
    day = s["day"] or S["last_day"]; today = [t for t in T if t["day"] == day]; acct = s["equity"] + (opn or 0.0); start = s["open_equity"]; days = judge.sessions(L)
    m = lab.metrics([dict(day=t["day"], pnl=t["pnl"]) for t in T], sorted(set(days) | {t["day"] for t in T}), cfg["account"]) if T else None
    modes = {t["mode"] for t in T}; replay = source == "bot" and bool(modes) and modes == {"practice"}
    lost = max(0.0, start - acct); limit = start * DAY_STOP; cash = s["equity"] - (p["side"] * p["shares"] * p["entry"] if p else 0.0)
    pos = [dict(id=p["id"], symbol=sym, side="long" if p["side"] > 0 else "short", shares=p["shares"], entry=p["entry"], stop=p["stop"], price=price, value=value, pnl=opn,
                pnl_pct=100 * p["side"] * (price / p["entry"] - 1) if price else None, risk=abs(p["entry"] - p["stop"]) * p["shares"], why=p["why"], day=p["day"], time=paper.hm(p["k"]))] if p else []
    orders = [dict(id=p["id"] + "-stop", symbol=sym, kind="Stop", side="sell" if p["side"] > 0 else "buy", shares=p["shares"], price=p["stop"], state="working", day=p["day"], time=paper.hm(p["k"]),
                   note="Closes the trade if the price gets here.")] if p else []
    if p: orders.append(dict(id=p["id"] + "-in", symbol=sym, kind="Market", side="buy" if p["side"] > 0 else "sell", shares=p["shares"], price=p["entry"], state="filled", day=p["day"], time=paper.hm(p["k"]), note="Opened the trade."))
    for t in reversed(today):
        buy = t["side"] == "long"; stopped = t["why_out"] == "stop"
        orders.append(dict(id=t["id"] + "-out", symbol=t["symbol"], kind="Stop" if stopped else "Market", side="sell" if buy else "buy", shares=t["shares"], price=t["exit"], state="filled", day=t["day"], time=t["exit_time"], note="Closed the trade: %s." % t["why_out"]))
        orders.append(dict(id=t["id"] + "-in", symbol=t["symbol"], kind="Market", side="buy" if buy else "sell", shares=t["shares"], price=t["entry"], state="filled", day=t["day"], time=t["entry_time"], note="Opened the trade."))
    band = view.get("bands", {}).get(book); wait = None
    if band and view.get("price"):
        wait = dict(symbol=sym, low=band[0], high=band[1], price=view["price"], vwap=view["vwap"], sides=conf["sides"], every=conf["every"], next=(hb or {}).get("next_check", {}).get(book), day=view["day"], time=view["time"], holding=p and ("long" if p["side"] > 0 else "short"))
    out = dict(source="replay" if replay else source, now=now, book=book, books=[dict(name=b["name"], symbol=b["symbol"]) for b in cfg["books"] if b["name"] in names], symbols=sorted({b["symbol"] for b in cfg["books"]} | {t["symbol"] for t in T}),
                rule=dict(symbol=sym, sides=conf.get("sides", "long"), every=conf.get("every", 0)), started=S["started"], day=day, data_time=(hb or {}).get("time"), data_day=(hb or {}).get("day"), beat=(hb or {}).get("beat"),
                status=dict(code=code, label=label, reason=reason, stale=stale, paused=os.path.exists(os.path.join(d, "PAUSE")), killed=os.path.exists(os.path.join(d, "KILL")), alive=source == "demo" or alive(d)),
                account=dict(value=acct, start=cfg["account"], day_open=start, change=acct - start, change_pct=100 * (acct / start - 1), cash=cash, buying_power=max(0.0, s["equity"] - (p["shares"] * p["entry"] if p else 0)), exposure=value, exposure_pct=100 * value / acct),
                pnl=dict(open=opn, realized_today=sum(t["pnl"] for t in today), realized_all=sum(t["pnl"] for t in T), fees_today=sum(t["costs"] for t in today), fees_all=sum(t["costs"] for t in T)),
                stats=dict(trades=len(T), sessions=len(days), win=100 * m["win"] if m else None, pf=(m["pf"] if m["pf"] != float("inf") else None) if m else None, no_losses=bool(m) and m["pf"] == float("inf"), maxdd=100 * m["maxdd"] if m else None,
                           avg_win=m["avg_win"] if m and m["avg_win"] == m["avg_win"] else None, avg_loss=m["avg_loss"] if m and m["avg_loss"] == m["avg_loss"] else None),
                limit=dict(lost=lost, limit=limit, used=min(100.0, 100 * lost / limit) if limit else 0.0, pct=100 * DAY_STOP), positions=pos, orders=orders, closed=[trade_out(t) for t in reversed(T)][:200],
                history=said(L)[:300], waiting=wait)
    return small_state(d, cfg, out, S, T, now) if is_small(cfg) else out


# ---------------------------------------------------------------- the small-cap accounts
def is_small(cfg): return "idea" in cfg


def title(book):
    """What people see as the name of an account."""
    import paper_small as PS
    return PS.TITLES.get(book, book)


def small_accounts():
    """[(folder, config)] of every small-cap account that has a rule."""
    import paper_small as PS
    return [(PS.files(n)["books"], PS.load_config(PS.files(n)["config"])) for n in PS.ACCOUNTS if os.path.exists(PS.files(n)["config"])]


def small_account(d):
    """(folder, config) of the small-cap account whose books are in folder d, or None when they belong to another bot."""
    import paper_small as PS
    n = next(iter((read_json(os.path.join(os.path.expanduser(d), "state.json")) or {}).get("books", {})), None); return (d, PS.load_config() if n == PS.BOOK else PS.load_config(PS.files(n)["config"])) if n in PS.ACCOUNTS else None


def small_status(d, S, now):
    """Up to date, or how many finished sessions still have to be booked."""
    import paper_small as PS
    left = PS.due(S["last_day"], datetime.datetime.fromtimestamp(now, F.ET)); n = len(left)
    if os.path.exists(os.path.join(d, "KILL")): return "halted", "Halted", "The kill switch is on. No session is traded until it's off.", None
    if os.path.exists(os.path.join(d, "PAUSE")): return "paused", "Paused", "No session is traded until you resume.", None
    if not S["started"] and not n:
        d0 = S["last_day"] and datetime.date.fromisoformat(S["last_day"]); first = next((x for x in (d0 + datetime.timedelta(days=k) for k in range(1, 12)) if cal.is_session(x.isoformat())), None) if d0 else None
        return "waiting", "Ready", ("Its first day is %s %d. " % (first.strftime("%B"), first.day) if first else "") + "It books each day once, from 16:20 New York time on.", None
    if not n: return "done", "Up to date", "It books each day once, from 16:20 New York time on.", None
    return "waiting", "%d day%s to book" % (n, "" if n == 1 else "s"), "Run python3 paper_small.py run to trade the finished sessions.", "These numbers don't include the last %d sessions yet." % n if n > 1 else None


def small_state(d, cfg, s, S, T, now):
    """The parts of state() that differ for an account booked once a day in many stocks."""
    code, label, reason, stale = small_status(d, S, now); recent = list(dict.fromkeys(t["symbol"] for t in reversed(T)))[:6]
    s.update(kind="small", symbols=recent, rule=dict(symbol="", sides=cfg.get("sides", "long"), every=0, text=cfg.get("text", "")), beat=S.get("ran"), data_day=S["last_day"] if S["started"] else None, data_time=paper.hm(cal.close_minute(S["last_day"])) if S["started"] else None, waiting=None)
    s["status"].update(code=code, label=label, reason=reason, stale=stale, alive=True); return s


class SavedDays:
    """The candles of every stock on the bot's list, from its own folder. Nothing is downloaded, so the chart needs no keys."""
    def __init__(self, d): self.dir, self.done = d, {}

    def get(self, day):
        import pickle
        if day not in self.done:
            p, c = os.path.join(self.dir, "days", day + ".pkl"), read_json(os.path.join(self.dir, "charts", day + ".json"))
            if os.path.exists(p):
                with open(p, "rb") as f: self.done[day] = pickle.load(f)["X"]
            elif c: self.done[day] = {s: dict(row=dict(pc=x["pc"]), bars=candles(x["bars"])) for s, x in c.items()}
            else: return {}
        return self.done[day]


def candles(rows, n=720):
    A = np.full((n, 5), np.nan); A[:, 4] = 0.0
    for r in rows: A[r[0]] = r[1:]
    return A


def small_day(d, sym, trade=None):
    """(that stock's trades on the day asked for, the day): the day of one trade, or the last day it was traded."""
    T = [t for t in judge.read(d)[0] if t["symbol"] == sym]
    if not T: raise LookupError("The bot hasn't traded %s." % sym)
    day = next((t["day"] for t in T if trade and trade.startswith(t["id"])), T[-1]["day"]); return [t for t in T if t["day"] == day], day


def small_bars(mkt, day, sym, size=1, first=240):
    """[(time, open, high, low, close, volume, vwap)] from 8:00 New York time on; VWAP counts from 4:00."""
    x = mkt.get(day).get(sym)
    if x is None: raise LookupError("The candles of %s on %s aren't saved." % (sym, day))
    A = np.array(x["bars"], float); v = np.nan_to_num(A[:, 4]); cv, cp = np.cumsum(v), np.cumsum(np.nan_to_num(A[:, 1:4].mean(1)) * v); out = []
    for i in range(first, len(A), size):
        b = A[i:i + size]; b = b[~np.isnan(b[:, 3])]; j = min(i + size, len(A)) - 1
        if len(b): out.append((chart_time(day, "%02d:%02d" % (4 + i // 60, i % 60)), float(b[0, 0]), float(b[:, 1].max()), float(b[:, 2].min()), float(b[-1, 3]), float(np.nansum(b[:, 4])), float(cp[j] / max(cv[j], 1))))
    return out


def small_chart(d, mkt, sym, tf, trade=None):
    if tf not in TF: raise LookupError("no such timeframe")
    size = TF[tf][0]; T, day = small_day(d, sym, trade); B = small_bars(mkt, day, sym, size); c = [b[4] for b in B]; times = [b[0] for b in B]; out = []
    def at(hhmm): x = chart_time(day, hhmm); x -= x % (60 * size); return x if x in times else max([y for y in times if y <= x], default=times[0])
    for t in T:
        buy = t["side"] == "long"
        for end, opens, side, px, clock, why in (("-in", True, buy, t["entry"], t["entry_time"], t["why_in"]), ("-out", False, not buy, t["exit"], t["exit_time"], t["why_out"])):
            out.append(dict(id=t["id"] + end, time=at(clock), side="buy" if side else "sell", opens=opens, price=px, shares=t["shares"], day=day, clock=clock, why=why, pnl=None if opens else t["pnl"]))
    return dict(symbol=sym, tf=tf, day=day, bars=[dict(zip(("time", "open", "high", "low", "close", "volume"), b)) for b in B], vwap=[dict(time=b[0], value=b[6]) for b in B], averages=[dict(label="EMA %d" % n, points=[dict(time=x, value=v) for x, v in zip(times, ema(c, n))]) for n in (9, 20)],
                marks=sorted(out, key=lambda x: (x["time"], x["clock"], not x["opens"])), feed="All US exchanges, pre-market included, saved after the close.")


def small_stock(d, mkt, sym, trade=None):
    _, day = small_day(d, sym, trade); B = small_bars(mkt, day, sym, first=0); pc = float(mkt.get(day)[sym]["row"]["pc"]); c = B[-1][4]
    return dict(symbol=sym, price=c, prev_close=pc, change=c - pc, change_pct=100 * (c / pc - 1), bid=None, ask=None, quote_age=None, high=max(b[2] for b in B), low=min(b[3] for b in B), volume=sum(b[5] for b in B), day=day, time="%02d:%02d" % (B[-1][0] % 86400 // 3600, B[-1][0] % 3600 // 60), live=False, stale=None, partial=False)


RANGES = {"1D": (1, 1), "1W": (5, 3), "1M": (21, 12), "All": (10 ** 6, 0)}            # sessions, keep every nth 5-minute sample (0: one a day)


def equity(d, cfg, book, rng):
    n, step = RANGES[rng]; p = os.path.join(d, "equity.csv"); by = {}
    if os.path.exists(p):
        with open(p) as f:
            for r in csv.DictReader(f):
                if r["book"] == book: by.setdefault(r["day"], {})[r["time"]] = float(r["value"])
    days = sorted(by); show = days[-n:]; before = [x for x in days if x < show[0]] if show else []
    base = list(by[before[-1]].values())[-1] if before else float(cfg["account"]); out = []
    for x in show:
        rows = sorted(by[x].items())
        if step: out += [dict(time=chart_time(x, t), value=v) for i, (t, v) in enumerate(rows) if i % step == 0 or i == len(rows) - 1]
        else: out.append(dict(time=chart_time(x, "00:00"), value=rows[-1][1]))
    if out and rng == "All": out.insert(0, dict(time=out[0]["time"] - 86400, value=base))
    last = out[-1]["value"] if out else base
    return dict(range=rng, base=base, points=out, change=last - base, change_pct=100 * (last / base - 1), sessions=len(show))


def ema(x, n):
    a = 2 / (n + 1); out = []; e = None
    for v in x: e = v if e is None else a * v + (1 - a) * e; out.append(e)
    return out


def sma(x, n): return [None if i < n - 1 else sum(x[i - n + 1:i + 1]) / n for i in range(len(x))]


class Market:
    """Prices for the chart and the quote line, from the bot's own read-only data client. The keys stay in this process."""
    def __init__(self, clock=time.time): self.clock, self.done, self.now, self.lock = clock, {}, {}, threading.Lock()

    def _cached(self, key, secs, make):
        with self.lock:
            hit = self.now.get(key)
            if hit and self.clock() - hit[0] < secs: return hit[1]
        val = make()
        with self.lock: self.now[key] = (self.clock(), val)
        return val

    def today(self):
        """(day, minute of the session) if today's session has started, else None."""
        et = datetime.datetime.fromtimestamp(self.clock(), F.ET); day = et.date().isoformat(); k = (et.hour - 9) * 60 + et.minute - 30
        return (day, k) if cal.is_session(day) and k >= 1 else None

    def minutes(self, sym, n):
        """The last n sessions of 1-minute bars, today's (real-time IEX trades) included; earlier days are full-market prices."""
        t = self.today(); end = datetime.datetime.fromtimestamp(self.clock(), F.ET).date().isoformat(); past = cal.previous_sessions(end, n); need = [d for d in past if (sym, d) not in self.done]
        if need:
            got = F.day_bars(sym, need, "sip")
            with self.lock: self.done.update({(sym, d): a for d, a in got.items()})
        out = {d: self.done[(sym, d)] for d in past}
        if t: out[t[0]] = self._cached(("today", sym), 20, lambda: F.day_bars(sym, [t[0]], "iex")[t[0]])
        out = {d: np.where(np.arange(390)[:, None] < cal.close_minute(d), a, np.nan) for d, a in out.items()}        # a half day ends at 13:00; later prints are after hours
        return dict(sorted(out.items())[-n:])

    def daily(self, sym, n=130):
        end = datetime.datetime.fromtimestamp(self.clock(), F.ET).date().isoformat(); past = cal.previous_sessions(end, n)
        def make():
            r = F.get("/v2/stocks/bars", symbols=sym, timeframe="1Day", start=past[0], end=past[-1], limit=1000, adjustment="split", feed="sip"); return [(x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"]) for x in (r.get("bars") or {}).get(sym, [])]
        return self._cached(("daily", sym, past[-1]), 3600, make)

    def quote(self, sym): return self._cached(("quote", sym), 4, lambda: F.quote(sym))

    def feed_name(self, live): return "Today: trades on the IEX exchange only. Earlier days: all US exchanges." if live else "All US exchanges."


def fold(day, A, size):
    out = []
    for i in range(0, 390, size):
        x = A[i:i + size]; x = x[~np.isnan(x[:, 3])]
        if len(x): out.append((chart_time(day, paper.hm(i)), float(x[0, 0]), float(x[:, 1].max()), float(x[:, 2].min()), float(x[-1, 3]), float(np.nansum(x[:, 4]))))
    return out


def vwap_line(day, A, size):
    v = np.nan_to_num(A[:, 4]); tp = np.nan_to_num(A[:, 1:4].mean(1)); cv, cp = np.cumsum(v), np.cumsum(tp * v); out = []
    for i in range(0, 390, size):
        j = min(i + size, 390) - 1
        if not np.isnan(A[i:j + 1, 3]).all() and cv[j] > 0: out.append(dict(time=chart_time(day, paper.hm(i)), value=float(cp[j] / cv[j])))
    return out


def marks(T, p, sym, tf, days):
    """Every fill the bot made in the sessions shown, on the bar it happened in."""
    size = TF[tf][0] if tf != "1D" else None; out = []
    def at(day, hhmm):
        if size is None: return chart_time(day, "00:00")
        k = (int(hhmm[:2]) - 9) * 60 + int(hhmm[3:]) - 30; return chart_time(day, paper.hm(max(0, k - k % size)))
    for t in T:
        if t["symbol"] != sym or t["day"] not in days: continue
        buy = t["side"] == "long"
        out.append(dict(id=t["id"] + "-in", time=at(t["day"], t["entry_time"]), side="buy" if buy else "sell", opens=True, price=t["entry"], shares=t["shares"], day=t["day"], clock=t["entry_time"], why=t["why_in"], pnl=None))
        out.append(dict(id=t["id"] + "-out", time=at(t["day"], t["exit_time"]), side="sell" if buy else "buy", opens=False, price=t["exit"], shares=t["shares"], day=t["day"], clock=t["exit_time"], why=t["why_out"], pnl=t["pnl"]))
    if p and p["day"] in days: out.append(dict(id=p["id"] + "-in", time=at(p["day"], paper.hm(p["k"])), side="buy" if p["side"] > 0 else "sell", opens=True, price=p["entry"], shares=p["shares"], day=p["day"], clock=paper.hm(p["k"]), why=p["why"], pnl=None))
    return sorted(out, key=lambda x: (x["time"], x["clock"], not x["opens"]))


def chart(d, cfg, mkt, sym, tf, book):
    T, _, S = judge.read(d); p = S["books"].get(book, {}).get("pos"); conf = next((b for b in cfg["books"] if b["name"] == book), None); T = [t for t in T if t["book"] == book]
    if p and conf and conf["symbol"] != sym: p = None
    if tf == "1D":
        R = mkt.daily(sym); t = mkt.today()
        if t:
            A = mkt.minutes(sym, 1).get(t[0])
            if A is not None and not np.isnan(A[:, 3]).all() and (not R or R[-1][0] < t[0]): x = A[~np.isnan(A[:, 3])]; R = R + [(t[0], float(x[0, 0]), float(x[:, 1].max()), float(x[:, 2].min()), float(x[-1, 3]), float(x[:, 4].sum()))]
        bars = [(chart_time(r[0], "00:00"),) + tuple(r[1:]) for r in R]; vw, avg = [], [("20-day average", sma([b[4] for b in bars], 20)), ("50-day average", sma([b[4] for b in bars], 50))]; days = {r[0] for r in R}
    else:
        size, n = TF[tf]; M = mkt.minutes(sym, n); bars = [b for day, A in M.items() for b in fold(day, A, size)]; vw = [v for day, A in M.items() for v in vwap_line(day, A, size)]; c = [b[4] for b in bars]
        avg = [("EMA 9", ema(c, 9)), ("EMA 20", ema(c, 20))]; days = set(M)
    return dict(symbol=sym, tf=tf, bars=[dict(zip(("time", "open", "high", "low", "close", "volume"), b)) for b in bars], vwap=vw, averages=[dict(label=l, points=[dict(time=b[0], value=v) for b, v in zip(bars, x) if v is not None]) for l, x in avg],
                marks=marks(T, p, sym, tf, days), feed=mkt.feed_name(mkt.today() is not None))


def stock(mkt, sym):
    M = mkt.minutes(sym, 2); days = [d for d, A in M.items() if not np.isnan(A[:, 3]).all()]
    if not days: raise F.FeedError("no prices for %s in the last two sessions" % sym)
    A = M[days[-1]]; ok = np.nonzero(~np.isnan(A[:, 3]))[0]; pc = None
    if len(days) > 1: B = M[days[-2]]; pc = float(B[~np.isnan(B[:, 3])][-1, 3])
    bid = ask = age = None
    try:
        q = mkt.quote(sym)
        if 0 < q[0] <= q[1]: bid, ask, age = q
    except F.FeedError: pass
    price = float(A[ok[-1], 3]); t = mkt.today(); live = bool(t) and t[1] <= cal.close_minute(t[0]); late = live and (days[-1] != t[0] or (t[1] - int(ok[-1]) > 4 and (age is None or age > 180)))
    if live and age is not None and age < 180 and (ask - bid) / ask < 0.002: price = (bid + ask) / 2
    return dict(symbol=sym, price=price, prev_close=pc, change=price - pc if pc else None, change_pct=100 * (price / pc - 1) if pc else None, bid=bid, ask=ask, quote_age=age, high=float(np.nanmax(A[:, 1])), low=float(np.nanmin(A[:, 2])), volume=float(np.nansum(A[:, 4])),
                day=days[-1], time=paper.hm(int(ok[-1]) + 1), live=live, stale="The newest price is from %s ET." % paper.hm(int(ok[-1]) + 1) if late else None, partial=bool(t) and days[-1] == t[0] and not getattr(mkt, "demo", False))
