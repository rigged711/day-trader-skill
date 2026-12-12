"""2022-2023 data for a fresh out-of-sample check: raw and split-adjusted daily bars (Nov 2021 - Dec 2023) for every
stock in alp/daily.json, and SEC share-count frames for 2021-2022. Writes alp/daily_raw_old.json, alp/daily_old.json."""
import json, os, time, urllib.request
src = open("fetch_alpaca.py").read(); exec(src[:src.index("syms = sorted")])
UA = {"User-Agent": "day-trader-skill backtest research admin@example.org"}
for q in ("CY2021Q3I", "CY2021Q4I", "CY2022Q1I", "CY2022Q2I", "CY2022Q3I", "CY2022Q4I"):
    f = "sec/%s.json" % q
    if not os.path.exists(f):
        r = urllib.request.urlopen(urllib.request.Request("https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/%s.json" % q, headers=UA))
        open(f, "wb").write(r.read()); time.sleep(0.5)
print("SEC done", flush=True)
syms = sorted(json.load(open("alp/daily.json")))
for adj, fn in (("raw", "alp/daily_raw_old.json"), ("split", "alp/daily_old.json")):
    if os.path.exists(fn): continue
    out = {}
    for i in range(0, len(syms), 100):
        tok = None
        while True:
            p = dict(symbols=",".join(syms[i:i + 100]), timeframe="1Day", start="2021-11-01", end="2023-12-31T23:00:00Z", limit=10000, adjustment=adj, feed="sip")
            if tok: p["page_token"] = tok
            d = get(p)
            for s, b in (d.get("bars") or {}).items(): out.setdefault(s, []).extend([x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"]] for x in b)
            tok = d.get("next_page_token"); time.sleep(0.31)
            if not tok: break
        if i % 1000 == 0: print(adj, i, flush=True)
    json.dump(out, open(fn, "w")); print("DONE", adj, len(out), flush=True)
