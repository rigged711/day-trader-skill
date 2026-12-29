"""Breakwater: a dashboard for the paper bot. Pretend money only; there is no order code here and no broker login.

  python3 serve.py                open http://127.0.0.1:8750 on this computer: the small-cap accounts, or the index account if only that one has run
  python3 serve.py --index        the index account (paper.py)
  python3 serve.py --demo         made-up sample data, always labeled DEMO DATA
  python3 serve.py --lan          also show the page (read only) to phones on your Wi-Fi

Two separate servers run:
  port 8750  the page and a read-only API (GET only). It holds the data keys; they are never sent to the browser.
  port 8751  pause, resume and the kill switch. It always listens on this computer only, even with --lan."""
import argparse, ipaddress, json, os, re, socket, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import data as D                                                     # noqa: E402
import demo as M                                                     # noqa: E402

KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2"}       # not from the system: Windows often gets .js wrong
DIST = os.path.join(HERE, "web", "dist"); PORT, CONTROL_PORT = 8750, 8751
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' http://127.0.0.1:%d http://localhost:%d; frame-ancestors 'none'; base-uri 'none'"


class Source:
    """The bot's folder when it has data, otherwise the demo. Checked on every request, so the demo gives way the moment the bot has run. small: [(folder, config)] of the small-cap accounts, shown first when one of them has data."""
    def __init__(self, state_dir, cfg, force_demo=False, small=()):
        full = lambda d: os.path.abspath(os.path.expanduser(d)); self.small = [(full(d), c, D.SavedDays(full(d))) for d, c in small]; self.dir, self.cfg, self.force, self.market, self._demo, self.lock = os.path.abspath(os.path.expanduser(state_dir)), cfg, force_demo, D.Market(), None, threading.Lock()

    def accounts(self): return [] if self.force else [x for x in self.small if D.has_data(x[0])]

    def switches(self):
        """The folders the buttons work on: every small-cap account at once, or the one bot that is shown."""
        return [x[0] for x in self.accounts()] or [self.now()[1]]

    def now(self, book=None):
        """(name, folder, config, prices) of the account asked for, or of the first one."""
        A = self.accounts()
        if A: return ("bot",) + next((x for x in A if x[1]["books"][0]["name"] == book), A[0])
        if not self.force and D.has_data(self.dir): return "bot", self.dir, self.cfg, self.market
        with self.lock:
            if self._demo is None: self._demo = M.Demo(self.cfg).start()
        return "demo", self._demo.dir, self._demo.cfg, self._demo


def loopback(addr):
    try: return ipaddress.ip_address(addr).is_loopback or getattr(ipaddress.ip_address(addr), "ipv4_mapped", None) is not None and ipaddress.ip_address(addr).ipv4_mapped.is_loopback
    except ValueError: return False


class Base(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version = "Breakwater", "", "HTTP/1.1"

    def log_message(self, *a): pass

    def send(self, code, body, kind="application/json", extra=()):
        body = body if isinstance(body, bytes) else json.dumps(body, allow_nan=False).encode(); self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")) + tuple(extra): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)

    def host_name(self): return urlparse("//" + (self.headers.get("Host") or "")).hostname or ""


class Read(Base):
    """GET only. Nothing here can change anything."""
    def do_GET(self):
        host = self.host_name()                                      # a web page can't point its own domain name at this server
        try: named = host != "localhost" and not ipaddress.ip_address(host)
        except ValueError: named = True
        if named: return self.send(403, dict(error="Open this page by its address, for example http://127.0.0.1:%d" % self.server.server_port))
        u = urlparse(self.path)
        if not u.path.startswith("/api/"): return self.page(u.path)
        try: self.send(200, self.api(u.path[5:], {k: v[0] for k, v in parse_qs(u.query).items()}), extra=(("Cache-Control", "no-store"),))
        except LookupError as e: self.send(404, dict(error=str(e.args[0]) if e.args else "not found"))
        except D.F.FeedError as e: self.send(502, dict(error=str(e)))
        except Exception as e: traceback.print_exc(); self.send(500, dict(error="The dashboard couldn't read the bot's files (%s)." % type(e).__name__))

    do_HEAD = do_GET

    def api(self, path, q):
        src, d, cfg, mkt = self.server.source.now(q.get("book"))
        if path == "state":
            s = D.state(d, cfg, q.get("book"), source=src); s["books"] = [dict(name=b, symbol="", label=D.title(b)) for b in (x[1]["books"][0]["name"] for x in self.server.source.accounts())] or s["books"]; s["controls"] = dict(allowed=loopback(self.client_address[0]), port=self.server.control_port); return s
        book = q.get("book") or cfg["books"][0]["name"]
        if book not in [b["name"] for b in cfg["books"]]: raise LookupError("no such book")
        if path == "equity":
            if q.get("range", "1D") not in D.RANGES: raise LookupError("no such range")
            return D.equity(d, cfg, book, q.get("range", "1D"))
        m = re.fullmatch(r"(stock|chart)/([A-Z][A-Z0-9.]{0,9})", path)
        if m:
            sym = m.group(2)
            if D.is_small(cfg): return D.small_stock(d, mkt, sym, q.get("trade")) if m.group(1) == "stock" else D.small_chart(d, mkt, sym, q.get("tf", "5m"), q.get("trade"))
            if sym not in {b["symbol"] for b in cfg["books"]}: raise LookupError("The bot doesn't trade %s." % sym)
            if m.group(1) == "stock": return D.stock(mkt, sym)
            if q.get("tf", "5m") not in (*D.TF, "1D"): raise LookupError("no such timeframe")
            return D.chart(d, cfg, mkt, sym, q.get("tf", "5m"), book)
        raise LookupError("not found")

    def page(self, path):
        f = os.path.realpath(os.path.join(DIST, path.lstrip("/") or "index.html"))
        if not f.startswith(os.path.realpath(DIST) + os.sep) or not os.path.isfile(f): f = os.path.join(DIST, "index.html") if "." not in os.path.basename(path) else None
        if not f or not os.path.exists(f): return self.send(404, b"Not found. If the page was never built: cd web && npm install && npm run build", "text/plain")
        with open(f, "rb") as h: body = h.read()
        self.send(200, body, KINDS.get(os.path.splitext(f)[1], "application/octet-stream"), (("Cache-Control", "public, max-age=31536000, immutable" if "/assets/" in path else "no-cache"), ("Content-Security-Policy", CSP % ((self.server.control_port,) * 2))))


class Control(Base):
    """Pause, resume, kill, unkill: each one creates or removes a flag file the bot checks. It can't place, change or size a trade."""
    ACTIONS = dict(pause=("PAUSE", True), resume=("PAUSE", False), kill=("KILL", True), unkill=("KILL", False))

    def origin_ok(self): return self.headers.get("Origin") in self.server.origins

    def cors(self): return (("Access-Control-Allow-Origin", self.headers.get("Origin")), ("Vary", "Origin")) if self.origin_ok() else ()

    def do_OPTIONS(self):
        if not self.origin_ok(): return self.send(403, dict(error="not allowed"))
        self.send(204, b"", extra=self.cors() + (("Access-Control-Allow-Methods", "POST"), ("Access-Control-Allow-Headers", "content-type, x-breakwater"), ("Access-Control-Max-Age", "600")))

    def do_POST(self):
        """Only this computer, only our own page: other sites open in the same browser can't press these buttons."""
        if not loopback(self.client_address[0]) or self.host_name() not in ("127.0.0.1", "localhost") or not self.origin_ok() or self.headers.get("X-Breakwater") != "1": self.close_connection = True; return self.send(403, dict(error="not allowed"))
        try: body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 2000)) or b"{}")
        except ValueError: return self.send(400, dict(error="bad request"), extra=self.cors())
        act = self.ACTIONS.get(self.path.strip("/")); src = self.server.source.now()[0]
        if not act: return self.send(404, dict(error="no such action"), extra=self.cors())
        if not isinstance(body, dict) or body.get("source") != src: return self.send(409, dict(error="The page was showing different data. It has been refreshed; check it and press again."), extra=self.cors())
        name, on = act
        try:
            for p in (os.path.join(d, name) for d in self.server.source.switches()):
                if on:
                    with open(p, "w") as f: f.write("on, from the dashboard %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
                elif os.path.exists(p): os.remove(p)
        except OSError as e: return self.send(500, dict(error="Couldn't change the bot's %s file: %s" % (name, e.strerror)), extra=self.cors())
        self.send(200, dict(ok=True, action=self.path.strip("/"), source=src), extra=self.cors())


class Server(ThreadingHTTPServer): daemon_threads = True


def servers(source, port=PORT, control_port=CONTROL_PORT, lan=False, extra_origins=()):
    r = Server(("0.0.0.0" if lan else "127.0.0.1", port), Read); c = Server(("127.0.0.1", control_port), Control); r.source = c.source = source; r.control_port = c.server_port
    c.origins = {"http://%s:%d" % (h, r.server_port) for h in ("127.0.0.1", "localhost")} | set(extra_origins); return r, c


def lan_address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]      # picks the outgoing address; sends nothing
    except OSError: return "this computer's address"
    finally: s.close()


def pick(state=None, index=False, demo=False):
    """Which books to show: the folder asked for, else the small-cap accounts, else the index account, else the demo."""
    small = [] if index else [x for x in [D.small_account(state)] if x] if state else D.small_accounts(); return Source(state or "~/momentum_paper", D.paper.load_config(), demo, small)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--state", help="another bot folder"); ap.add_argument("--index", action="store_true", help="the index account instead of the small-cap one"); ap.add_argument("--demo", action="store_true"); ap.add_argument("--lan", action="store_true"); ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--dev", action="store_true", help="also accept the page from the Vite dev server"); a = ap.parse_args(); src = pick(a.state, a.index, a.demo)
    r, c = servers(src, a.port, a.port + 1, a.lan, ("http://127.0.0.1:5173", "http://localhost:5173") if a.dev else ()); threading.Thread(target=c.serve_forever, daemon=True).start()
    print("Breakwater, paper trading only: http://127.0.0.1:%d" % r.server_port); print("Showing %s" % ("made-up DEMO DATA" + ("" if a.demo else ", because the bot has no data in %s yet" % src.dir) if src.now()[0] == "demo" else "the bot's books in " + ", ".join(src.switches())))
    if a.lan: print("On your phone (same Wi-Fi, read only): http://%s:%d" % (lan_address(), r.server_port))
    print("Stop with Ctrl+C", flush=True)
    try: r.serve_forever()
    except KeyboardInterrupt: print()


if __name__ == "__main__": main()
