"""Which stocks couldn't sensibly be shorted on a day, from public lists and prices. Read only.
 1. Nasdaq's threshold list of the evening before: stocks with many undelivered shares for five days in a row. Brokers rarely have those to lend.
 2. The short-sale restriction (rule 201): after a fall of 10% under the last close, short orders must wait for an uptick for the rest of that day and all of the next.

  python3 regsho.py fetch 2018-2026      -> sec/threshold.pkl = {day: tickers on that evening's list}"""
import os, pickle, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import lab, market_calendar as cal

URL = "https://www.nasdaqtrader.com/dynamic/symdir/regsho/nasdaqth%s.txt"; PATH = lab.DATA + "/sec/threshold.pkl"; PAUSE = 1.0


def read(text):
    """The tickers flagged Y. The last line is only a time stamp."""
    if text.lstrip()[:1] == "<": return None                             # a web page, not the file
    L = [x.split("|") for x in text.splitlines()]; assert L and L[0][0].strip() == "Symbol", "not a threshold list"; return {x[0].strip() for x in L[1:] if len(x) >= 4 and x[3].strip() == "Y"}


def evening(d, tries=6):
    """The list published after the close of day d, or None if Nasdaq has no file for it. Now and then the site answers with a web page instead of the file: that is asked again, more slowly, and never counts as an empty list."""
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL % d.replace("-", ""), headers={"User-Agent": "day-trader-skill research"}), timeout=30) as r: x = read(r.read().decode("latin1"))
            if x is not None: return x
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except OSError: pass
        time.sleep(PAUSE * (1 + 2 * a))
    raise RuntimeError("no answer from nasdaqtrader.com for " + d)


def fetch(years):
    y0, y1 = map(int, years.split("-")); out = pickle.load(open(PATH, "rb")) if os.path.exists(PATH) else {}; days = [d for d in map(str, np.load(lab.DATA + "/idx/SPY.npz")["days"]) if y0 <= int(d[:4]) <= y1 and out.get(d) is None]; t = time.time()
    def job(d): time.sleep(0.5); return evening(d)
    with ThreadPoolExecutor(2) as P:
        for i, (d, x) in enumerate(zip(days, P.map(job, days))):
            out[d] = x
            if i % 250 == 249: pickle.dump(out, open(PATH + ".tmp", "wb")); os.replace(PATH + ".tmp", PATH); print(i + 1, "of", len(days), d, "%.0f s" % (time.time() - t), flush=True)
    pickle.dump(out, open(PATH + ".tmp", "wb")); os.replace(PATH + ".tmp", PATH); no = [d for d, x in out.items() if x is None]; assert len(no) <= 0.03 * len(out), "too many days without a file: %d" % len(no); print("threshold DONE", len(out), "days,", sum(x is None for x in out.values()), "without a file, average %.0f stocks on a list" % np.mean([len(x) for x in out.values() if x is not None]))


def listed(T, d):
    """Tickers on the list that was public on the morning of day d."""
    return T.get(cal.previous_sessions(d, 1)[0]) or set()


def restricted(low, pc, yesterday_low, yesterday_pc, t):
    """Is the short-sale restriction on when minute t starts? low: today's lows a minute from 4:00 ET. Only regular-session prices set it off."""
    a = np.asarray(low)[330:max(t, 330)]; return bool(yesterday_low <= 0.9 * yesterday_pc or (len(a) and np.nanmin(np.append(a, np.inf)) <= 0.9 * pc))


if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
