"""Makes a read-only copy of the small-cap paper account that needs no server, for a phone: python3 share_page.py FOLDER [books folder]
It holds the paper trades as they were at that moment and says so on the page. It doesn't update by itself."""
import datetime, json, os, re, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D, serve                                              # noqa: E402
import paper_small as PS                                             # noqa: E402

SHIM = """// Answers the page's requests from books.json, a copy of the paper account's own books.
const real = window.fetch.bind(window), rec = real('books.json').then((r) => r.json());
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });
window.fetch = async (url, opt) => {
  const u = new URL(url, location.href), at = u.pathname.indexOf('/api/');
  if (opt?.method === 'POST') return reply({ error: 'This copy is read-only.' }, 403);
  if (at < 0) return real(url, opt);
  const key = [u.pathname.slice(at + 5), u.searchParams.get('range') ?? u.searchParams.get('tf') ?? '', u.searchParams.get('trade') ?? ''].join('|'), all = await rec;
  if (u.pathname.endsWith('/state')) return reply({ ...all['state||'], now: Date.now() / 1000 });
  return all[key] ? reply(all[key]) : reply({ error: 'Not in this copy.' }, 404);
};
"""


def record(d, cfg, now=None):
    """Everything the page can ask for, keyed like the page asks for it."""
    now = now or time.time(); s = D.state(d, cfg, now=now); t = datetime.datetime.fromtimestamp(now, D.F.ET); when = t.strftime("%b ") + "%d, %d:%02d %s New York time" % (t.day, t.hour % 12 or 12, t.minute, "PM" if t.hour >= 12 else "AM"); mkt = D.SavedDays(d)
    s["controls"] = dict(allowed=False, port=0); s["status"].update(label="Copy from " + t.strftime("%b ") + str(t.day), reason="This is a copy of the paper account from %s. It doesn't update by itself." % when, stale=None)
    s["beat"] = s["beat"] and min(s["beat"], now); out = {"state||": s}
    for r in D.RANGES: out["equity|%s|" % r] = D.equity(d, cfg, "small", r)
    ids = {}
    for t in s["closed"]: ids.setdefault(t["symbol"], []).append(t["id"])
    for sym in s["symbols"]: ids.setdefault(sym, [])
    for sym, L in ids.items():
        for trade in [""] + L + [i + e for i in L for e in ("-in", "-out")]:
            try:
                out["stock/%s||%s" % (sym, trade)] = D.small_stock(d, mkt, sym, trade or None)
                for tf in D.TF: out["chart/%s|%s|%s" % (sym, tf, trade)] = D.small_chart(d, mkt, sym, tf, trade or None)
            except LookupError: pass                                 # that day's candles aren't saved: the page says so
    return out


def main(folder, books=None):
    d = os.path.abspath(os.path.expanduser(books or PS.BOOKS)); assert D.has_data(d), "no paper account in " + d
    shutil.copytree(serve.DIST, folder, dirs_exist_ok=True); r = lambda x: round(x, 4) if isinstance(x, float) else {k: r(v) for k, v in x.items()} if isinstance(x, dict) else [r(v) for v in x] if isinstance(x, (list, tuple)) else x
    with open(os.path.join(folder, "books.json"), "w") as f: json.dump(r(record(d, PS.load_config())), f, separators=(",", ":"), allow_nan=False)
    with open(os.path.join(folder, "books.js"), "w") as f: f.write(SHIM)
    p = os.path.join(folder, "index.html"); h = open(p).read(); h = h.replace("<title>Breakwater</title>", "<title>Breakwater paper account</title>"); h = re.sub(r"(<script type=\"module\")", r'<script src="./books.js"></script>\n    \1', h, count=1); open(p, "w").write(h)
    print("wrote", folder, "%.0f KB of books" % (os.path.getsize(os.path.join(folder, "books.json")) / 1e3))


if __name__ == "__main__": main(*sys.argv[1:]) if len(sys.argv) in (2, 3) else sys.exit(__doc__)
