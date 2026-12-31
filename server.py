#!/usr/bin/env python3
"""Mini App server: shop page + live balance/orders synced from the bot.
Bot pushes state to POST /api/sync (X-Sync-Secret header).
Page reads GET /api/user?id=<telegram_id> and /api/products."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE = Path(__file__).resolve().parent
SYNC_SECRET = os.environ.get("SYNC_SECRET", "")
SYNC_FILE = BASE / "synced_state.json"


def index_bytes():
    for p in (BASE / "webapp" / "index.html", BASE / "index.html"):
        if p.exists():
            return p.read_bytes()
    return b"<h1>REvil Digital Store</h1>"


def load_sync():
    try:
        return json.loads(SYNC_FILE.read_text())
    except Exception:
        return {"users": {}, "orders": []}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/products":
            p = BASE / "products.json"
            self.reply(200, p.read_bytes() if p.exists() else b"{}")
        elif u.path == "/api/user":
            uid = (parse_qs(u.query).get("id") or [""])[0]
            data = load_sync()
            user = data.get("users", {}).get(str(uid), {})
            orders = [o for o in data.get("orders", []) if str(o.get("user_id")) == str(uid)]
            self.reply(200, {"balance": user.get("balance", 0),
                             "orders_count": user.get("orders", 0),
                             "spent": user.get("spent", 0),
                             "orders": orders[-10:]})
        elif u.path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.reply(200, index_bytes(), "text/html; charset=utf-8")

    def do_POST(self):
        if urlparse(self.path).path == "/api/sync":
            if not SYNC_SECRET or self.headers.get("X-Sync-Secret") != SYNC_SECRET:
                return self.reply(403, {"ok": False})
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw)
            except Exception:
                return self.reply(400, {"ok": False})
            SYNC_FILE.write_text(json.dumps(data))
            return self.reply(200, {"ok": True})
        self.reply(404, {"ok": False})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Web app server on port {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
