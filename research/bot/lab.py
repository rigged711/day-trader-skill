"""Shared pieces for every backtest here: the locked holdout, metrics, walk-forward, and the account rules
(0.5% risk a trade, 2% daily loss stop, 1x equity, stop counted first). See PROTOCOL.md."""
import datetime, json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("BOT_DATA", os.path.join(os.path.expanduser("~"), "momentum_data"))
START, RISK, DAY_STOP = 25000.0, 0.005, 0.02
HOLDOUT = "2025-01-01"                       # nothing on or after this date is loaded without final=True
WF_YEARS = range(2019, 2025)
HOLDOUT_LOG = os.path.join(HERE, "results", "holdout_log.jsonl")


class HoldoutLocked(Exception):
    pass


def open_holdout(what, data="index"):
    """Record a look at the holdout. A second, different use of the same data is refused (index funds and small caps each get one)."""
    os.makedirs(os.path.dirname(HOLDOUT_LOG), exist_ok=True)
    past = [x for x in map(json.loads, open(HOLDOUT_LOG)) if x.get("data", "index") == data] if os.path.exists(HOLDOUT_LOG) else []
    if past and past[0]["what"] != what:
        raise HoldoutLocked("the holdout was already used for %r" % past[0]["what"])
    with open(HOLDOUT_LOG, "a") as f:
        f.write(json.dumps(dict(what=what, data=data, at=datetime.datetime.now(datetime.timezone.utc).isoformat()[:19])) + "\n")


def holdout_open(data="index"):
    return os.path.exists(HOLDOUT_LOG) and any(x.get("data", "index") == data for x in map(json.loads, open(HOLDOUT_LOG)))


def cut(days, final=False):
    """Boolean mask of the days a test may see."""
    days = np.asarray(days)
    return days >= HOLDOUT if final else days < HOLDOUT


def metrics(trades, days, start=START):
    """trades: list of dicts with day, pnl (dollars, after costs). days: every session in the period (idle days count as 0)."""
    bad = [t for t in trades if not math.isfinite(t["pnl"])]
    if bad: raise ValueError("%d trades have no valid P&L, first: %r" % (len(bad), bad[0]))
    ix = {d: i for i, d in enumerate(days)}
    daily = np.zeros(len(days))
    for t in trades: daily[ix[t["day"]]] += t["pnl"]
    eq = start + np.cumsum(daily)
    before = np.concatenate([[start], eq[:-1]])
    r = daily / before
    p = np.array([t["pnl"] for t in trades]) if trades else np.zeros(0)
    w, l = p[p > 0], p[p <= 0]
    peak = np.maximum.accumulate(np.concatenate([[start], eq]))
    dd = float((np.concatenate([[start], eq]) / peak - 1).min())
    sd = r.std(ddof=1) if len(r) > 1 else 0
    return dict(n=len(p), net=float(p.sum()), ret=float(eq[-1] / start - 1) if len(eq) else 0.0,
                cagr=float((eq[-1] / start) ** (252 / len(days)) - 1) if len(days) and eq[-1] > 0 else -1.0 if len(days) else 0.0,
                win=float((p > 0).mean()) if len(p) else 0.0, avg_win=float(w.mean()) if len(w) else 0.0,
                avg_loss=float(l.mean()) if len(l) else 0.0, pf=float(w.sum() / -l.sum()) if len(l) and l.sum() < 0 else float("inf"),
                maxdd=dd, sharpe=float(r.mean() / sd * math.sqrt(252)) if sd else 0.0,
                t=float(r.mean() / sd * math.sqrt(len(r))) if sd else 0.0, worst_day=float(r.min()) if len(r) else 0.0)


def line(name, m):
    return ("%-34s n=%5d net $%9.0f (%+6.1f%%, %+5.1f%%/yr) win %2.0f%% avg win $%6.0f avg loss $%6.0f PF %.2f maxDD %5.1f%% Sharpe %+.2f t %+.1f"
            % (name, m["n"], m["net"], 100 * m["ret"], 100 * m["cagr"], 100 * m["win"], m["avg_win"], m["avg_loss"], m["pf"],
               100 * m["maxdd"], m["sharpe"], m["t"]))


def walk_forward(runs, days, min_trades=50):
    """runs: {version: list of trades as fractions of equity: dict(day, r)}. For each test year pick the version with the
    best Sharpe on all earlier years, then trade it in that year. Returns (joined trades, picks)."""
    days = list(days); out = []; picks = {}
    for y in WF_YEARS:
        past = [d for d in days if d < "%d-01-01" % y]; best = None
        for v, tr in runs.items():
            m = metrics(compound([t for t in tr if t["day"] < "%d-01-01" % y]), past)
            if m["n"] >= min_trades and (best is None or m["sharpe"] > best[0]): best = (m["sharpe"], v)
        if best is None: picks[y] = None; continue
        picks[y] = best[1]; out += [t for t in runs[best[1]] if t["day"][:4] == str(y)]
    return out, picks


def compound(trades, start=START):
    """Turn per-trade returns on equity (r, sized at the day's opening equity) into dollar P&L that compounds daily."""
    eq = start; out = []; day = None; day_eq = start
    for t in sorted(trades, key=lambda t: t["day"]):
        if t["day"] != day: day, day_eq = t["day"], eq
        pnl = day_eq * t["r"]; eq += pnl; out.append(dict(t, pnl=pnl))
    return out


def stretches(trades, days, n=10):
    """Every run of n sessions in a row (10 is two weeks) that had at least one trade: (share that ended in profit, typical result, worst, how many), results as a share of the account."""
    ix = {d: i for i, d in enumerate(days)}; r, k = np.zeros(len(days)), np.zeros(len(days))
    for t in trades: r[ix[t["day"]]] += t["r"]; k[ix[t["day"]]] += 1
    s = np.convolve(r, np.ones(n), "valid"); s = s[np.convolve(k, np.ones(n), "valid") > 0]
    return (float((s > 0).mean()), float(np.median(s)), float(s.min()), len(s)) if len(s) else (float("nan"),) * 3 + (0,)


def size(equity, price, stop, cap=1.0, risk=RISK):
    """Whole shares so that hitting the stop loses at most risk x equity, and the position is at most cap x equity."""
    dist = abs(price - stop)
    if not (dist > 0 and price > 0 and equity > 0): return 0
    return max(0, int(min(risk * equity / dist, cap * equity / price)))


def grade(wf, all_runs, wf_days, dev_days, double, rand_pct, min_t=1.5):
    """The six pass rules in PROTOCOL.md. Returns [(rule, value, passed)]."""
    m = metrics(compound(wf), wf_days)
    yrs = {y: sum(t["r"] for t in wf if t["day"][:4] == str(y)) for y in WF_YEARS}
    good = [metrics(compound(tr), dev_days)["net"] > 0 for tr in all_runs.values()]
    rest = sorted(wf, key=lambda t: -t["r"])[5:]
    mr = metrics(compound(rest), wf_days); m2 = metrics(compound(double), wf_days)
    return [("1. PF >= 1.10 and t >= %.1f" % min_t, "PF %.2f, t %.1f" % (m["pf"], m["t"]), m["pf"] >= 1.10 and m["t"] >= min_t),
            ("2. profitable in 4+ of 6 years", "%d of 6" % sum(v > 0 for v in yrs.values()), sum(v > 0 for v in yrs.values()) >= 4),
            ("3. 60%+ of versions profitable", "%d of %d" % (sum(good), len(good)), np.mean(good) >= 0.6),
            ("4. profitable without best 5", "$%.0f" % mr["net"], mr["net"] > 0),
            ("5. beats 95% of random entries", "%.1f%%" % rand_pct, rand_pct >= 95),
            ("6. profitable at double costs", "$%.0f" % m2["net"], m2["net"] > 0)]
