import os, json, time, importlib.util
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("scan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "trader-scanner", "scan.py"))
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
B = os.path.dirname(os.path.abspath(__file__)); OUT = B + "/small"; os.makedirs(OUT, exist_ok=True)
d = json.load(open(B + "/daily.json"))
sel = []
for s, x in d.items():
    c = [v for v in x["c"] if v]
    if len(c) < 40: continue
    p = c[-1]; dv = p * (x["meta"]["rv"] or 0)
    r = [abs(c[i] / c[i - 1] - 1) for i in range(1, len(c))]
    big = sum(v >= 0.10 for v in r)
    if 1 <= p <= 20 and dv >= 5e5 and big >= 1:   # small, tradeable, actually moves
        sel.append(s)
print("small caps selected", len(sel), flush=True)
def get(s):
    f = OUT + "/%s.json" % s
    if os.path.exists(f): return 1
    for i in range(3):
        try:
            doc = json.loads(scan.yahoo_get(scan.chart_path(s, "60d", "5m") + "&includePrePost=true"))
            ser = scan.series_from_result(doc["chart"]["result"][0])
            json.dump({k: ser[k] for k in "tcohlv"}, open(f, "w")); return 1
        except Exception:
            time.sleep(2 + 3 * i)
    return 0
ok = 0; t0 = time.time()
with ThreadPoolExecutor(4) as ex:
    for i, r in enumerate(ex.map(get, sel)):
        ok += r
        if i % 250 == 0: print(" 5m", i, ok, round(time.time() - t0), flush=True)
print("small done", ok, "of", len(sel), flush=True)
