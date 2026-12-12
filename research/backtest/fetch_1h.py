import os, json, time, importlib.util
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("scan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "trader-scanner", "scan.py"))
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
B = os.path.dirname(os.path.abspath(__file__)); OUT = B + "/h1"; os.makedirs(OUT, exist_ok=True)
d = json.load(open(B + "/daily.json"))
sel = [s for s, x in d.items() if [v for v in x["c"] if v] and [v for v in x["c"] if v][-1] <= 40
       and [v for v in x["c"] if v][-1] * (x["meta"]["rv"] or 0) >= 3e5]
print("stocks", len(sel), flush=True)
def rnd(a): return [None if v is None else round(v, 4) for v in a]
def get(s):
    f = OUT + "/%s.json" % s
    if os.path.exists(f): return 1
    for i in range(3):
        try:
            doc = json.loads(scan.yahoo_get(scan.chart_path(s, "730d", "1h")))
            ser = scan.series_from_result(doc["chart"]["result"][0])
            json.dump({"t": ser["t"], **{k: rnd(ser[k] or []) for k in "ohlc"}, "v": ser["v"]}, open(f, "w")); return 1
        except Exception:
            time.sleep(2 + 3 * i)
    return 0
ok = 0; t0 = time.time()
with ThreadPoolExecutor(4) as ex:
    for i, r in enumerate(ex.map(get, sel)):
        ok += r
        if i % 500 == 0: print(" 1h", i, ok, round(time.time() - t0), flush=True)
print("h1 done", ok, "of", len(sel), flush=True)
