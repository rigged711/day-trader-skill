"""Downloads for the clean backtests, stage by stage (Alpaca market data, read only; SEC fails-to-deliver files).

  python3 data_fetch.py ftd       every ticker the SEC saw, 2016-2026, delisted ones included -> ftd_symbols.json
  python3 data_fetch.py index     SPY and QQQ 1-minute bars -> idx/
  python3 data_fetch.py daily     daily bars, raw and split-adjusted, by year (asof = July 1 of that year) -> daily/
  python3 data_fetch.py table     one table a year with everything known before the open -> table/
  python3 data_fetch.py gappers   1-minute bars from 4:00 for small caps up 30%+ -> gap/
  python3 data_fetch.py first5    first 5-minute bar of every liquid stock -> first5/
  python3 data_fetch.py picks     1-minute bars for the stocks S2 and S5 could trade -> picks/
Needs ALPACA_HDR (a file with the two key header lines) and BOT_DATA (the folder to fill). Years: --years 2016-2024."""
import argparse, collections, datetime, json, os, pickle, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np
import lab, market_calendar as cal

ET = ZoneInfo("America/New_York"); D = lab.DATA
_lock = threading.Lock(); _next = [0.0]
SEC_UA = os.environ.get("SEC_USER_AGENT", "day-trader-skill backtest research admin@example.org")


def headers():
    return dict(l.strip().split(": ", 1) for l in open(os.environ["ALPACA_HDR"]) if ": " in l)


def get(path, **p):
    url = "https://data.alpaca.markets" + path + "?" + urllib.parse.urlencode(p)
    for a in range(8):
        with _lock:                                          # 200 requests a minute on the free plan
            t = max(time.time(), _next[0]); _next[0] = t + 0.315
        time.sleep(max(0, t - time.time()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=90) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(10); continue
            if e.code in (400, 401, 403, 404, 422): raise RuntimeError("%d %s" % (e.code, e.read()[:200]))
            time.sleep(2 * (a + 1))
        except OSError: time.sleep(2 * (a + 1))
    raise RuntimeError("no answer from Alpaca after 8 tries: " + path)      # never an empty result that looks like "no data"


def bars(syms, tf, start, end, adj="raw", feed="sip", **kw):
    out = {}; tok = None
    while syms:
        p = dict(symbols=",".join(syms), timeframe=tf, start=start, end=end, limit=10000, adjustment=adj, feed=feed, **kw)
        if tok: p["page_token"] = tok
        d = get("/v2/stocks/bars", **p)
        for s, b in (d.get("bars") or {}).items(): out.setdefault(s, []).extend(b)
        tok = d.get("next_page_token")
        if not tok: break
    return out


def utc(day, h, m):
    t = datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time(h, m), ET).astimezone(datetime.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def grid(blist, h0, n):
    """1-minute bars -> [n, 5] array of o h l c v counted from h0:00 ET (nothing filled in)."""
    A = np.full((n, 5), np.nan, np.float32)
    for x in blist:
        t = datetime.datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(ET); k = int((t.hour - h0) * 60 + t.minute)
        if 0 <= k < n: A[k] = [x["o"], x["h"], x["l"], x["c"], x["v"]]
    return A


def load_daily(y, adj):
    return pickle.load(open("%s/daily/%d_%s.pkl" % (D, y, adj), "rb"))


ETF = re.compile(r"\b(ETF|ETN|ETV|ISHARES|PROSHARES|DIREXION|SPDR|VANGUARD|WISDOMTREE|INVESCO (?!LTD)|POWERSHARES|GRANITESHARES|VANECK|GLOBAL X|ULTRAPRO|FUND|INDEX|"
                 r"VELOCITYSHARES|PROSHS|SELECT SECTOR|FIRST TRUST EXCH|ARK |ROUNDHILL|YIELDMAX|TIDAL|DEFIANCE|2X|3X|LEVERAGED|TRUST UNITS|BITCOIN TR|GOLD TR|SILVER TR)\b", re.I)


def stage_table(years):
    """Per year: rows known before the open of each stock-day, in that day's own (raw) prices."""
    sec = json.load(open(D + "/ftd_symbols.json")); os.makedirs(D + "/table", exist_ok=True); prev = None
    for y in years:
        raw, adj = load_daily(y, "raw"), load_daily(y, "split")
        if prev is None and y > 2016: prev = (load_daily(y - 1, "raw"), load_daily(y - 1, "split"))
        rows = []; seen = {}; dup = 0
        for s, R in raw.items():
            S = adj.get(s)
            if not S or len(S) != len(R): continue
            key = (R[-1][0], R[-1][1:6], len(R))
            if key in seen and R[-1][5] > 0: dup += 1; continue                 # the same company under its old and new ticker
            seen[key] = s
            n0 = 0
            if prev and s in prev[0] and s in prev[1] and len(prev[0][s]) == len(prev[1][s]):
                a = prev[1][s][-1][4] / max(S[0][1], 1e-9)
                if 0.2 < a < 5: R = prev[0][s][-25:] + R; S = prev[1][s][-25:] + S; n0 = len(R) - len(raw[s])
            r = np.array([x[1:6] for x in R], float); a = np.array([x[1:6] for x in S], float)
            f = a[:, 3] / np.maximum(r[:, 3], 1e-12)                            # split-adjusted price = raw price x f
            pc = np.concatenate([[np.nan], a[:-1, 3]]); tr = np.maximum(a[:, 1], pc) - np.minimum(a[:, 2], pc)
            etf = bool(ETF.search(sec.get(s, ["", "", 0, ""])[3]))
            for i in range(max(n0, 1), len(R)):
                w = slice(max(0, i - 14), i); k = i - max(0, i - 14)
                rows.append((R[i][0], s, r[i, 0], r[i, 1], r[i, 2], r[i, 3], r[i, 4], r[i - 1, 3], a[i - 1, 3] / f[i], a[i, 0] / a[i - 1, 3],
                             a[w, 4].mean() * f[i], (tr[w].mean() if k >= 14 and np.isfinite(tr[w]).all() else np.nan) / f[i], (r[w, 4] * r[w, 3]).mean(), k, etf, f[i]))
        T = np.array(rows, dtype=[("d", "U10"), ("s", "U5"), ("o", "f8"), ("h", "f8"), ("l", "f8"), ("c", "f8"), ("v", "f8"), ("rawpc", "f8"), ("pc", "f8"), ("gap", "f8"),
                                  ("av14", "f8"), ("atr", "f8"), ("dv14", "f8"), ("n", "i2"), ("etf", "?"), ("f", "f8")])
        T.sort(order=["d", "s"]); np.save("%s/table/%d.npy" % (D, y), T); print("table", y, len(T), "rows,", len(raw), "symbols,", dup, "renamed duplicates dropped", flush=True)
        prev = (raw, adj)


def by_day(T):
    d, i = np.unique(T["d"], return_index=True); return {str(a): T[b:c] for a, b, c in zip(d, i, list(i[1:]) + [len(T)])}


def save_days(job, days, folder):
    os.makedirs("%s/%s" % (D, folder), exist_ok=True); todo = [d for d in days if not os.path.exists("%s/%s/%s.pkl" % (D, folder, d))]
    def one(d):
        x = job(d); p = "%s/%s/%s.pkl" % (D, folder, d); pickle.dump(x, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); return len(x)
    with ThreadPoolExecutor(8) as P:
        n = 0
        for i, k in enumerate(P.map(one, todo)):
            n += k
            if i % 250 == 0: print(folder, i, "of", len(todo), todo[i], n, flush=True)
    print(folder, "DONE", len(todo), "days", n, "stock-days", flush=True)


def stage_gappers(years):
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); T = T[(T["rawpc"] >= 1) & (T["rawpc"] < 20) & (T["h"] >= 1.3 * T["pc"]) & (T["v"] >= 5e5) & ~T["etf"]]; B = by_day(T)
        def job(d):
            m = {s: r for s, r in zip(B[d]["s"].tolist(), B[d])}
            return {s: dict(row=m[s], bars=grid(b, 4, 720)) for s, b in bars(sorted(m), "1Min", utc(d, 4, 0), utc(d, 15, 59), asof="%d-07-01" % y).items()}
        save_days(job, sorted(B), "gap")


def liquid(T, loose=False):
    k = (0.8, 0.7, 0.8) if loose else (1, 1, 1)
    return T[(T["pc"] > 5 * k[0]) & (T["av14"] >= 1e6 * k[1]) & (T["atr"] > 0.5 * k[2]) & ~T["etf"]]


def stage_first5(years):
    for y in years:
        B = by_day(liquid(np.load("%s/table/%d.npy" % (D, y)), True))
        def job(d):
            ss = sorted(B[d]["s"].tolist()); out = {}
            for i in range(0, len(ss), 900):
                for s, b in bars(ss[i:i + 900], "5Min", utc(d, 9, 30), utc(d, 9, 34), asof="%d-07-01" % y).items(): out[s] = (b[0]["o"], b[0]["h"], b[0]["l"], b[0]["c"], b[0]["v"])
            return out
        save_days(job, sorted(B), "first5")


def spy_gap():
    z = np.load(D + "/idx/SPY.npz"); o = z["bars"][:, 0, 0]; c = [z["bars"][i][cal.close_minute(str(d)) - 1, 3] for i, d in enumerate(z["days"])]
    return {str(d): float(o[i] / c[i - 1] - 1) for i, d in enumerate(z["days"]) if i}


def choose(years):
    """What S2 and S5 could trade each day, from data known at 9:35. {day: (S2 ranked by relative volume, S5 sorted by gap)}"""
    out = {}; hist = collections.defaultdict(list); sg = spy_gap()
    for y in years:
        T = np.load("%s/table/%d.npy" % (D, y)); B = by_day(T)
        for d in sorted(B):
            if d not in sg: continue
            t = B[d]; U = t[(t["n"] >= 14) & np.isfinite(t["atr"])]; f5 = pickle.load(open("%s/first5/%s.pkl" % (D, d), "rb")); fac = dict(zip(t["s"].tolist(), t["f"].tolist())); a = []
            for r in liquid(U):
                s = str(r["s"]); b = f5.get(s); h = [v * r["f"] for v in hist[s][-14:]]
                if b and len(h) >= 10 and b[4] >= np.mean(h) > 0: a.append(dict(s=s, rel=float(b[4] / np.mean(h)), o=b[0], h=b[1], l=b[2], c=b[3], atr=float(r["atr"])))
            a.sort(key=lambda p: -p["rel"])
            big = U[(U["pc"] > 10) & ~U["etf"]]; big = big[np.argsort(-big["dv14"])][:500]
            g = [dict(s=str(r["s"]), net=float(r["gap"] - 1 - sg[d]), atr=float(r["atr"])) for r in big if abs(r["gap"] - 1 - sg[d]) >= 0.02]; g.sort(key=lambda p: p["net"])
            out[d] = (a[:20], g[:10] + [p for p in g[10:] if p in g[-10:]])
            for s, b in f5.items():
                if s in fac: hist[s].append(b[4] / fac[s])                       # volume in split-adjusted shares
    return out


def stage_picks(years):
    C = choose(years); pickle.dump(C, open(D + "/choices.pkl", "wb")); print("choices", len(C), "days", flush=True)
    def job(d):
        ss = sorted({p["s"] for x in C[d] for p in x}); return {s: grid(b, 9.5, 390) for s, b in bars(ss, "1Min", utc(d, 9, 30), utc(d, 15, 59), asof="%s-07-01" % d[:4]).items()} if ss else {}
    save_days(job, sorted(C), "picks")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("stage"); ap.add_argument("--years", default="2016-2024"); a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-")); globals()["stage_" + a.stage](range(y0, y1 + 1))
