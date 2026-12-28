"""Paper account for small caps (round 3 in PROTOCOL.md). Pretend money only: it reads market data and keeps its own books. It has no broker login and no order code, so it can't place a real trade.

  python3 paper_small.py run                 trades every finished session since the last one on the books (from 16:20 ET on, or any later day)
  python3 paper_small.py status | report     the account now | the results so far against the rules in RULES.md
  python3 paper_small.py pause | kill        no new sessions until resume (there is never a trade left open overnight, so both do the same here)
  python3 paper_small.py resume

Why after the close: full-market prices are free 15 minutes late, not live. So the bot takes the finished day, walks through it minute by minute, lets the rule see only what was public at that minute,
and books each trade at the price it would have got, spread and slippage included. Same code as the backtest, on days nobody has seen when the rule was frozen (paper_small.json).
Books and logs live in --state (default books/small next to this file, so they can be committed): trades.csv (every trade and why), decisions.jsonl (every signal, taken or not, and why), equity.csv, state.json,
charts/ (the candles of each traded stock) and days/ (everything the bot saw that day). Git ignores the last two: price data may not be republished."""
import argparse, csv, datetime, hashlib, json, os, pickle, time
import numpy as np
import coach as C, feed, filings as FI, flush as FL, lab, market_calendar as cal, paper, resting as RS, run_round3 as R, run_round4 as R4

HERE = os.path.dirname(os.path.abspath(__file__)); CONFIG = os.path.join(HERE, "paper_small.json"); EVENINGS = os.path.join(HERE, "paper_small_evenings.json"); BOOK = "small"; BOOKS = os.path.join(HERE, "books", "small"); READY = datetime.time(16, 20); MAX_ERRORS = 3


def hm(t):
    """Minutes from 4:00 ET as a clock time."""
    t = int(t); return "%02d:%02d" % (4 + t // 60, t % 60)


def load_config(path=CONFIG):
    c = json.load(open(path)); c["id"] = hashlib.sha256(json.dumps({k: v for k, v in c.items() if k not in ("note", "id")}, sort_keys=True).encode()).hexdigest()[:8]; c["books"] = [dict(name=BOOK, symbol="")]; return c


def coach(cfg): return dict(np.load(os.path.join(HERE, cfg["coach"]))) if cfg.get("coach") else None


def prepare(d, x):
    """Hand a freshly built day (newday.build) to the backtest's own functions."""
    prev = cal.previous_sessions(d, 1)[0]; R.W.update({"new": {d: FL.Day(d, x["X"])}, "new prints": {d: x.get("prints")}, "b": json.load(open(C.SPREAD))["b"], "daily": {d: x["daily"]}, "heat": {d: tuple(x["heat"])}, "prev": {d: prev},
                                                       "who": {(s, d[:4]): s for s in x["filed"]}, "filed": x["filed"],
                                                       "lists": {prev: x.get("threshold") or set()}, "yesterday": {(d, s): v for s, v in (x.get("yesterday") or {}).items()}}); return R.W["new"][d]


def words(cfg, day, i, t, X):
    """The reason for a trade in plain words, from what the chart showed."""
    f = dict(zip(C.NAMES, X)); s = "up %.0f%% on the day, %.0f%% under its high, %s VWAP by %.0f%%, no. %d by dollars traded" % (100 * (np.exp(f["up"]) - 1), -100 * f["from_high"], "over" if f["vs_vwap"] >= 0 else "under", 100 * abs(f["vs_vwap"]), f["rank"])
    if f.get("offers365") and f["offers365"] > 0: s += ", sold new shares %s in the last year" % ("once" if f["offers365"] == 1 else "%d times" % f["offers365"])
    return s


def signals(cfg, d, day, P):
    """Every moment of the day the rule was interested in, best first within a minute, and the trades it makes: ([decision], [trade])."""
    kind, x = cfg["idea"], cfg["exit"]; log = []
    if not day.n: return log, []
    if kind in ("k3", "k4"):
        m = R.moments((kind, d))
        if m is None: return log, []
        raw = C.unpacked(P, m["X"]); no = R4.blocked_day((d, m["s"], m["t"])) if cfg.get("borrow_check") else np.zeros(len(raw), int); in_time = m["t"] < cfg.get("last", 720); good = (raw > cfg["need"]) & in_time; s = np.where((no == 0) & in_time, raw, -np.inf); R.W["D"], R.W["S"] = {k: v for k, v in m.items() if k != "X"}, {x: s}; T = R.played((kind, d, x, cfg["need"], 0, len(s)))[0]; best = int(np.argmax(np.where(in_time, raw, -np.inf))); at = {(str(a), int(b)): n for n, (a, b) in enumerate(zip(m["s"], m["t"]))}
        log.append((None, "day", "%d stocks up 30%%+, %d moments looked at, best score %+.2f%% (%s at %s), needs %+.2f%%" % (len(set(m["s"][in_time])), in_time.sum(), 100 * raw[best], m["s"][best], hm(m["t"][best]), 100 * cfg["need"]) if in_time.any() else "no stock was up 30%% on 500,000+ shares before %s" % hm(cfg["last"])))
        for code, why in ((1, "on Nasdaq's threshold list, so there's probably nothing to borrow"), (2, "under the short-sale restriction")):
            for a in sorted(set(m["s"][good & (no == code)])): log.append((None, "no trade", "%s scored high enough, but it's %s" % (a, why)))
        for t in T: n = at[(t["s"], t["k"])]; t["exit"] = x; t["why_in"] = "the model expects %+.1f%% after costs, needs %+.1f%%: %s" % (100 * s[n], 100 * cfg["need"], words(cfg, day, int(m["i"][n]), t["k"], m["X"][n]))
        return log, T
    if kind == "k6":
        z, b, _ = cfg["rule"]; m = R.bids_out(d)
        if m is None: return log, []
        X = m.pop("X"); s = np.full(len(X), np.nan); real = np.isfinite(m["depth %s" % z]); s[real] = C.unpacked(P, np.concatenate([X, m["depth %s" % z][:, None]], 1)[real]); R.W["D"], R.W["S"] = m, {(z, b): s}; T = R.coached((d, z, b, cfg["need"], 0, len(s)))[0]
        at = {(int(i), int(k)): n for n, (i, k) in enumerate(zip(m["i"], m["t"]))}; log.append((None, "day", "%d stocks up 30%%+, %d waiting bids scored, %d good enough, %d hit" % (day.n, real.sum(), (s > cfg["need"]).sum(), len(T))))
        for t in T: n = at[(t["i"], t["k"])]; t["why_in"] = "a waiting bid %.1f%% under the last price was hit, the model expects %+.1f%% after costs and needs %+.1f%%: %s" % (100 * t["dist"] / (1 + t["dist"]), 100 * s[n], 100 * cfg["need"], words(cfg, day, t["i"], t["k"], X[n]))
        return log, T
    if kind == "k5":
        T = R.account(RS.trades(day, tuple(cfg["rule"]), 330 + cal.close_minute(d) - 5, lambda i, t: R.half(day, [i], [t])[0])); X = R.facts(d, day)
        log.append((None, "day", "%d stocks up 30%%+, %d waiting bids were hit" % (day.n, len(T))))
        for t in T: t["why_in"] = "a waiting bid %.1f%% under the last price was hit: %s" % (100 * t["dist"] / (1 + t["dist"]), words(cfg, day, t["i"], t["k"], X[t["i"], t["k"]]))
        return log, T
    G = R.candles((d, cfg["slip"])); keep = lambda g: (cfg["rule"][0] == "any" or g["support"]) and (cfg["rule"][1] == "all" or g["leader"])
    if kind == "k2":
        s = C.unpacked(P, np.stack([g["X"] for g in G])) if G else []; ok = {id(g): v for g, v in zip(G, s)}; keep = lambda g: ok[id(g)] > cfg["need"]
    log.append((None, "day", "%d stocks up 30%%+, %d flush candles bought back, %d worth taking" % (day.n, len(G), sum(map(keep, G))))); T = R.flush_trades(G, x, keep); by = {(g["s"], g["t"]): g for g in G}
    for t in T: g = by[(t["s"], t["k"])]; t["why_in"] = "flushed under the last low, back over it %d seconds into the minute: %s" % (g["ms"] // 1000, words(cfg, day, g["i"], g["j"], g["X"]))
    return log, T


def take_back(folder, d):
    """A run that died while booking day d left some of it behind. Takes that out, so the day can be booked again. Returns how many trades it took out."""
    n = 0
    for f in ("trades.csv", "equity.csv"):
        p = os.path.join(folder, f)
        if not os.path.exists(p): continue
        with open(p, newline="") as h: L = list(csv.reader(h))
        i = L[0].index("day"); keep = [r for r in L if len(r) == len(L[0]) and r[i] != d]
        if len(keep) < len(L):
            with open(p + ".new", "w", newline="") as h: csv.writer(h).writerows(keep)
            os.replace(p + ".new", p); n += (len(L) - len(keep)) * (f == "trades.csv")
    return n


def book_day(tr, d, day, log, T):
    """Whole shares, then the books. The day counts as done only when the state is saved at the very end."""
    b = tr.books[0]; b.s.update(day=d, open_equity=b.s["equity"], traded=0); start = b.s["equity"]; tr.day = d; rows, done = [], []; n = take_back(tr.dir, d)
    if n: tr.note(b, None, "note", "the last run stopped while booking this day, so its %d trades were taken back and are booked again" % n)
    for k, what, msg in log: tr.note(b, None, what, msg)
    for t in sorted(T, key=lambda t: t["k"]):
        left = start + min(sum(p for x, p in done if x <= t["k"]), 0.0); n = min(int(t["w"] * start / t["e"]), int(lab.RISK * left / max(abs(t["stop"] - t["e"]), 1e-9) + 1e-9))          # the test's size, but never above 0.5% of what the account has left at that moment, down to the stop as booked
        if n < 1: tr.note(b, None, "no trade", "%s at %s: no room for one share" % (t["s"], hm(t["k"]))); continue
        money = n * t["e"]; pnl = money * t["r"] / t["w"]; gross = t["side"] * (t["px"] - t["e"]) * n if not t["why"].count("+") else pnl; b.s["equity"] += pnl; b.s["traded"] += 1; done.append((t["x"], pnl)); why = t["why"] or ("stop" if t["stopped"] else "took profit at the target" if t.get("exit") == "2R" and t["x"] < 330 + cal.close_minute(d) - 5 else "closed before the bell")
        rows.append(dict(id="%s-%s-%s-%s" % (BOOK, d, t["s"], hm(t["k"]).replace(":", "")), book=BOOK, mode=tr.mode, day=d, symbol=t["s"], side="long" if t["side"] > 0 else "short", shares=n, signal_time=hm(t["k"]), entry_time=hm(t["k"]), entry="%.4f" % t["e"], stop="%.4f" % t["stop"], why_in=t["why_in"],
                         exit_time=hm(t["x"]), exit="%.4f" % t["px"], why_out=why, costs="%.2f" % (money * t["lost"] if "lost" in t else max(gross - pnl, 0)), pnl="%.2f" % pnl, pnl_pct="%.4f" % (100 * pnl / start), equity_after="%.2f" % b.s["equity"], config=tr.cfg["id"]))
        tr.note(b, None, "trade", "%s %s %d %s at %.2f, out at %s at %.2f (%s), P&L $%.2f" % (hm(t["k"]), "BUY" if t["side"] > 0 else "SHORT", n, t["s"], t["e"], hm(t["x"]), t["px"], why, pnl))
    for r in rows: tr.trade(r)
    first = min((r["entry_time"] for r in rows), default="09:30")
    p = os.path.join(tr.dir, "equity.csv"); new = not os.path.exists(p); eq = start
    with open(p, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["day", "time", "book", "value"])
        w.writerow([d, min(first, "09:30"), BOOK, "%.2f" % start])
        for r in sorted(rows, key=lambda r: r["exit_time"]): eq += float(r["pnl"]); w.writerow([d, r["exit_time"], BOOK, "%.2f" % eq])
        w.writerow([d, hm(330 + cal.close_minute(d)), BOOK, "%.2f" % eq])
    tr.st["last_day"] = d; tr.st["started"] = tr.st["started"] or d; tr.save(); tr.note(b, None, "day done", "%d trades, equity $%.2f (%+.2f%% on the day)" % (len(rows), b.s["equity"], 100 * (b.s["equity"] / start - 1)))


def due(last, now):
    """Finished sessions after `last` (or only the newest one when the books are empty)."""
    d = now.date(); out = []
    for k in range(30):
        x = (d - datetime.timedelta(days=k)).isoformat()
        if last and x <= last: break
        if cal.is_session(x) and (k or now.time() >= READY):
            out.append(x)
            if not last: break
    return out[::-1]


def save_charts(folder, d, X, T):
    """The candles of the stocks traded that day, small enough to keep with the books: {ticker: {pc: yesterday's close, bars: [minute from 4:00, open, high, low, close, volume]}}."""
    if not T: return
    os.makedirs(os.path.join(folder, "charts"), exist_ok=True); out = {}
    for s in sorted({t["s"] for t in T}): A = np.array(X[s]["bars"], float); out[s] = dict(pc=round(float(X[s]["row"]["pc"]), 4), bars=[[int(m)] + [round(float(v), 4) for v in A[m, :4]] + [int(np.nan_to_num(A[m, 4]))] for m in np.nonzero(~np.isnan(A[:, 3]))[0]])
    with open(os.path.join(folder, "charts", d + ".json"), "w") as f: json.dump(out, f, separators=(",", ":"))


def run(state, build=None, clock=lambda: datetime.datetime.now(feed.ET), out=print, mode="live"):
    import newday
    cfg = load_config(); tr = paper.Trader(state, cfg, mode, out); P = coach(cfg); known = {**json.load(open(EVENINGS)), **tr.st.get("evenings", {})}         # {session: [how many big gainers, how well they held]}: the test's last days, then what this account saw itself
    build = build or (lambda d: newday.build(d, tape=cfg["idea"] in ("k1", "k2"), shorts=bool(cfg.get("borrow_check")), known=known))
    if any(os.path.exists(os.path.join(tr.dir, f)) for f in ("KILL", "PAUSE")): out("Paused: nothing is traded until paper_small.py resume."); return tr
    todo = due(tr.st["last_day"], clock())
    if not todo: out("Nothing to do: no finished session since %s. Today's can run from 16:20 New York time." % (tr.st["last_day"] or "the start"))
    tr.st["ran"] = time.time(); tr.save()
    for d in todo:
        for a in range(MAX_ERRORS):
            try: x = build(d); break
            except Exception as e:
                tr.day = d; tr.note(None, None, "error", "%s: %s" % (type(e).__name__, str(e)[:200]))
                if a == MAX_ERRORS - 1: out("Stopped after %d errors in a row. Nothing was booked for %s; run it again later." % (MAX_ERRORS, d)); return tr
        if x.get("own"): known[d] = x["own"]; tr.st["evenings"] = {k: known[k] for k in sorted(known)[-10:]}
        os.makedirs(os.path.join(tr.dir, "days"), exist_ok=True); pickle.dump(x, open(os.path.join(tr.dir, "days", d + ".pkl"), "wb")); day = prepare(d, x); log, T = signals(cfg, d, day, P); save_charts(tr.dir, d, x["X"], T); book_day(tr, d, day, log, T)
    return tr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("cmd", choices=("run", "status", "report", "pause", "kill", "resume")); ap.add_argument("--state", default=BOOKS); a = ap.parse_args(argv)
    d = os.path.abspath(os.path.expanduser(a.state))
    if a.cmd == "run": run(d); return
    if a.cmd in ("pause", "kill"): os.makedirs(d, exist_ok=True); open(os.path.join(d, a.cmd.upper()), "w").write("on\n"); print("Stopped: no new sessions are traded. Undo with: paper_small.py resume"); return
    if a.cmd == "resume":
        for f in ("KILL", "PAUSE"):
            if os.path.exists(os.path.join(d, f)): os.remove(os.path.join(d, f))
        print("Running again from the next session."); return
    import judge
    print(judge.status(d) if a.cmd == "status" else judge.report(d, load_config(), os.path.join(HERE, "paper_small_limits.json")))


if __name__ == "__main__": main()
