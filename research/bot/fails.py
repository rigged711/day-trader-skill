"""Shares sold but not delivered on time, from the SEC's fails-to-deliver files: the best free sign that a stock is heavily shorted and hard to borrow. Each number counts only from the day its file came out.

  python3 fails.py build      reads ftd/*.zip -> sec/fails.pkl = {ticker: [(day the file came out, last day with fails, shares failed on it, most on one day, days with fails)]}"""
import collections, datetime, glob, os, pickle, re, sys, tempfile, zipfile
import numpy as np
import lab

D = lab.DATA; PAGE = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"


def came_out(name, made):
    """The first day a half-month file can be used. The SEC posts the first half of a month at the month's end and the second half around the 15th of the next one. The time stamp inside the file counts when it is later (since 2023 it is
    the day the file was made, not posted), and a day or two is added."""
    m = re.search(r"(\d{4})(\d\d)([ab])", name); y, k = int(m[1]) + int(m[2]) // 12, int(m[2]) % 12 + 1; return max(datetime.date(y, k, 2 if m[3] == "a" else 17), made + datetime.timedelta(days=1))


def one_file(p):
    """(day it came out, {ticker: (last day, shares failed on the last day, most on one day, days with fails)}) of one half-month file."""
    with zipfile.ZipFile(p) as z: n = z.namelist()[0]; out = came_out(os.path.basename(p), datetime.date(*z.getinfo(n).date_time[:3])); t = z.read(n).decode("latin1")
    R = collections.defaultdict(list)
    for f in (ln.split("|") for ln in t.splitlines()[1:]):
        if len(f) >= 6 and f[0].isdigit() and f[3].isdigit(): R[f[2].strip()].append((f[0], int(f[3])))
    return out.isoformat(), {s: (max(r)[0], max(r)[1], max(q for _, q in r), len(r)) for s, r in R.items()}


def build():
    from multiprocessing import Pool
    F = collections.defaultdict(list); fs = sorted(glob.glob(D + "/ftd/*.zip"))
    with Pool(2) as P:
        for out, R in P.imap(one_file, fs, chunksize=4):
            for s, r in R.items(): F[s].append((out,) + r)
    for v in F.values(): v.sort()
    pickle.dump(dict(F), open(D + "/sec/fails.pkl", "wb")); print("fails DONE", len(fs), "files,", len(F), "tickers")


def recent(d, days=62):
    """{ticker: rows} from the SEC's newest files, for a new day: those due in the two months before it. A file that counts reaches back 30 days at most, so older ones can't matter."""
    import shares as SH
    last = datetime.date.fromisoformat(d); F = collections.defaultdict(list); L = []
    for u in sorted(set(re.findall(r'href="([^"]*cnsfails\d{6}[ab][^"]*\.zip)"', (SH.web(PAGE) or b"").decode("utf-8", "replace")))):
        due = came_out(os.path.basename(u), datetime.date.min)
        if last - datetime.timedelta(days=days) <= due < last: L.append(u if u.startswith("http") else "https://www.sec.gov" + u)
    if len(L) < 2: raise RuntimeError("the SEC's list of failed deliveries looks wrong: %d files for the two months before %s" % (len(L), d))
    with tempfile.TemporaryDirectory() as t:
        for u in L:
            p = os.path.join(t, os.path.basename(u))
            with open(p, "wb") as f: f.write(SH.web(u) or b"")
            out, R = one_file(p)
            for s, r in R.items(): F[s].append((out,) + r)
    for v in F.values(): v.sort()
    return dict(F)


def known(rows, d, shares, usual):
    """(shares failed on the last day of the newest file, most on one day in it: both over the shares outstanding; the most over the usual daily volume; days with fails), as public on the morning of day d. Zeros when the
    newest file (at most 30 days old) has no fails for the stock; blanks when nothing is known."""
    past = [r for r in rows or [] if r[0] < d]
    if not past or (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(past[-1][0])).days > 30: return (0.0, 0.0, 0.0, 0.0)
    _, _, last, most, n = past[-1]; return (last / shares if shares > 0 else np.nan, most / shares if shares > 0 else np.nan, most / usual if usual > 0 else np.nan, float(n))


if __name__ == "__main__": globals()[sys.argv[1]]()
