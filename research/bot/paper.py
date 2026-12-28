"""Paper trader for the index noise-area rule (S1). Pretend money only: it reads market data and keeps its own books.
It has no broker login and no order code, so it can't place a real trade.

  python3 paper.py check                 keys, clock, calendar, data feed
  python3 paper.py run                   trade today live on paper (start any time before 10:00 ET; stops itself after the close)
  python3 paper.py catchup               replay sessions missed since the last one on the books (same rules, marked 'replay')
  python3 paper.py replay --from D --to D --state DIR    practice run on past days in a separate folder
  python3 paper.py pause                 no new trades; an open trade is still managed and closed by the rules
  python3 paper.py kill                  emergency stop: closes everything and blocks entries
  python3 paper.py resume                undo pause and kill
  python3 paper.py status | report       today's books | results so far against the pass/fail rules (RULES.md)
  python3 paper.py compare               replay every live day with the full market's prices and check the live trades against it (run before report)

Books and logs live in --state (default ~/momentum_paper): trades.csv (every trade and why), decisions.jsonl (every check, trade or no
trade, and why), equity.csv (account value every 5 minutes), heartbeat.json (what the bot sees right now), state.json. The dashboard
(dashboard/README.md) only reads these. The rules are in paper_config.json; changing them mid-test starts a new test."""
import argparse, csv, datetime, hashlib, json, math, os, signal, sys, time
import numpy as np
import feed as F, lab, market_calendar as cal, s1_noise as s1
from risk import Risk

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "paper_config.json")
FIELDS = ["id", "book", "mode", "day", "symbol", "side", "shares", "signal_time", "entry_time", "entry", "stop", "why_in", "exit_time", "exit", "why_out",
          "costs", "pnl", "pnl_pct", "equity_after", "config"]


def hm(k): return "%02d:%02d" % (9 + (30 + k) // 60, (30 + k) % 60)


def load_config(path=CONFIG):
    raw = open(path).read(); c = json.loads(raw)
    c["id"] = hashlib.sha256(json.dumps(c["books"], sort_keys=True).encode()).hexdigest()[:8]
    return c


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f: json.dump(obj, f, indent=1); f.flush(); os.fsync(f.fileno())
    for i in range(20):                                     # never a half-written file after a crash
        try: os.replace(tmp, path); return
        except PermissionError:                             # Windows refuses for a moment while the dashboard is reading the old one
            if i == 19: raise
            time.sleep(0.05)


def process_alive(pid):
    """Is this process running? os.kill(pid, 0) only asks on Mac and Linux; on Windows it would send the process a Ctrl+C."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid)); code = ctypes.c_ulong()
        if not h: return False
        k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h); return code.value == 259
    try: os.kill(int(pid), 0); return True
    except PermissionError: return True
    except OSError: return False


class Book:
    """One pretend account trading one version of the rule."""
    def __init__(self, conf, state, trader):
        self.c, self.s, self.t = conf, state, trader; self.risk = Risk(trader.dir)

    @property
    def pos(self): return self.s.get("pos")

    def value(self, px): return self.s["equity"] + (self.pos["side"] * (px - self.pos["entry"]) * self.pos["shares"] if self.pos else 0.0)

    def new_day(self, day):
        self.s.update(day=day, open_equity=self.s["equity"], traded=0); self.risk.new_day(self.s["equity"])

    def enter(self, k, side, px, stop, why, feed_state, close_min):
        n, msg = self.risk.entry(side, px, stop, self.s["equity"], 0.0, k, close_min, feed_state)
        if not n: self.t.note(self, k, "no trade", msg + " | signal was: " + why); return
        self.s["pos"] = dict(id="%s-%s-%s" % (self.c["name"], self.s["day"], hm(k).replace(":", "")), side=side, shares=n, entry=px, stop=stop, k=k, why=why, day=self.s["day"])
        self.s["traded"] += 1; self.t.note(self, k, "enter", "%s %d %s at %.2f, stop %.2f: %s" % ("BUY" if side > 0 else "SHORT", n, self.c["symbol"], px, stop, why)); self.t.save()

    def exit(self, k, px, why, stopped=False):
        p = self.pos; c = s1.COST + 0.0; extra = s1.STOP_EXTRA if stopped else 0.0
        cost = p["shares"] * (c * p["entry"] + (c + extra) * p["entry"]); pnl = p["side"] * (px - p["entry"]) * p["shares"] - cost
        before = self.s["equity"]; self.s["equity"] = before + pnl; self.s["pos"] = None
        self.t.trade(dict(id=p["id"], book=self.c["name"], mode=self.t.mode, day=p["day"], symbol=self.c["symbol"], side="long" if p["side"] > 0 else "short", shares=p["shares"],
                          signal_time=hm(p["k"]), entry_time=hm(p["k"]), entry="%.4f" % p["entry"], stop="%.4f" % p["stop"], why_in=p["why"], exit_time=hm(k), exit="%.4f" % px, why_out=why,
                          costs="%.2f" % cost, pnl="%.2f" % pnl, pnl_pct="%.4f" % (100 * pnl / self.s["open_equity"]), equity_after="%.2f" % self.s["equity"], config=self.t.cfg["id"]))
        if self.risk.start: self.risk.equity(self.s["equity"])                 # any losing exit can hit the 2% day limit, not only a stop
        self.t.note(self, k, "exit", "%s at %.2f, P&L $%.2f: %s" % (self.c["symbol"], px, pnl, why)); self.t.save()


class Trader:
    def __init__(self, state_dir, cfg=None, mode="live", out=print):
        self.dir = os.path.abspath(os.path.expanduser(state_dir)); os.makedirs(self.dir, exist_ok=True)
        self.cfg, self.mode, self.out = cfg or load_config(), mode, out; self.path = os.path.join(self.dir, "state.json")
        self.st = json.load(open(self.path)) if os.path.exists(self.path) else dict(config=self.cfg["id"], started=None, last_day=None, books={})
        if self.st["config"] != self.cfg["id"]:
            raise SystemExit("The rules changed since this test began (%s, now %s). Use a new --state folder: results from two rule sets can't be mixed." % (self.st["config"], self.cfg["id"]))
        self.books = [Book(c, self.st["books"].setdefault(c["name"], dict(equity=self.cfg["account"], pos=None, day=None, open_equity=self.cfg["account"], traded=0)), self) for c in self.cfg["books"]]
        self.day = None; self.view = {}                       # view: what the bot sees now, per symbol, for the heartbeat

    # ---- records
    def save(self): write_json(self.path, self.st)

    def note(self, book, k, what, msg):
        rec = dict(day=self.day, time=hm(k) if k is not None else "", book=book.c["name"] if book else "", what=what, msg=msg, mode=self.mode)
        with open(os.path.join(self.dir, "decisions.jsonl"), "a") as f: f.write(json.dumps(rec) + "\n")
        self.out("%s %s %-9s %-8s %s" % (rec["day"], rec["time"], rec["book"], what, msg))

    def trade(self, row):
        p = os.path.join(self.dir, "trades.csv"); new = not os.path.exists(p)
        with open(p, "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new: w.writeheader()
            w.writerow(row); f.flush(); os.fsync(f.fileno())

    def sample(self, k, force=False):
        """Account value (open trade included) every 5 minutes, for the equity curve."""
        if k % 5 and not force: return
        p = os.path.join(self.dir, "equity.csv"); new = not os.path.exists(p)
        with open(p, "a", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["day", "time", "book", "value"])
            for b in self.books: w.writerow([self.day, hm(k), b.c["name"], "%.2f" % b.value(self.view.get(b.c["symbol"], {}).get("price", b.pos["entry"] if b.pos else 0))])

    def beat(self, k, status="running", feed_state="ok", now=None):
        """One small file, rewritten every minute, that says the bot is alive and what it sees."""
        nxt = {b.c["name"]: next((hm(t) for t in range(max(k + 1, 30), self.close_min - 29) if (t - 30) % b.c["every"] == 0), None) for b in self.books}
        write_json(os.path.join(self.dir, "heartbeat.json"), dict(beat=now or time.time(), pid=os.getpid(), mode=self.mode, status=status, day=self.day, time=hm(k), close=hm(self.close_min), feed=feed_state,
                                                                  view=self.view, next_check=nxt, halts={b.c["name"]: b.risk.halt for b in self.books if b.risk.halt}))

    # ---- one session
    def open_day(self, day, history):
        """history: {symbol: {earlier day: bars}}, at least 16 sessions."""
        if self.st["last_day"] and day <= self.st["last_day"] and self.mode != "live": raise SystemExit("%s is already on the books" % day)
        self.day, self.close_min = day, cal.close_minute(day); self.prep = {}
        for sym, H in history.items():
            days = sorted(H); need = s1.LOOKBACK + 2
            if len(days) < need: raise F.FeedError("%s: only %d earlier sessions, need %d" % (sym, len(days), need))
            B = s1.fill_forward(np.array([H[d] for d in days[-need:]] + [np.where(np.arange(390)[:, None] < 1, 1.0, np.nan) * np.ones(6)]), days[-need:] + [day])
            P = s1.prepare(B); self.prep[sym] = dict(pc=float(P["pc"][-1]), noise=P["noise"][-1], atr=float(P["atr"][-1]))
        for b in self.books:
            if b.pos and b.pos["day"] != day:                 # a crash left a trade open overnight: book it at that day's flat price
                H = history[b.c["symbol"]].get(b.pos["day"]); k = cal.close_minute(b.pos["day"]) - 5
                old = self.day; self.day = b.pos["day"]; b.exit(k, float(s1.fill_forward(H[None], [b.pos["day"]])[0][k, 0]) if H is not None else b.pos["entry"], "ERROR: the bot was off at the close; booked at that day's 5-minutes-to-close price"); self.day = old
            if b.s["day"] != day: b.new_day(day)
            else: b.risk.new_day(b.s["open_equity"]); b.risk.equity(b.s["equity"])         # restarted the same day: keep today's loss limit
        self.st["started"] = self.st["started"] or day; self.save()

    def minute(self, k, bars, price=None, feed_state="ok"):
        """k: minutes since 9:30 of the bar now opening; bars[sym]: today's bars, closed ones only. price(sym, side) gives the fill price now."""
        for b in self.books:
            sym = b.c["symbol"]; A = bars.get(sym)
            if A is None or k < 1: continue
            A = A.copy(); A[k:] = np.nan if price else A[k:]; done = self._filled(A, k)
            if done is None: continue
            last = done[k - 1]
            px = lambda side: price(sym, side) if price else float(A[k, 0]) if not math.isnan(A[k, 0]) else float(last[3])
            self._look(sym, done, k, b)
            if b.pos: self._protect(b, done, k)
            why = b.risk.must_exit(k, self.close_min)
            if b.pos and why: b.exit(k, px(-b.pos["side"]), why)
            if not (30 <= k <= self.close_min - 30 and (k - 30) % b.c["every"] == 0) or b.s.get("checked") == [self.day, k]: continue
            b.s["checked"] = [self.day, k]; self._decide(b, done, k, px, feed_state)
        if self.view: self.sample(k)

    def _look(self, sym, done, k, b):
        """The numbers the next decision will use: last price, the quiet band for this minute and VWAP."""
        P = self.prep[sym]; o = float(done[0][0]); v = np.nan_to_num(done[:, 4]); up, dn = s1.bands(o, P["pc"], P["noise"][k - 1], b.c["band"])
        x = self.view.setdefault(sym, {}); x.update(price=float(done[k - 1][3]), open=o, prev_close=P["pc"], high=float(done[:, 1].max()), low=float(done[:, 2].min()),
                                                    volume=float(v.sum()), vwap=float((done[:, 1:4].mean(1) * v).sum() / max(v.sum(), 1)), day=self.day, time=hm(k))
        x.setdefault("bands", {})[b.c["name"]] = [round(dn, 4), round(up, 4)]

    def _filled(self, A, k):
        if math.isnan(A[0, 3]): return None                   # no opening print yet
        A = A[:k].copy()
        for t in range(1, k):
            if math.isnan(A[t, 3]): A[t] = [A[t - 1, 3]] * 4 + [0, A[t - 1, 3]]
        return A

    def _protect(self, b, done, k):
        """Check the bars closed since the last look against the stop and the 2% day limit, oldest first."""
        p = b.pos
        for t in range(max(p.get("seen", p["k"] - 1) + 1, p["k"]), k):
            o, h, l = done[t][:3]; worst = l if p["side"] > 0 else h
            room = (b.s["equity"] - b.risk.start * (1 - 0.02)) / p["shares"]; lim = p["entry"] - p["side"] * max(room, 0)
            level = max(p["stop"], lim) if p["side"] > 0 else min(p["stop"], lim)
            if (worst <= level) if p["side"] > 0 else (worst >= level):
                b.exit(t, float(min(level, o) if p["side"] > 0 else max(level, o)), "stop" if level == p["stop"] else "daily loss limit", True); b.risk.equity(b.s["equity"]); return
            p["seen"] = t

    def _decide(self, b, done, k, px, feed_state):
        P = self.prep[b.c["symbol"]]; o = float(done[0][0]); last = float(done[k - 1][3]); v = np.nan_to_num(done[:, 4]); tp = done[:, 1:4].mean(1)
        vw = float((tp * v).sum() / max(v.sum(), 1)); up, dn = s1.bands(o, P["pc"], P["noise"][k - 1], b.c["band"]); sym = b.c["symbol"]
        facts = "%s %.2f, band %.2f to %.2f, VWAP %.2f" % (sym, last, dn, up, vw)
        if b.pos:
            s = b.pos["side"]; line = max(up, vw) if s > 0 else min(dn, vw)
            if (last < line) if s > 0 else (last > line): b.exit(k, px(-s), "back inside the band or through VWAP (%s)" % facts)
            else: self.note(b, k, "hold", facts); return
        s = 1 if last > up else -1 if last < dn and b.c["sides"] == "both" else 0
        if not s: self.note(b, k, "no trade", ("below the band, but this book only buys: " if last < dn else "inside the noise band: ") + facts); return
        e = px(s); stop = e * (1 - s * 0.5 * P["atr"])
        b.enter(k, s, e, stop, "%s closed %s its usual range for %s (%s)" % (sym, "above" if s > 0 else "below", hm(k), facts), feed_state, self.close_min)

    def close_day(self):
        self.st["last_day"] = self.day; self.save(); self.sample(self.close_min, True)
        for b in self.books: self.note(b, None, "day done", "%d trades, equity $%.2f (%+.2f%% on the day)" % (b.s["traded"], b.s["equity"], 100 * (b.s["equity"] / b.s["open_equity"] - 1)))


# ---------------------------------------------------------------- running it
def symbols(cfg): return sorted({b["symbol"] for b in cfg["books"]})


def history(cfg, day, get=F.day_bars):
    days = cal.previous_sessions(day, s1.LOOKBACK + 3)
    H = {s: get(s, days, "sip") for s in symbols(cfg)}
    return {s: {d: a for d, a in x.items() if not math.isnan(a[0, 3])} for s, x in H.items()}


def replay_day(tr, day, bars, hist):
    """A past session with the bars it really had: every fill is the next bar's open, as in the backtest."""
    tr.open_day(day, hist); full = {s: s1.fill_forward(b[None], [day])[0] for s, b in bars.items()}
    for k in range(1, tr.close_min): tr.minute(k, full)
    tr.close_day()


def run_replay(state, d0, d1, mode, out=print):
    tr = Trader(state, mode=mode, out=out); d = datetime.date.fromisoformat(d0); n = 0
    while d.isoformat() <= d1:
        day = d.isoformat(); d += datetime.timedelta(days=1)
        if not cal.is_session(day): continue
        replay_day(tr, day, {s: F.day_bars(s, [day], "sip")[day] for s in symbols(tr.cfg)}, history(tr.cfg, day)); n += 1
    return tr, n


def good_quote(q, max_spread=0.001):
    """(bid, ask, age) that can be trusted: both sides there, at most 0.1% apart, under a minute old."""
    bid, ask, age = q
    return 0 < bid <= ask and (ask - bid) / ((ask + bid) / 2) <= max_spread and age <= 60


def live_price(sym, side):
    """What a small market order would get now: the ask to buy, the bid to sell. A broken quote is an error, not a fill."""
    q = F.quote(sym)
    if not good_quote(q): raise F.FeedError("%s quote can't be used: bid %.2f, ask %.2f, %d seconds old" % ((sym,) + q))
    return q[1] if side > 0 else q[0]


def patch(bars, mids, quotes, k):
    """The free feed can go minutes without a QQQ trade, but its quote keeps moving. Fill the newest empty minutes with the quote midpoints
    seen while running, and return the age in minutes of the freshest news (trade or usable quote), worst symbol."""
    ages = []
    for s, A in bars.items():
        q = quotes.get(s)
        if q and good_quote(q): mids.setdefault(s, {})[k - 1] = (q[0] + q[1]) / 2
        for t, m in mids.get(s, {}).items():
            if t < k and math.isnan(A[t, 3]): A[t] = [m, m, m, m, 0, m]
        have = np.nonzero(~np.isnan(A[:k, 3]))[0]; ages.append(k - 1 - (int(have[-1]) if len(have) else -99))
    return max(ages)


def run_live(state, clock=lambda: datetime.datetime.now(F.ET), sleep=time.sleep, out=print):
    now = clock(); day = now.date().isoformat()
    if not cal.is_session(day): out("%s: the market is closed today." % day); return
    tr = Trader(state, out=out); close = cal.close_minute(day); lock = os.path.join(tr.dir, "running.pid")
    if os.path.exists(lock):
        with open(lock) as f: pid = f.read().strip()
        if pid.isdigit() and process_alive(pid): raise SystemExit("already running in %s (process %s)" % (tr.dir, pid))
    open(lock, "w").write(str(os.getpid()))
    stop = {"now": False}
    for sig in (signal.SIGINT, signal.SIGTERM): signal.signal(sig, lambda *a: stop.update(now=True))
    try:
        tr.open_day(day, history(tr.cfg, day)); syms = symbols(tr.cfg); mids = {}
        out("Paper trading %s until %s ET. Kill switch: python3 paper.py kill" % (day, hm(close)))
        while True:
            now = clock(); k = (now.hour - 9) * 60 + now.minute - 30; have = any(b.pos for b in tr.books)
            if k >= close - 4 and not have: break
            if stop["now"]:
                for b in tr.books: b.risk.halt = b.risk.halt or "stopped by hand"
            if k >= 1:
                try:
                    bars = {s: F.day_bars(s, [day], "iex")[day] for s in syms}
                    quotes = {s: F.quote(s) for s in syms}; age = patch(bars, mids, quotes, k)
                    for s, q in quotes.items():
                        if good_quote(q): tr.view.setdefault(s, {}).update(bid=q[0], ask=q[1])
                    state_ = "ok"
                    for b in tr.books: state_ = b.risk.feed(age, bool(b.pos))
                    if state_ != "ok": tr.note(None, k, "stale", "newest price is %d minutes old: %s" % (age, state_))
                    tr.minute(k, bars, live_price, "ok" if state_ == "ok" else "stale")
                    for b in tr.books: b.risk.ok()
                    tr.beat(k, feed_state=state_, now=now.timestamp())
                except Exception as e:                                                    # log it, count it, halt on the third in a row
                    for b in tr.books: b.risk.error(str(e)[:150])
                    tr.note(None, max(k, 0), "error", "%s: %s" % (type(e).__name__, str(e)[:200])); tr.beat(k, feed_state="error", now=now.timestamp())
            else: tr.beat(max(k, 0), "waiting", now=now.timestamp())
            if stop["now"] and not any(b.pos for b in tr.books): break
            t_next = (now + datetime.timedelta(minutes=1)).replace(second=5, microsecond=0)
            while clock() < t_next and not stop["now"]:
                sleep(1)
                if any(b.risk.killed() and b.pos for b in tr.books): break                 # act on the kill switch within a second or two
        tr.close_day(); tr.beat(min(max(k, 0), close), "done", now=clock().timestamp())
    finally: os.remove(lock)


def compare(state, cfg, out=print):
    """Did live trading do what the backtest would have done on the same days? Each day starts from the live book's own equity, in a throwaway folder."""
    import tempfile
    import judge
    T, L, _ = judge.read(state); T = [t for t in T if t["mode"] == "live"]; days = sorted({x["day"] for x in L if x["what"] == "day done" and x["mode"] == "live"}); names = [b["name"] for b in cfg["books"]]; live, back = {}, {}
    today = datetime.datetime.now(F.ET).date().isoformat(); days = [d for d in days if d < today]                       # full-market prices of a day are free from the next day on
    for d in days:
        with tempfile.TemporaryDirectory() as tmp:
            tr = Trader(tmp, cfg, mode="practice", out=lambda *a: None); replay_day(tr, d, {s: F.day_bars(s, [d], "sip")[d] for s in symbols(cfg)}, history(cfg, d)); R = judge.read(tmp)[0]
        for t in R: back[(t["book"], d, t["entry_time"], t["side"])] = t["pnl_pct"]
        for t in T:
            if t["day"] == d and t["book"] in names: live[(t["book"], d, t["entry_time"], t["side"])] = t["pnl_pct"]
        out("%s: %d live trades, %d in the replay" % (d, sum(k[1] == d for k in live), sum(k[1] == d for k in back)))
    res = dict(days=len(days), live=len(live), replay=len(back), same=len(set(live) & set(back)), live_total=sum(live.values()), replay_total=sum(back.values()), last=days[-1] if days else None)
    write_json(os.path.join(state, "compare.json"), res); out("%(same)d of %(live)d live trades match the replay (%(replay)d trades). Live total %(live_total)+.2f%%, replay total %(replay_total)+.2f%%." % res); return res


def cmd_check():
    ok = True; now = datetime.datetime.now(F.ET); day = now.date().isoformat()
    print("New York time %s; %s" % (now.strftime("%a %Y-%m-%d %H:%M"), "session today, closes %s" % hm(cal.close_minute(day)) if cal.is_session(day) else "market closed today"))
    cfg = load_config(); print("rules %s: %s" % (cfg["id"], ", ".join(b["name"] for b in cfg["books"])))
    try:
        H = history(cfg, day)
        for s, x in H.items(): print("%s: %d earlier sessions loaded, last %s" % (s, len(x), max(x)))
        print("latest quotes:", {s: F.quote(s) for s in symbols(cfg)})
    except Exception as e: ok = False; print("PROBLEM:", e)
    print("ready" if ok else "not ready"); return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("cmd", choices=("check", "run", "catchup", "replay", "pause", "kill", "resume", "status", "report", "compare"))
    ap.add_argument("--state", default="~/momentum_paper"); ap.add_argument("--from", dest="d0"); ap.add_argument("--to", dest="d1"); a = ap.parse_args(argv)
    d = os.path.abspath(os.path.expanduser(a.state)); kill = os.path.join(d, "KILL")
    if a.cmd == "check": sys.exit(0 if cmd_check() else 1)
    if a.cmd == "kill": os.makedirs(d, exist_ok=True); open(kill, "w").write("on\n"); print("KILL SWITCH ON: the running bot closes everything and won't enter. Undo with: paper.py resume"); return
    if a.cmd == "pause": os.makedirs(d, exist_ok=True); open(os.path.join(d, "PAUSE"), "w").write("on\n"); print("PAUSED: no new trades. An open trade is still managed. Undo with: paper.py resume"); return
    if a.cmd == "resume":
        for p in (kill, os.path.join(d, "PAUSE")):
            if os.path.exists(p): os.remove(p)
        print("Pause and kill switch are off."); return
    if a.cmd == "run": run_live(d); return
    if a.cmd == "replay":
        if not (a.d0 and a.d1) or a.state == "~/momentum_paper": sys.exit("replay needs --from, --to and its own --state folder, so practice runs never mix with the real test")
        run_replay(d, a.d0, a.d1, "practice"); return
    if a.cmd == "catchup":
        st = os.path.join(d, "state.json"); last = json.load(open(st))["last_day"] if os.path.exists(st) else None
        if not last: sys.exit("nothing on the books yet: use run first")
        today = datetime.datetime.now(F.ET).date(); d0 = (datetime.date.fromisoformat(last) + datetime.timedelta(days=1)).isoformat()
        _, n = run_replay(d, d0, (today - datetime.timedelta(days=1)).isoformat(), "replay"); print("%d missed sessions replayed" % n); return
    if a.cmd == "compare": compare(d, load_config()); return
    import judge
    print(judge.status(d) if a.cmd == "status" else judge.report(d, load_config()))


if __name__ == "__main__":
    main()
