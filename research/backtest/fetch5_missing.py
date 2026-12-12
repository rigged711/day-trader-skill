import os, json, time, importlib.util
spec = importlib.util.spec_from_file_location("scan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "trader-scanner", "scan.py"))
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
P = json.load(open("screener_picks.json"))
need = sorted({r["sym"] for r in P if r["d"] >= "2026-09-21" and not (os.path.exists("small/%s.json" % r["sym"]) or os.path.exists("data/%s.json" % r["sym"]))})
ok = 0
for s in need:
    try:
        doc = json.loads(scan.yahoo_get(scan.chart_path(s, "60d", "5m") + "&includePrePost=true"))
        ser = scan.series_from_result(doc["chart"]["result"][0])
        json.dump({k: ser[k] for k in "tcohlv"}, open("small/%s.json" % s, "w")); ok += 1
    except Exception as e:
        print(s, e)
    time.sleep(0.3)
print("fetched", ok, "of", len(need))
