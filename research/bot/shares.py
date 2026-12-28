"""Shares outstanding for small caps, dead companies included, from public SEC data: the number on each report's cover page, matched to tickers by the company name
the ticker had that year (from the fails-to-deliver files). About 3 in 4 tickers can be matched; the rest count as unknown.

  python3 shares.py fetch      SEC tables -> sec/
  python3 shares.py match      -> sec/shares.pkl = {(ticker, year): {date on the report: shares}}, sec/cik.pkl = {(ticker, year): the SEC's company number}
  python3 shares.py paper      -> paper_small_companies.csv: what the test knew about every ticker listed now, so that the paper account knows the same and no more
  python3 shares.py check      does a missing company tell the test something about the future? (after replay.py --final)"""
import collections, glob, json, os, pickle, re, sys, time, urllib.error, urllib.request, zipfile
import lab

COMPANIES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_small_companies.csv"); D = lab.DATA; UA = os.environ.get("SEC_USER_AGENT", "day-trader-skill backtest research admin@example.org")
SAME = {w: b for b, ws in dict(HOLDINGS="HLDGS HLDG HOLDING HLD", INTERNATIONAL="INTL INTERNTL INTERNATL", TECHNOLOGIES="TECH TECHNOLOGY TECHS TECHNOLOGIE", SERVICES="SVCS SVC", GROUP="GRP", MEDICAL="MED", SYSTEMS="SYS SYSTEM",
        LABORATORIES="LABS LAB", PHARMACEUTICALS="PHARMA PHARM PHARMACEUTICAL PHARMACEUTCLS", THERAPEUTICS="THERAPEUTIC THERAPTCS", BIOPHARMACEUTICALS="BIOPHARMA", BIOTECHNOLOGIES="BIOTECH", SOLUTIONS="SOLUTION SOLS", NATIONAL="NATL",
        AMERICAN="AMER", ENERGY="ENERGIES", ENTERTAINMENT="ENTMT", MANUFACTURING="MFG", INDUSTRIES="INDS", MANAGEMENT="MGMT", FINANCIAL="FINL", CAPITAL="CAP", PROPERTIES="PPTYS", RESOURCES="RES", COMMUNICATIONS="COMMUN COMMUNICATION",
        NETWORKS="NETWORK", ELECTRIC="ELEC", SECURITY="SEC", SCIENCES="SCIENCE SCI").items() for w in ws.split()}
DROP = set("INC CORP CORPORATION INCORPORATED CO COMPANY LTD LIMITED PLC LLC LP THE COM COMMON STOCK STK SHS SHARES ORD ORDINARY CL CLASS A B C NEW PAR ADR ADS SPONSORED SPON DE DEL NV MD UT CAYMAN ISRAEL CANADA AG SA S N V AND OF VTG VALUE "
           "REP REPSTG DEPOSITARY MHL BERMUDA CA NY FL SUBORDINATE VOTING VAR UNIT UNITS AMERN DEP".split())
WEAK = set("HOLDINGS GROUP INTERNATIONAL TECHNOLOGIES PHARMACEUTICALS THERAPEUTICS SYSTEMS SERVICES MEDICAL ENERGY RESOURCES SOLUTIONS SCIENCES BIOPHARMACEUTICALS INDUSTRIES CAPITAL NETWORKS GLOBAL ENTERTAINMENT LABORATORIES BIOTECHNOLOGIES".split())


def web(u):
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=120) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except OSError: pass
        time.sleep(2 + 2 * a)
    raise RuntimeError("no answer: " + u)


def fetch(y0=2015, y1=2026):
    os.makedirs(D + "/sec", exist_ok=True)
    for name, u in [("f%dq%d.json" % (y, q), "https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY%dQ%dI.json" % (y, q)) for y in range(y0, y1 + 1) for q in range(1, 5)] + [("names.txt", "https://www.sec.gov/Archives/edgar/cik-lookup-data.txt")]:
        if not os.path.exists(D + "/sec/" + name):
            b = web(u); time.sleep(0.2)
            if b: open(D + "/sec/" + name, "wb").write(b)


def words(s):
    s = re.sub(r"[.'`]", "", re.sub(r"\(.*?(\)|$)", " ", s.upper())); return [SAME.get(w, w) for w in re.sub(r"[^A-Z0-9]+", " ", s).split() if w not in DROP and not re.fullmatch(r"\d{4}|0+1?", w)]


def bones(w): return w[0] + re.sub("[AEIOUY]", "", w[1:])


def alike(a, b, cut=False):
    """Same word, allowing for the SEC list's shortened words (PHARMACEUTCLS) and names cut off at 30 letters."""
    if a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a))) or (cut and len(a) >= 2 and b.startswith(a)): return True
    x, y = bones(a), bones(b); return min(len(x), len(y)) >= 4 and (x.startswith(y) or y.startswith(x))


def score(q, k, cut):
    if not alike(q[0], k[0], cut and len(q) == 1): return 0.0
    wt = lambda w: 0.35 if w in WEAK else 1.0; i = 0; hit = 0.0
    for a, w in enumerate(q):
        for j in range(i, len(k)):
            if alike(w, k[j], cut and a == len(q) - 1): hit += wt(w); i = j + 1; break
    return hit / (sum(map(wt, q)) + (0.3 if cut else 1.0) * max(sum(map(wt, k)) - hit, 0))


def match():
    V = collections.defaultdict(dict); names = collections.defaultdict(set); T = {}; out = {}; who = {}
    for p in glob.glob(D + "/sec/f*.json"):
        for r in json.load(open(p))["data"]: V[r["cik"]][r["end"]] = r["val"]; names[r["cik"]].add(r["entityName"])
    for ln in open(D + "/sec/names.txt", encoding="latin1"):                # every name a company ever filed under
        m = re.match(r"(.*):(\d{10}):", ln)
        if m and int(m.group(2)) in V: names[int(m.group(2))].add(m.group(1))
    for p in sorted(glob.glob(D + "/ftd/*.zip")):                           # the name each ticker had, by year
        with zipfile.ZipFile(p) as z: t = z.read(z.namelist()[0]).decode("latin1")
        for f in (ln.split("|") for ln in t.splitlines()[1:]):
            if len(f) >= 6 and f[0].isdigit(): T[(f[2].strip(), f[0][:4])] = f[4].strip()
    ix = collections.defaultdict(set)
    for cik, ns in names.items():
        for k in map(words, ns):
            if k: ix[k[0][:3]].add((cik, tuple(k)))
    for (s, y), n in T.items():
        q = words(n); best = {}
        if not q or not s.isalpha() or len(s) > 5: continue
        for cik, k in ix.get(q[0][:3], ()): best[cik] = max(best.get(cik, 0), score(q, k, len(n) >= 29))
        top = max(best.values(), default=0); C = [c for c, v in best.items() if v >= max(0.7, top - 0.02)]
        if len(C) > 1: C = [c for c in C if any(abs(int(e[:4]) - int(y)) <= 1 for e in V[c])]          # the one still reporting then
        if len(C) == 1: out[(s, y)] = dict(V[C[0]]); who[(s, y)] = C[0]
    pickle.dump(who, open(D + "/sec/cik.pkl", "wb")); pickle.dump(out, open(D + "/sec/shares.pkl", "wb")); print(len(V), "companies,", len(T), "ticker-years,", len(out), "matched")


def check():
    """How often the test found the company behind a big gainer, whether that depends on the stock still being listed today (then a missing company would be a peek at the future), and what round 4's best version made on both kinds."""
    import numpy as np, data_fetch as F, newday, run_round3 as R
    who = pickle.load(open(D + "/sec/cik.pkl", "rb")); co = lambda s, d: who.get((s, d[:4])) or who.get((s, str(int(d[:4]) - 1))); now = {x["ticker"]: x["cik_str"] for x in json.loads(web("https://www.sec.gov/files/company_tickers.json")).values()}; alive = newday.tickers()
    print("BIG GAINERS WHOSE COMPANY THE TEST FOUND\n%-6s %9s %7s %22s %18s %34s" % ("", "gainers", "found", "still listed today", "gone since", "right one, where it can be checked"))
    for y in range(2016, 2027):
        S = [(s, d) for d in R.sessions(True) if d[:4] == str(y) for s in F.movers(d)]; got = np.array([co(s, d) is not None for s, d in S]); live = np.array([s in alive for s, _ in S]); right = [co(s, d) == now[s] for s, d in S if co(s, d) and s in now]
        print("%-6d %9d %6.0f%% %12.0f%% of %5d %8.0f%% of %5d %18.0f%% of %5d" % (y, len(S), 100 * got.mean(), 100 * got[live].mean(), live.sum(), 100 * got[~live].mean(), (~live).sum(), 100 * np.mean(right), len(right)))
    Q = pickle.load(open(D + "/f1.pkl", "rb"))["R"][("top 2%", "until 11:00", "2R")]
    for name, T in (("ROUND 4'S BEST VERSION, 2018-2024", Q), ("FINAL TEST, 2025-2026", pickle.load(open(D + "/replay_final.pkl", "rb")))):
        print("\n" + name)
        for k, f in (("company found", True), ("company missing", False)): r = np.array([100 * t["r"] for t in T if (co(t["s"], t["day"]) is not None) == f]); print("  %-16s %4d trades, won %3.0f%%, average %+.3f%% of the account, sum %+.1f%%" % (k, len(r), 100 * (r > 0).mean(), r.mean(), r.sum()))


def paper(listed=None, year=2026):
    """The test's link from ticker to company for every ticker that is still listed, with an empty line where it had a name but found no company."""
    import newday
    who = pickle.load(open(D + "/sec/cik.pkl", "rb")); named = set(); listed = listed if listed is not None else newday.tickers()
    for p in sorted(glob.glob(D + "/ftd/*.zip")):
        if any(str(y) in os.path.basename(p) for y in (year - 1, year)):
            with zipfile.ZipFile(p) as z: named |= {ln.split("|")[2].strip() for ln in z.read(z.namelist()[0]).decode("latin1").splitlines()[1:] if ln.count("|") >= 5}
    rows = [(s, who.get((s, str(year))) or who.get((s, str(year - 1))) or "") for s in sorted(named) if s in listed and not listed[s]]
    open(COMPANIES, "w").write("ticker,company\n" + "".join("%s,%s\n" % r for r in rows)); print("%d tickers, %d of them with a company" % (len(rows), sum(r[1] != "" for r in rows)))


if __name__ == "__main__": globals()[sys.argv[1]]()
