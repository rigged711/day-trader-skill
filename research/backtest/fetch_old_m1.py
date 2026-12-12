"""1-minute bars for the point-in-time stock-days not yet downloaded (pit_old_need.json) into alp/m1o/{day}.json."""
import json, os, time
src = open("fetch_alpaca.py").read(); exec(src[:src.index("syms = sorted")])
need = json.load(open("pit_old_need.json"))
for n, (d, ss) in enumerate(sorted(need.items())):
    f = "alp/m1o/%s.json" % d
    if os.path.exists(f): continue
    got = {}
    for i in range(0, len(ss), 50): got.update(bars(ss[i:i + 50], "1Min", d + "T08:00:00Z", d + "T21:00:00Z")); time.sleep(0.31)
    json.dump({s: [[b["t"][11:16], b["o"], b["h"], b["l"], b["c"], b["v"]] for b in v] for s, v in got.items()}, open(f, "w"))
    if n % 100 == 0: print("day", n, d, flush=True)
print("DONE", flush=True)
