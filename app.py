#!/usr/bin/env python3
"""PreSwap Check server — Python standard library only, zero dependencies.

Run:
    python3 app.py                 # demo mode (bundled snapshots, no key)
    COINGECKO_API_KEY=... python3 app.py   # live mode

Live mode proxies three CoinGecko Onchain endpoints per check
(token, pools, info) so the API key never reaches the browser.
Without a key, the bundled example snapshots still work end-to-end,
so anyone can evaluate the app with zero setup.
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from preswap import check_payload, extract_mint

ROOT = Path(__file__).resolve().parent
API_KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
# Pro plan host by default; set COINGECKO_API_HOST=api.coingecko.com for a demo key.
API_HOST = os.environ.get("COINGECKO_API_HOST", "pro-api.coingecko.com").strip()
PORT = int(os.environ.get("PORT", "8787"))

_cache = {}  # mint -> (expires_at, payload)
CACHE_SECONDS = 60


def load_examples():
    path = ROOT / "data" / "examples.json"
    with path.open() as fh:
        return json.load(fh)


EXAMPLES = load_examples()
EXAMPLE_BY_MINT = {e["mint"]: e for e in EXAMPLES["examples"]}


def demo_payload(example):
    fetched = datetime.fromisoformat(example["fetched_at"].replace("Z", "+00:00"))
    payload = check_payload(
        example["mint"], example["token"], example["pools"], example["info"],
        source="demo-snapshot", checked_at=example["fetched_at"], now=fetched,
    )
    payload["example"] = {"id": example["id"], "label": example["label"],
                          "blurb": example["blurb"]}
    return payload


def cg_get(path):
    """One authenticated CoinGecko GET. Returns parsed JSON or raises."""
    url = f"https://{API_HOST}/api/v3{path}"
    request = urllib.request.Request(url, headers={
        "x-cg-pro-api-key": API_KEY,
        "accept": "application/json",
        "user-agent": "preswap-check/1.0",
    })
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def live_payload(mint):
    base = f"/onchain/networks/solana/tokens/{mint}"
    token = cg_get(base)
    pools = cg_get(base + "/pools?page=1")
    try:
        info = cg_get(base + "/info")
    except urllib.error.HTTPError:
        info = None  # brand-new tokens often have no info record yet
    return check_payload(
        mint, token, pools, info, source="coingecko-live",
        checked_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "PreSwapCheck/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == "/api/health":
            self.send_json({"ok": True, "mode": "live" if API_KEY else "demo",
                            "examples": len(EXAMPLES["examples"])})
        elif parsed.path == "/api/examples":
            self.send_json({
                "mode": "live" if API_KEY else "demo",
                "fetched_at": EXAMPLES["fetched_at"],
                "examples": [demo_payload(e) for e in EXAMPLES["examples"]],
            })
        elif parsed.path == "/api/check":
            self.handle_check(parse_qs(parsed.query))
        else:
            self.send_json({"error": "not found"}, 404)

    def handle_check(self, query):
        raw = (query.get("mint") or [""])[0]
        mint = extract_mint(raw)
        if not mint:
            self.send_json({
                "error": "That does not look like a Solana token address. "
                         "Paste the mint address, or a link that contains it."
            }, 400)
            return

        cached = _cache.get(mint)
        if cached and cached[0] > time.time():
            self.send_json(cached[1])
            return

        # Bundled examples always answer instantly, key or no key.
        if not API_KEY and mint in EXAMPLE_BY_MINT:
            payload = demo_payload(EXAMPLE_BY_MINT[mint])
            _cache[mint] = (time.time() + CACHE_SECONDS, payload)
            self.send_json(payload)
            return

        if not API_KEY:
            self.send_json({
                "error": "This copy of PreSwap Check is running in demo mode "
                         "(no CoinGecko API key), so only the example tokens "
                         "can be checked. Set COINGECKO_API_KEY to check any mint."
            }, 503)
            return

        try:
            payload = live_payload(mint)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                from preswap import not_found_result
                payload = {"mint": mint, "source": "coingecko-live",
                           "checked_at": datetime.now(timezone.utc).isoformat(),
                           "facts": {"mint": mint, "name": None, "symbol": None},
                           **not_found_result(mint)}
            elif err.code == 429:
                self.send_json({"error": "CoinGecko rate limit hit — wait a few seconds and try again."}, 429)
                return
            else:
                self.send_json({"error": f"CoinGecko returned HTTP {err.code}. Try again in a moment."}, 502)
                return
        except Exception:
            self.send_json({"error": "Could not reach CoinGecko. Check your connection and try again."}, 502)
            return

        _cache[mint] = (time.time() + CACHE_SECONDS, payload)
        self.send_json(payload)


if __name__ == "__main__":
    mode = "LIVE (CoinGecko key found)" if API_KEY else "DEMO (bundled snapshots, no key needed)"
    print(f"PreSwap Check — {mode}")
    print(f"Open http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
