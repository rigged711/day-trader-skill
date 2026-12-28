"""Makes a stand-alone copy of the dashboard with recorded demo data, for looking at it without the bot: python3 demo_page.py FOLDER
The recordings come from the real engine on made-up prices, with the pause and kill switch on and off. Every screen says DEMO DATA."""
import json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D, demo, serve                                        # noqa: E402

SHIM = """// Answers the page's requests from demo.json, a recording of the paper engine on made-up prices.
const real = window.fetch.bind(window), rec = real('demo.json').then((r) => r.json());
const on = { PAUSE: false, KILL: false };
const file = { pause: ['PAUSE', true], resume: ['PAUSE', false], kill: ['KILL', true], unkill: ['KILL', false] };
let killed = false;                                        // once the trade is closed it stays closed
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });
window.fetch = async (url, opt) => {
  const u = new URL(url, location.href), act = file[u.pathname.slice(1)];
  if (opt?.method === 'POST' && act) { on[act[0]] = act[1]; if (on.KILL) killed = true; return reply({ ok: true }); }
  const all = await rec, at = u.pathname.indexOf('/api/'), key = at < 0 ? '' : u.pathname.slice(at + 5);
  if (at < 0) return real(url, opt);
  const set = all[killed ? 'after' : 'before'];
  if (key === 'state') { const now = Date.now() / 1000, k = (on.PAUSE ? 'P' : '') + (on.KILL ? 'K' : ''); return reply({ ...set.state, status: set.status[k], now, beat: now - 2 }); }
  const body = set[key + (u.searchParams.get('tf') ?? u.searchParams.get('range') ?? '')];
  return body ? reply(body) : reply({ error: 'Not in the demo.' }, 404);
};
"""


def record(d):
    cfg = d.cfg; book = cfg["books"][0]["name"]; s = D.state(d.dir, cfg, source="demo"); s["controls"] = dict(allowed=True, port=8751); s["books"] = s["books"][:1]; s["history"] = s["history"][:120]; out = dict(state=s, status={})
    for flags in ("", "P", "K", "PK"):
        for f, k in (("PAUSE", "P"), ("KILL", "K")):
            p = os.path.join(d.dir, f)
            if k in flags: open(p, "w").close()
            elif os.path.exists(p): os.remove(p)
        out["status"][flags] = D.state(d.dir, cfg, source="demo")["status"]
    for f in ("PAUSE", "KILL"):
        if os.path.exists(os.path.join(d.dir, f)): os.remove(os.path.join(d.dir, f))
    for r in D.RANGES: out["equity" + r] = D.equity(d.dir, cfg, book, r)
    for sym in s["symbols"]:
        out["stock/" + sym] = D.stock(d, sym)
        for tf in (*D.TF, "1D"): out["chart/" + sym + tf] = D.chart(d.dir, cfg, d, sym, tf, book)
    return out


def main(folder):
    shutil.copytree(serve.DIST, folder, dirs_exist_ok=True); d = demo.Demo(D.paper.load_config()); before = record(d)
    open(os.path.join(d.dir, "KILL"), "w").close(); d.advance(); os.remove(os.path.join(d.dir, "KILL")); after = record(d); d.close()
    r = lambda x: round(x, 4) if isinstance(x, float) else {k: r(v) for k, v in x.items()} if isinstance(x, dict) else [r(v) for v in x] if isinstance(x, list) else x
    with open(os.path.join(folder, "demo.json"), "w") as f: json.dump(r(dict(before=before, after=after)), f, separators=(",", ":"))
    with open(os.path.join(folder, "demo.js"), "w") as f: f.write(SHIM)
    p = os.path.join(folder, "index.html"); h = open(p).read()
    h = h.replace("<title>Breakwater</title>", '<title>Breakwater demo</title>\n    <meta name="claude:search" content="A clickable demo of Breakwater, a mobile dashboard for a paper trading bot. Three dark navy screens show the account curve, a candlestick chart with the bot\'s buys and sells, and pause and kill switch controls. All prices and trades are made up and labeled DEMO DATA.">')
    h = re.sub(r"(<script type=\"module\")", r'<script src="./demo.js"></script>\n    \1', h, count=1); open(p, "w").write(h); print("wrote", folder, "%.0f KB of recordings" % (os.path.getsize(os.path.join(folder, "demo.json")) / 1e3))


if __name__ == "__main__": main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
