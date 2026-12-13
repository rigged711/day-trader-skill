"""Fetch IEX 1-minute bars (the free real-time feed) for the 60%+ gapper days with an A+ setup, 2024-2026,
in the same format as alp/m1 (UTC 'HH:MM', o, h, l, c, v). Split-adjusted like the SIP files."""
import json, os, pickle, time, urllib.request, urllib.parse, collections
H = {}
for line in open(os.environ["ALPACA_HDR"]):
    if ": " in line: k, v = line.strip().split(": ", 1); H[k] = v
T = pickle.load(open("r34.pkl", "rb"))
want = collections.defaultdict(set)
for t in T:
    if t["gap"] >= 1.6 and t["d"] >= "2024": want[t["d"]].add(t["sym"])
def get(p):
    url = "https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(p)
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(15); continue
            print("HTTP", e.code, e.read()[:120]); return {}
        except Exception: time.sleep(3)
    return {}
for i, (d, syms) in enumerate(sorted(want.items())):
    f = "alp/iex/%s.json" % d
    if os.path.exists(f): continue
    out = {}; tok = None
    while True:
        p = dict(symbols=",".join(sorted(syms)), timeframe="1Min", start=d + "T08:00:00Z", end=d + "T21:00:00Z", limit=10000, adjustment="split", feed="iex")
        if tok: p["page_token"] = tok
        r = get(p)
        for s, b in (r.get("bars") or {}).items(): out.setdefault(s, []).extend([[x["t"][11:16], x["o"], x["h"], x["l"], x["c"], x["v"]] for x in b])
        tok = r.get("next_page_token")
        if not tok: break
    json.dump(out, open(f, "w")); time.sleep(0.35)
    if i % 50 == 0: print(i, d, {s: len(b) for s, b in out.items()}, flush=True)
print("done", len(want))
