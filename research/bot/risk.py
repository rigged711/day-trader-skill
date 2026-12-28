"""The safety rules, in one place. The paper trader asks here before every entry and after every bar.

  0.5% of equity at risk a trade at most, position value never above equity (no margin)
  2% loss on the day (open trades counted): close everything, no more trades until the next session
  every entry needs a stop on the right side of the price
  flat 5 minutes before the close (15:55, or 12:55 on half days); no entries in the last 25 minutes before that
  pause: a file named PAUSE blocks new entries; an open trade is still managed
  kill switch: a file named KILL in the state folder closes everything and blocks entries until it is removed
  stale data (newest trade or quote over 3 minutes old): no entries; over 6 minutes with a trade open: halt and close
  3 errors in a row: halt and close"""
import os

MAX_RISK, DAY_STOP, MAX_EXPOSURE = 0.005, 0.02, 1.0
FLAT_BEFORE_CLOSE, LAST_ENTRY = 5, 30               # minutes before the close
STALE_BLOCK, STALE_HALT, MAX_ERRORS = 3, 6, 3


class Risk:
    def __init__(self, state_dir):
        self.kill_file, self.pause_file = os.path.join(state_dir, "KILL"), os.path.join(state_dir, "PAUSE"); self.errors = 0; self.halt = None; self.start = None

    # ---- the day
    def new_day(self, equity):
        self.start, self.errors, self.halt = float(equity), 0, None

    def killed(self):
        return os.path.exists(self.kill_file)

    def paused(self):
        return os.path.exists(self.pause_file)

    def error(self, msg):
        self.errors += 1
        if self.errors >= MAX_ERRORS and not self.halt: self.halt = "%d errors in a row, last: %s" % (self.errors, msg)
        return self.halt

    def ok(self):
        self.errors = 0

    def equity(self, now_equity):
        """Call with cash plus open trades at their worst price of the bar. Sets the halt at a 2% loss on the day."""
        if not self.halt and now_equity <= self.start * (1 - DAY_STOP) + 1e-9:
            self.halt = "daily loss limit: down %.2f%% on the day" % (100 * (1 - now_equity / self.start))
        return self.halt

    def feed(self, age_minutes, have_position):
        """Age of the newest price in minutes. Returns 'ok', 'block' (no entries) or 'halt'."""
        if age_minutes is None or age_minutes > STALE_HALT:
            if have_position and not self.halt: self.halt = "stale data: newest price is %s minutes old" % ("?" if age_minutes is None else round(age_minutes))
            return "halt" if have_position else "block"
        return "block" if age_minutes > STALE_BLOCK else "ok"

    def must_exit(self, minute, close_minute):
        """The reason every open trade has to be closed right now, or None."""
        if self.killed(): return "kill switch"
        if self.halt: return self.halt
        if minute >= close_minute - FLAT_BEFORE_CLOSE: return "end of day"
        return None

    # ---- one trade
    def entry(self, side, price, stop, equity, open_value, minute, close_minute, feed="ok"):
        """(shares, reason). shares is 0 when the trade is refused, and reason says why."""
        if self.killed(): return 0, "refused: kill switch is on"
        if self.halt: return 0, "refused: halted (%s)" % self.halt
        if self.paused(): return 0, "refused: paused"
        if feed != "ok": return 0, "refused: data is stale"
        if minute > close_minute - LAST_ENTRY: return 0, "refused: too close to the end of the day"
        if stop is None: return 0, "refused: no stop loss"
        if not (price > 0 and stop > 0) or (stop >= price if side > 0 else stop <= price): return 0, "refused: the stop is on the wrong side of the price"
        dist = abs(price - stop); room = MAX_EXPOSURE * equity - open_value
        left = max(0.0, DAY_STOP * self.start - max(0.0, self.start - equity))      # what is left of today's 2%
        n = int(min(min(MAX_RISK * equity, left) / dist, max(0.0, room) / price))
        return (n, "ok") if n > 0 else (0, "refused: no room for even one share inside the limits")
