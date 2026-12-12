"""Unadjusted daily bars (adjustment=raw) for every stock: prices and volumes as they really traded that day.
Used to rebuild the screener and the short's list point-in-time, as the bot sees them live. Writes alp/daily_raw.json."""
import json, os, time, collections
src = open("fetch_alpaca.py").read(); exec(src[:src.index("syms = sorted")])
syms = sorted(json.load(open("alp/daily.json")))
out = {}
for i in range(0, len(syms), 100):
    tok = None
    while True:
        p = dict(symbols=",".join(syms[i:i + 100]), timeframe="1Day", start="2023-12-01", end="2026-12-11T23:00:00Z", limit=10000, adjustment="raw", feed="sip")
        if tok: p["page_token"] = tok
        d = get(p)
        for s, b in (d.get("bars") or {}).items(): out.setdefault(s, []).extend([b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]] for b in b)
        tok = d.get("next_page_token"); time.sleep(0.31)
        if not tok: break
    if i % 1000 == 0: print("raw daily", i, flush=True)
json.dump(out, open("alp/daily_raw.json", "w")); print("DONE", len(out), flush=True)
