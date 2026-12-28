"""Reads the paper trader's books and grades them against RULES.md. Used by paper.py status and paper.py report."""
import csv, json, os
import numpy as np
import lab, market_calendar as cal

LIMITS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_limits.json")


def read(d):
    p = os.path.join(d, "trades.csv"); T = list(csv.DictReader(open(p))) if os.path.exists(p) else []
    for t in T:
        for k in ("entry", "stop", "exit", "costs", "pnl", "pnl_pct", "equity_after"): t[k] = float(t[k])
        t["shares"] = int(t["shares"])
    p = os.path.join(d, "decisions.jsonl"); L = [json.loads(x) for x in open(p)] if os.path.exists(p) else []
    p = os.path.join(d, "state.json"); S = json.load(open(p)) if os.path.exists(p) else None
    return T, L, S


def sessions(L): return sorted({x["day"] for x in L if x["what"] == "day done"})


def summary(name, T, days, start):
    if not T: return "%-10s no trades yet" % name
    m = lab.metrics([dict(day=t["day"], pnl=t["pnl"]) for t in T], sorted(set(days) | {t["day"] for t in T}), start)
    return "%-10s %4d trades  net $%8.2f (%+.2f%%)  win %2.0f%%  avg win $%.2f  avg loss $%.2f  profit factor %.2f  worst drop %.1f%%" % (
        name, m["n"], m["net"], 100 * m["ret"], 100 * m["win"], m["avg_win"], m["avg_loss"], m["pf"], 100 * m["maxdd"])


def status(d):
    T, L, S = read(d)
    if not S: return "Nothing here yet. Start with: python3 paper.py run"
    out = ["Books in %s, rules %s%s" % (d, S["config"], "   *** KILL SWITCH ON ***" if os.path.exists(os.path.join(d, "KILL")) else "")]
    for n, b in S["books"].items():
        p = b["pos"]; out.append("%-10s equity $%.2f, %s" % (n, b["equity"], "in a trade: %s %d at %.2f, stop %.2f (%s)" % ("long" if p["side"] > 0 else "short", p["shares"], p["entry"], p["stop"], p["why"]) if p else "flat"))
    out += ["last lines of the log:"] + ["  %s %s %s %s: %s" % (x["day"], x["time"], x["book"], x["what"], x["msg"]) for x in L[-5:]]
    return "\n".join(out)


def risks(T):
    """Each trade's risk down to its stop, in % of what the account had when the trade was opened: the day's start plus the trades closed by then. Trades of a day can overlap, so the books' running total isn't that number."""
    out, by = [], {}
    for t in T: by.setdefault((t["book"], t["day"]), []).append(t)
    for D in by.values():
        start = D[0]["equity_after"] - D[0]["pnl"]; out += [100 * abs(t["entry"] - t["stop"]) * t["shares"] / (start + sum(u["pnl"] for u in D[:n] if u["exit_time"] <= t["entry_time"])) for n, t in enumerate(D)]
    return out


def checks(T, L, lim, account, cmp=None):
    """[(rule, what happened, True / False / None when it is too early)]. Hard rules fail at any time; the rest wait for enough trades."""
    live = [t for t in T if t["mode"] == "live"]; done = len(T) >= lim["min_trades"] and len({t["day"][:4] + str(cal.datetime.date.fromisoformat(t["day"]).isocalendar()[1]) for t in T}) >= lim["min_weeks"]
    by = {}; worst = 0.0
    for t in T: by.setdefault((t["book"], t["day"]), 0.0); by[(t["book"], t["day"])] += t["pnl_pct"]
    if by: worst = min(by.values())
    risk = max(risks(T), default=0.0)
    late = [t["id"] for t in T if t["exit_time"] > ("12:56" if t["day"] in cal.EARLY else "15:56") or "ERROR" in t["why_out"]]
    tot = sum(t["pnl_pct"] for t in T); w = sum(t["pnl_pct"] for t in T if t["pnl_pct"] > 0); l = -sum(t["pnl_pct"] for t in T if t["pnl_pct"] < 0); pf = w / l if l else float("inf")
    best5 = tot - sum(sorted((t["pnl_pct"] for t in T), reverse=True)[:5]); dd = 0.0; peak = eq = 0.0
    for t in sorted(T, key=lambda t: (t["day"], t["exit_time"])): eq += t["pnl_pct"]; peak = max(peak, eq); dd = min(dd, eq - peak)
    err = len({x["day"] for x in L if x["what"] == "error"}); nd = max(len(sessions(L)), 1)
    out = [("risk a trade never above 0.5%", "largest %.2f%%" % risk, risk <= 0.505),
            ("no day worse than -2.2%", "worst %.2f%%" % worst, worst >= -2.2),
            ("every trade closed before the bell", "%d late" % len(late), not late),
            ("total loss never past %.1f%%" % lim["max_drop"], "worst drop %.2f%%" % dd, dd >= lim["max_drop"]),
            ("data errors on at most 5% of days", "%d of %d days" % (err, nd), err / nd <= 0.05 if nd >= 20 else None),
            ("at least %d%% of trades taken live" % lim.get("min_live", 0), "%d of %d" % (len(live), len(T)), 100 * len(live) / len(T) >= lim.get("min_live", 0) if done else None),
            ("at least %d%% of live trades match the replay" % lim.get("min_match", 0), "%d of %d" % (cmp["same"], max(cmp["live"], cmp["replay"])) if cmp else "run compare", 100 * cmp["same"] / max(cmp["live"], cmp["replay"], 1) >= lim["min_match"] if done and cmp else None),
            ("live no more than %.3f%% a trade behind the replay" % lim.get("max_lag", 0), "%+.3f%%" % ((cmp["live_total"] - cmp["replay_total"]) / max(cmp["live"], 1)) if cmp else "run compare", (cmp["live_total"] - cmp["replay_total"]) / max(cmp["live"], 1) >= -lim["max_lag"] - 1e-9 if done and cmp else None),
            ("total result at least %+.1f%%" % lim["min_total"], "%+.2f%%" % tot, tot >= lim["min_total"] if done else None),
            ("profit factor at least %.2f" % lim["min_pf"], "%.2f" % pf if T else "-", pf >= lim["min_pf"] if done else None),
            ("still not losing much without the 5 best trades (%+.1f%%)" % lim["min_without_best5"], "%+.2f%%" % best5, best5 >= lim["min_without_best5"] if done else None)]
    return out if "min_match" in lim else out[:5] + out[8:]                              # the small-cap account always trades after the close: nothing to compare


def report(d, cfg, limits=LIMITS):
    T, L, S = read(d); lim = json.load(open(limits))
    if not S: return "Nothing here yet. Start with: python3 paper.py run"
    days = sessions(L); out = ["Paper test since %s: %d session%s, %d of %d trades" % (S["started"], len(days), "" if len(days) == 1 else "s", len(T), lim["min_trades"])]
    for b in cfg["books"]: out.append(summary(b["name"], [t for t in T if t["book"] == b["name"]], days, cfg["account"]))
    p = os.path.join(d, "compare.json"); C = checks(T, L, lim, cfg["account"], json.load(open(p)) if os.path.exists(p) else None); out.append("")
    for r, v, ok in C: out.append("  %-62s %-18s %s" % (r, v, "PASS" if ok else "too early" if ok is None else "FAIL"))
    hard = any(ok is False for _, _, ok in C[:4]); early = any(ok is None for _, _, ok in C)
    out.append("\nVERDICT: " + ("FAIL. Stop and find out why." if hard or (not early and any(not ok for _, _, ok in C)) else "too early to say. Keep going." if early else
               "PASS. The bot runs as designed and the results fit the backtest. " + lim["pass_means"]))
    return "\n".join(out)
