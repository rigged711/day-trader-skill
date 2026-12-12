import os, json, time, importlib.util
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
spec = importlib.util.spec_from_file_location("scan", REPO + "/trader-scanner/scan.py")
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
B = os.path.dirname(os.path.abspath(__file__)); OUT = B + "/data"; os.makedirs(OUT, exist_ok=True)

# 1. universe
texts = {f: scan.http_get(scan.NASDAQ_URL + f, timeout=60) for f in scan.NASDAQ_FILES}
kept, counts, created = scan.build_universe(texts)
syms = [s for s, _ in kept]
print("universe", len(syms), flush=True)

# 2. daily screen: 3mo of 1d bars via spark
p = B + "/daily.json"
if not os.path.exists(p):
    data, failed = scan.fetch_spark(syms, "3mo", "1d", 0.25)
    json.dump({k: {"c": v["c"], "v": v.get("v"), "meta": {"rv": v["meta"].get("regularMarketVolume")}} for k, v in data.items()}, open(p, "w"))
daily = json.load(open(p))
print("daily data", len(daily), flush=True)
liq = []
for s, d in daily.items():
    c = [x for x in d["c"] if x]
    if len(c) < 40: continue
    vols = [x for x in (d.get("v") or []) if x]
    avgv = sum(vols[-20:]) / len(vols[-20:]) if vols else (d["meta"]["rv"] or 0)
    price = c[-1]
    if price >= 5 and price * avgv >= 25e6:
        liq.append((price * avgv, s))
liq.sort(reverse=True)
print("liquid (>=$5, >=$25M/day)", len(liq), flush=True)
json.dump(liq, open(B + "/liquid.json", "w"))

# 3. 60 days of 5m bars each
def get(s):
    f = OUT + "/%s.json" % s
    if os.path.exists(f): return 1
    for i in range(3):
        try:
            doc = json.loads(scan.yahoo_get(scan.chart_path(s, "60d", "5m")))
            r = doc["chart"]["result"][0]
            ser = scan.series_from_result(r)
            json.dump({k: ser[k] for k in "tcohlv"}, open(f, "w"))
            return 1
        except Exception as e:
            time.sleep(2 + 3 * i)
    return 0
t0 = time.time(); ok = 0
with ThreadPoolExecutor(4) as ex:
    for i, r in enumerate(ex.map(get, [s for _, s in liq])):
        ok += r
        if i % 100 == 0: print(" 5m", i, ok, round(time.time() - t0), flush=True)
print("5m done", ok, "of", len(liq))
