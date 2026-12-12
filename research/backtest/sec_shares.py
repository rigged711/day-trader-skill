import json, urllib.request, time, os
UA = {"User-Agent": "day-trader-skill backtest research admin@example.org"}
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
if not os.path.exists("sec/tickers.json"):
    json.dump(get("https://www.sec.gov/files/company_tickers.json"), open("sec/tickers.json", "w"))
for y in (2023, 2024, 2025, 2026):
    for q in (1, 2, 3, 4):
        f = "sec/CY%dQ%dI.json" % (y, q)
        if os.path.exists(f): continue
        try:
            d = get("https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY%dQ%dI.json" % (y, q))
            json.dump(d, open(f, "w")); print(f, len(d["data"]))
        except Exception as e:
            print(f, "ERR", e)
        time.sleep(0.2)
