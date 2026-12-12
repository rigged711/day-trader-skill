"""SEC filing history (form + filing date) for every screener-pick stock: catalysts and dilution."""
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__))
BT = _os.path.join(HERE, "..", "backtest")
_os.chdir(BT); _sys.path.insert(0, BT)  # shares the data and helpers in research/backtest
import json, os, time, urllib.request
UA = {"User-Agent": "day-trader-skill backtest research admin@example.org"}
T = json.load(open("sec/tickers.json"))
cik = {v["ticker"]: v["cik_str"] for v in T.values()}
syms = sorted({p["sym"] for p in json.load(open("screener_picks.json"))})
def get(u):
    for a in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))
        except Exception as e: time.sleep(1 + 2 * a)
miss = 0
for s in syms:
    f = "subs/%s.json" % s
    if os.path.exists(f) or s not in cik: miss += s not in cik; continue
    d = get("https://data.sec.gov/submissions/CIK%010d.json" % cik[s])
    if not d: continue
    r = d["filings"]["recent"]; forms, dates = list(r["form"]), list(r["filingDate"])
    for extra in d["filings"].get("files", []):   # older pages
        e = get("https://data.sec.gov/submissions/" + extra["name"])
        if e: forms += e["form"]; dates += e["filingDate"]
        time.sleep(0.12)
    json.dump({"form": forms, "date": dates, "sic": d.get("sic"), "acc": list(r["acceptanceDateTime"])}, open(f, "w"))
    time.sleep(0.12)
print("done; no CIK:", miss, "fetched:", len(os.listdir("subs")))
