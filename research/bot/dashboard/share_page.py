"""Makes a read-only copy of the small-cap account that needs no server, for a phone: python3 share_page.py FOLDER [books folder] [books of the final test, from replay.py --books]
In place of the last folder, copy/accounts.json of an earlier copy also works. Then only what's new is made, to add to that copy: its final test and its older charts stay listed.
It holds the trades as they were at that moment and says so on the page. It doesn't update by itself. The final test shows up as a second account, marked as a practice run."""
import datetime, json, os, re, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D, serve                                              # noqa: E402
import paper_small as PS                                             # noqa: E402

PAPER, TEST = "Paper account", "Final test 2025-26"
SHIM = """// Answers the page's requests from copy/*.json, saved from the account's own books.
const real = window.fetch.bind(window), got = {};
const load = (f) => (got[f] ??= real('copy/' + f + '.json').then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).catch((e) => { delete got[f]; throw e; }));
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });
window.fetch = async (url, opt) => {
  const u = new URL(url, location.href), at = u.pathname.indexOf('/api/'), q = u.searchParams;
  if (at < 0) return real(url, opt);
  if (opt?.method === 'POST') return reply({ error: 'This copy is read-only.' }, 403);
  const all = await load('accounts'), a = all[q.get('book')] ?? Object.values(all)[0], [what, sym] = u.pathname.slice(at + 5).split('/');
  if (what === 'state') return reply({ ...a.state, now: Date.now() / 1000 });
  if (what === 'equity') return reply(a.equity[q.get('range') ?? '1D']);
  const day = a.days[(q.get('trade') ?? '').replace(/-(in|out)$/, '')] ?? a.days[sym];
  if (!day) return reply({ error: 'Not in this copy.' }, 404);
  const x = await load(day);
  return reply(what === 'stock' ? x.stock : x.chart[q.get('tf') ?? '5m']);
};
"""


def record(d, cfg, name, books, now=None):
    """(what the page can ask about one account, {file: the candles of one stock on one day})."""
    now = now or time.time(); s = D.state(d, cfg, now=now); t = datetime.datetime.fromtimestamp(now, D.F.ET); day = t.strftime("%b ") + str(t.day); mkt = D.SavedDays(d); s.update(book=name, books=[dict(name=b, symbol="") for b in books])
    if name == TEST: s["status"].update(code="done", label="Past test", reason="The one final test of the rule, on days it had never seen: past prices, pretend money, after costs. Not the paper account.", stale=None); s["beat"] = None
    else: s["status"].update(label=day + " copy", reason="This is a copy of the paper account from %s, %d:%02d %s New York time. It doesn't update by itself." % (day, t.hour % 12 or 12, t.minute, "PM" if t.hour >= 12 else "AM"), stale=None); s["beat"] = s["beat"] and min(s["beat"], now)
    s["controls"] = dict(allowed=False, port=0); days, files = {}, {}
    for t in s["closed"]:                                            # newest first, so a stock without a trade named opens on its last day
        k = t["day"] + "-" + t["symbol"]
        if k not in files:
            try: files[k] = dict(stock=D.small_stock(d, mkt, t["symbol"], t["id"]), chart={tf: D.small_chart(d, mkt, t["symbol"], tf, t["id"]) for tf in D.TF})
            except LookupError: continue                             # that day's candles aren't saved: the page says so
        days[t["id"]] = k; days.setdefault(t["symbol"], k)
    return dict(state=s, equity={r: D.equity(d, cfg, PS.BOOK, r) for r in D.RANGES}, days=days), files


def short(x):
    if isinstance(x, float): return round(x, 4)
    return {k: short(v) for k, v in x.items()} if isinstance(x, dict) else [short(v) for v in x] if isinstance(x, (list, tuple)) else x


def main(folder, books=None, test=None):
    full = lambda d: os.path.abspath(os.path.expanduser(d)); cfg = PS.load_config(); old = json.load(open(full(test))) if test and test.endswith(".json") else {}; L = [(PAPER, full(books or PS.BOOKS))] + ([(TEST, full(test))] if test and not old else []); accounts, size = {}, 0
    for n, d in L: assert D.has_data(d), "no account in " + d
    shutil.copytree(serve.DIST, folder, dirs_exist_ok=True); shutil.rmtree(os.path.join(folder, "copy"), ignore_errors=True); os.makedirs(os.path.join(folder, "copy"))
    def save(name, x):
        with open(os.path.join(folder, "copy", name + ".json"), "w") as f: json.dump(short(x), f, separators=(",", ":"), allow_nan=False)
        return os.path.getsize(os.path.join(folder, "copy", name + ".json"))
    for n, d in L:
        accounts[n], files = record(d, cfg, n, [PAPER] + [TEST] * bool(test))
        for k, x in files.items(): size += save(k, x)
    if old: accounts[PAPER]["days"] = {**old[PAPER]["days"], **accounts[PAPER]["days"]}; accounts[TEST] = old[TEST]
    size += save("accounts", accounts)
    with open(os.path.join(folder, "copy.js"), "w") as f: f.write(SHIM)
    p = os.path.join(folder, "index.html"); h = open(p).read(); h = h.replace("<title>Breakwater</title>", "<title>Breakwater paper account</title>"); h = re.sub(r"(<script type=\"module\")", r'<script src="./copy.js"></script>\n    \1', h, count=1); open(p, "w").write(h)
    print("wrote %s: %s, %.1f MB in %d files" % (folder, ", ".join("%s with %d trades" % (n, a["state"]["stats"]["trades"]) for n, a in accounts.items()), size / 1e6, len(os.listdir(os.path.join(folder, "copy")))))


if __name__ == "__main__": main(*sys.argv[1:]) if len(sys.argv) in (2, 3, 4) else sys.exit(__doc__)
