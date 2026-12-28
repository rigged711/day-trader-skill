"""What a company had filed with the SEC by a given minute: deals to sell new shares, listing warnings, fresh reports, what kind of company it is. Public data, read only.
Why it matters: a company with a prospectus ready to sell shares can sell them into a spike, and that is one of the main reasons these spikes fade.

  python3 filings.py fetch [last year]      every company behind a big gainer up to that year, 2024 if left out (needs shares.py match) -> sec/filings.pkl = {company number: dict(sic, place, first, T: times accepted (UTC), K: kind)}"""
import datetime, json, os, pickle, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np
import lab, shares as SH

D = lab.DATA; ET = ZoneInfo("America/New_York"); UTC = datetime.timezone.utc
KINDS = dict(offer=("424B1", "424B2", "424B4", "424B5"), resale=("424B3",), register=("S-1", "S-1/A", "S-3", "S-3/A", "F-1", "F-1/A", "F-3", "F-3/A", "S-3ASR", "F-3ASR"), effect=("EFFECT",), report=("8-K", "6-K"), late=("NT 10-K", "NT 10-Q", "NT 20-F"), foreign=("20-F", "20-F/A"))
KIND = {f: i for i, fs in enumerate(KINDS.values()) for f in fs}; WARNING = len(KINDS)                    # WARNING: an 8-K with item 3.01, a notice that the listing is at risk
NAMES = ("offers30", "offers365", "resale365", "since_offer", "since_register", "effect90", "reports7", "late365", "warnings365", "foreign", "china", "biotech", "blank_check", "years_public", "fresh_reports", "since_report")
_lock = threading.Lock(); _next = [0.0]


def company(cik, back="2014-06-30"):
    """One company's filings that matter, oldest first."""
    def web(u):
        with _lock: t = max(time.time(), _next[0]); _next[0] = t + 0.13                                   # the SEC allows 10 a second
        time.sleep(max(0, t - time.time())); return SH.web(u)
    b = web("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if not b: return None
    j = json.loads(b); parts = [j["filings"]["recent"]] + [json.loads(web("https://data.sec.gov/submissions/" + f["name"])) for f in j["filings"]["files"] if f["filingTo"] >= back and f["filingCount"]]; rows = []; first = min([f["filingFrom"] for f in j["filings"]["files"]] + [p["filingDate"][-1] for p in parts if p["filingDate"]], default=None)
    for p in parts:
        for form, at, items in zip(p["form"], p["acceptanceDateTime"], p["items"]):
            k = KIND.get(form); t = int(datetime.datetime.fromisoformat(at[:19] + "+00:00").timestamp())
            if k is not None: rows.append((t, k))
            if form == "8-K" and "3.01" in (items or ""): rows.append((t, WARNING))
    rows.sort(); a = (j.get("addresses") or {}).get("business") or {}
    return dict(sic=int(j["sic"] or 0), place=str(a.get("stateOrCountry") or ""), first=first, T=np.array([r[0] for r in rows], np.int64), K=np.array([r[1] for r in rows], np.int8))


def minute(d, m):
    """UTC seconds of minute m (from 4:00 ET) of day d."""
    return int((datetime.datetime.combine(datetime.date.fromisoformat(d), datetime.time(0, 0), ET) + datetime.timedelta(minutes=240 + m)).timestamp())


def known(c, d, last_close, T=720):
    """[fact, minute] for one stock on day d, from filings accepted before each minute (4:00 ET onward). last_close: the UTC second the session before ended."""
    out = np.full((len(NAMES), T), np.nan, np.float32)
    if c is None: return out
    t0 = minute(d, 0); day = 86400; old = c["T"] < t0; ks = list(KINDS); at = lambda k: c["T"][old & (c["K"] == (WARNING if k == "warning" else ks.index(k)))]; within = lambda k, n: float((at(k) >= t0 - n * day).sum()); since = lambda k: (t0 - at(k)[-1]) / day if len(at(k)) else np.nan
    f = dict(offers30=within("offer", 30), offers365=within("offer", 365), resale365=within("resale", 365), since_offer=since("offer"), since_register=since("register"), effect90=within("effect", 90), late365=within("late", 365), warnings365=within("warning", 365),
             reports7=float(((at("report") >= t0 - 7 * day) & (at("report") < last_close)).sum()), foreign=float(len(at("foreign")) > 0), china=float(c["place"] in ("F4", "K3")), biotech=float(2833 <= c["sic"] <= 2836 or c["sic"] == 8731), blank_check=float(c["sic"] == 6770),
             years_public=(datetime.date.fromisoformat(d) - datetime.date.fromisoformat(c["first"])).days / 365.25 if c["first"] and c["first"] < d else np.nan)
    for i, n in enumerate(NAMES):
        if n in f: out[i] = f[n]
    new = c["T"][(c["K"] == ks.index("report")) & (c["T"] >= last_close) & (c["T"] < t0 + T * 60)]; out[NAMES.index("fresh_reports")] = 0
    for t in new: m = max(0, (int(t) - t0) // 60 + 1); out[NAMES.index("fresh_reports"), m:] += 1; out[NAMES.index("since_report"), m:] = np.arange(m, T) - (int(t) - t0) / 60      # seen from the minute after it was accepted
    return out


def fetch(last=2024):
    import data_fetch as F
    who = pickle.load(open(D + "/sec/cik.pkl", "rb")); need = set()
    for y in range(2016, int(last) + 1):
        T = np.load("%s/table/%d.npy" % (D, y)); S = set(T[F.mover_mask(T)]["s"].tolist()) | {k[10:] for k in F.early_keys(y)}; need |= {who.get((s, str(y))) or who.get((s, str(y - 1))) for s in S}
    p = D + "/sec/filings.pkl"; out = pickle.load(open(p, "rb")) if os.path.exists(p) else {}; todo = sorted(c for c in need if c and c not in out); t = time.time()
    with ThreadPoolExecutor(6) as P:
        for i, (c, x) in enumerate(zip(todo, P.map(company, todo))):
            out[c] = x
            if i % 500 == 0: print(i, "of", len(todo), round(time.time() - t), "s", flush=True)
    pickle.dump(out, open(p + ".tmp", "wb")); os.replace(p + ".tmp", p); print("filings DONE", len(out), "companies,", sum(x is None for x in out.values()), "not found")


if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
