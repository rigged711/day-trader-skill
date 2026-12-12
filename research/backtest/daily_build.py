"""Hourly 730d files -> daily rows: open (9:30 bar open), 10:30 price, 15:30 price, close (last bar close), volume."""
import os, json, glob, datetime, collections, importlib.util, sys

COST = float(os.environ.get("COST", "0.002"))
def eoff(ts):
    d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ts)); y = d.year
    def nsun(m, n):
        x = datetime.datetime(y, m, 1); x += datetime.timedelta(days=(6 - x.weekday()) % 7)
        return x + datetime.timedelta(weeks=n - 1)
    return -4 if nsun(3, 2) + datetime.timedelta(hours=7) <= d < nsun(11, 1) + datetime.timedelta(hours=6) else -5
SLOTS = {(9, 30): 0, (10, 30): 1, (11, 30): 2, (12, 30): 3, (13, 30): 4, (14, 30): 5, (15, 30): 6}

B = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("scan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "trader-scanner", "scan.py"))
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
for s in ("SPY", "QQQ", "IWM"):
    f = B + "/h1/%s.json" % s
    if not os.path.exists(f):
        ser = scan.series_from_result(json.loads(scan.yahoo_get(scan.chart_path(s, "730d", "1h")))["chart"]["result"][0])
        json.dump({k: ser[k] for k in "tohlcv"}, open(f, "w"))
out = {}
for f in glob.glob(B + "/h1/*.json"):
    d = json.load(open(f)); days = collections.OrderedDict()
    for i, ts in enumerate(d["t"]):
        if i >= len(d["c"]) or d["c"][i] is None or d["o"][i] is None: continue
        loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
        k = SLOTS.get((loc.hour, loc.minute))
        if k is not None: days.setdefault(loc.date().isoformat(), {})[k] = (d["o"][i], d["c"][i], d["v"][i] or 0, d["h"][i], d["l"][i])
    rows = []
    for dt, b in days.items():
        if len(b) != 7: continue
        rows.append((dt, b[0][0], b[0][1], b[5][1], b[6][1], sum(x[2] for x in b.values()),
                     max(x[3] for x in b.values()), min(x[4] for x in b.values())))
    out[os.path.basename(f)[:-5]] = rows   # date, open, 10:30, 15:30, close, vol, high, low
json.dump(out, open(B + "/daily3y.json", "w"))
print("stocks", len(out), "SPY days", len(out["SPY"]), out["SPY"][0][0], out["SPY"][-1][0])
