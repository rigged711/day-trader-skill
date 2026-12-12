"""Alpaca market data (SIP): daily bars for every stock, then 1-minute bars 4:00-16:00 ET for candidate
stock-days: open >= 10% above prior close at $1-20, plus every Momentum screener pick (screen day and next day).
Keys come from a private header file outside the repo (never printed)."""
import json, os, glob, time, urllib.request, urllib.parse, datetime, collections, sys
HDR = {}
for line in open(os.environ["ALPACA_HDR"]):
    k, v = line.strip().split(": ", 1); HDR[k] = v
BASE = "https://data.alpaca.markets/v2/stocks/bars"
def get(params):
    q = BASE + "?" + urllib.parse.urlencode(params)
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=HDR), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(15); continue
            if e.code in (400, 403, 422): print("HTTP", e.code, e.read()[:200], flush=True); return {"bars": {}}
            time.sleep(3 * (a + 1))
        except Exception: time.sleep(3 * (a + 1))
    return {"bars": {}}
def bars(symbols, tf, start, end):
    out = collections.defaultdict(list); tok = None
    while True:
        p = dict(symbols=",".join(symbols), timeframe=tf, start=start, end=end, limit=10000, adjustment="split", feed="sip")
        if tok: p["page_token"] = tok
        d = get(p)
        for s, b in (d.get("bars") or {}).items(): out[s] += b
        tok = d.get("next_page_token")
        if not tok: return out
        time.sleep(0.31)
syms = sorted(os.path.basename(f)[:-5] for f in glob.glob("h1/*.json"))
# 1) daily
if not os.path.exists("alp/daily.json"):
    daily = {}
    for i in range(0, len(syms), 100):
        daily.update(bars(syms[i:i + 100], "1Day", "2023-12-01", "2026-12-11T23:00:00Z")); time.sleep(0.31)
        print("daily", i + 100, len(daily), flush=True)
    json.dump({s: [[b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]] for b in v] for s, v in daily.items()}, open("alp/daily.json", "w"))
daily = json.load(open("alp/daily.json"))
# 2) candidates
cand = collections.defaultdict(set)
for s, R in daily.items():
    for i in range(1, len(R)):
        pc, o = R[i - 1][4], R[i][1]
        if 1 <= pc < 20 and o >= pc * 1.10 and R[i][0] >= "2024-01-01": cand[R[i][0]].add(s)
for p in json.load(open("screener_picks.json")):
    R = daily.get(p["sym"]); 
    if not R: continue
    ds = [r[0] for r in R]
    if p["d"] in ds:
        i = ds.index(p["d"]); cand[p["d"]].add(p["sym"]); cand[ds[i - 1]].add(p["sym"])
print("candidate stock-days:", sum(map(len, cand.values())), "days:", len(cand), flush=True)
# 3) 1-minute bars per day, 4:00 to 16:00 ET (08:00/09:00 to 20:00/21:00 UTC; take a wide window)
for n, d in enumerate(sorted(cand)):
    f = "alp/m1/%s.json" % d
    if os.path.exists(f): continue
    ss = sorted(cand[d]); got = {}
    for i in range(0, len(ss), 50):
        got.update(bars(ss[i:i + 50], "1Min", d + "T08:00:00Z", d + "T21:00:00Z")); time.sleep(0.31)
    json.dump({s: [[b["t"][11:16], b["o"], b["h"], b["l"], b["c"], b["v"]] for b in v] for s, v in got.items()}, open(f, "w"))
    if n % 20 == 0: print("1min day", n, d, len(ss), flush=True)
print("DONE", flush=True)
