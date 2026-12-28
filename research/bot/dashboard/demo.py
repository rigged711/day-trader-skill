"""Sample data for the dashboard: the real paper engine run on made-up prices, in its own temporary folder. Nothing here is a result."""
import copy, datetime, os, shutil, sys, tempfile, threading, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import feed as F, market_calendar as cal, paper                      # noqa: E402

DAYS, TRADED, SEED = 130, 24, 11
DEFAULT = [dict(name="main", symbol="QQQ", band=1.0, sides="long", every=60)]


def prices(sym, days):
    """A random walk with the odd trending day. Made up."""
    rng = np.random.default_rng([SEED] + [ord(c) for c in sym]); p = 400.0 + 10 * (sum(map(ord, sym)) % 15); out = {}
    for d in days:
        n = cal.close_minute(d); p *= 1 + rng.normal(0, .003); r = rng.normal(rng.normal(0, 1) * 1.6e-5, 4.2e-4, n); path = p * np.exp(np.cumsum(np.concatenate([[0], r]))); A = np.full((390, 6), np.nan)
        A[:n, 0], A[:n, 3] = path[:-1], path[1:]; w = np.abs(rng.normal(0, 2.2e-4, (n, 2))); A[:n, 1] = np.maximum(path[:-1], path[1:]) * (1 + w[:, 0]); A[:n, 2] = np.minimum(path[:-1], path[1:]) * (1 - w[:, 1])
        t = np.arange(n) / n; A[:n, 4] = np.round(60000 * (1.8 - 3.2 * t + 3.2 * t * t) * rng.lognormal(0, .4, n)); A[:n, 5] = A[:n, 1:4].mean(1); out[d] = A; p = path[-1]
    return out


class Demo:
    """Keeps a pretend session going: one made-up minute every `step` seconds, starting over a while after the close."""
    demo = True

    def __init__(self, cfg, step=2.0):
        self.cfg = dict(copy.deepcopy(cfg), id="demo", account=float(cfg["account"])); self.cfg["books"] = self.cfg["books"] or DEFAULT; self.step, self.dir = step, tempfile.mkdtemp(prefix="breakwater-demo-")
        end = (datetime.datetime.now(F.ET).date() + datetime.timedelta(days=1)).isoformat(); self.days = cal.previous_sessions(end, DAYS + 3)
        while self.days[-1] in cal.EARLY: self.days.pop()                                   # end on a full day, so the demo has time to run
        self.P = {s: prices(s, self.days) for s in paper.symbols(self.cfg)}; self.k = 0; self.lock = threading.Lock(); self.stop = threading.Event(); self.build()
        while not self.tr.books[0].pos and len(self.days) > TRADED + 40:                     # open on a day with a trade, won or lost, so every part of the page has something to show
            self.days.pop()
            while self.days[-1] in cal.EARLY: self.days.pop()
            self.build()

    def hist(self, i): return {s: {d: P[d] for d in self.days[i - 17:i]} for s, P in self.P.items()}

    def bars(self, i): return {s: P[self.days[i]] for s, P in self.P.items()}

    def build(self):
        for f in os.listdir(self.dir): os.remove(os.path.join(self.dir, f))
        self.tr = paper.Trader(self.dir, self.cfg, mode="demo", out=lambda *a: None); n = len(self.days)
        for i in range(n - TRADED, n - 1): paper.replay_day(self.tr, self.days[i], self.bars(i), self.hist(i))
        self.tr.open_day(self.days[-1], self.hist(n - 1)); self.k = 0
        while self.k < 150 and not self.tr.books[0].pos: self.advance()
        if self.tr.books[0].pos:
            for _ in range(20): self.advance()

    def advance(self):
        self.k += 1; done = self.k >= self.tr.close_min; self.quotes()
        if done: self.tr.close_day()
        else: self.tr.minute(self.k, self.bars(-1))
        self.tr.beat(min(self.k, self.tr.close_min), "done" if done else "running")

    def quotes(self):
        for s in self.P: q = self.quote(s); self.tr.view.setdefault(s, {}).update(bid=q[0], ask=q[1])

    def run(self):
        rest = 0
        while not self.stop.wait(self.step):
            with self.lock:
                if self.k < self.tr.close_min: self.advance(); rest = 0
                else:
                    rest += 1; self.tr.beat(self.tr.close_min, "done")
                    if rest * self.step > 60: self.build()

    def start(self): threading.Thread(target=self.run, daemon=True).start(); return self

    def close(self): self.stop.set(); shutil.rmtree(self.dir, ignore_errors=True)

    # ---- the same questions data.Market answers
    def today(self): return self.days[-1], max(self.k, 1)

    def minutes(self, sym, n):
        out = {d: self.P[sym][d] for d in self.days[-n:]}; A = out[self.days[-1]].copy(); A[max(self.k, 1):] = np.nan; out[self.days[-1]] = A; return out

    def daily(self, sym, n=130): return [(d, float(A[0, 0]), float(np.nanmax(A[:, 1])), float(np.nanmin(A[:, 2])), float(A[~np.isnan(A[:, 3])][-1, 3]), float(np.nansum(A[:, 4]))) for d, A in ((d, self.P[sym][d]) for d in self.days[:-1])]

    def quote(self, sym): p = float(self.P[sym][self.days[-1]][min(max(self.k, 1), self.tr.close_min) - 1, 3]); return round(p - .01, 2), round(p + .02, 2), 1.0

    def feed_name(self, live): return "Made-up prices for the demo."
