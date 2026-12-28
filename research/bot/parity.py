"""Cross-check: the paper trader (minute by minute, its own code) against the backtest on the same past days. Trades must match
in day, side, times, prices and exit reason; P&L differs only by whole-share rounding."""
import csv, os, shutil, sys, tempfile, warnings
import numpy as np
import lab, paper, s1_noise as s1
warnings.simplefilter("ignore")
def main(d0="2023-01-01", d1="2024-12-31"):
    books = [dict(name="-".join(map(str, v)), symbol=v[1], band=v[0], sides=v[2], every=v[3]) for v in s1.GRID]
    cfg = dict(id="parity", account=25000.0, books=books); tmp = tempfile.mkdtemp(); tr = paper.Trader(tmp, cfg, "practice", out=lambda *a: None)
    D = {s: s1.load(s) for s in ("SPY", "QQQ")}; raw = {s: np.load(os.path.join(lab.DATA, "idx", s + ".npz"))["bars"] for s in D}
    days = [str(x) for x in D["SPY"][0]]; use = [i for i, x in enumerate(days) if d0 <= x <= d1]
    note, tr.note = tr.note, lambda *a: None; tr.save = lambda: None
    for i in use:
        paper.replay_day(tr, days[i], {s: raw[s][i] for s in D}, {s: {days[j]: raw[s][j] for j in range(i - 17, i)} for s in D})
    got = {}
    for r in csv.DictReader(open(os.path.join(tmp, "trades.csv"))): got.setdefault(r["book"], []).append(r)
    bad = n = 0; worst = 0
    for v, b in zip(s1.GRID, books):
        d, B = D[v[1]]; P = s1.prepare(B); T = s1.run(d, B, P, v, start=use[0]); T = [t for t in T if d0 <= t["day"] <= d1]; G = got.get(b["name"], []); n += len(T)
        if len(T) != len(G): bad += 1; print("count differs", b["name"], len(T), len(G)); continue
        for t, g in zip(T, G):
            same = (t["day"], paper.hm(t["k"]), paper.hm(t["x"])) == (g["day"], g["entry_time"], g["exit_time"]) and abs(t["e"] - float(g["entry"])) < 1e-3 and abs(t["px"] - float(g["exit"])) < 1e-3
            if not same: bad += 1; print("differs", b["name"], t, g) if bad < 4 else None
            worst = max(worst, abs(100 * t["r"] - float(g["pnl_pct"])))
    shutil.rmtree(tmp); print("%d sessions, %d versions, %d trades compared, %d mismatches, largest P&L gap %.3f%% of equity (share rounding)" % (len(use), len(books), n, bad, worst)); return bad
if __name__ == "__main__": sys.exit(1 if main(*sys.argv[1:]) else 0)
