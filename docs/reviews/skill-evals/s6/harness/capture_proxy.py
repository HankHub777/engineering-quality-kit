"""A local pass-through proxy that saves the JSON body of every request the CLI sends to the API.

Used by run.py --capture-requests (E0: what exactly does the model receive? system prompt, skill
listing, git state). It listens on 127.0.0.1 only, forwards to https://api.anthropic.com unchanged,
streams the answer back unchanged, and writes each request BODY to <out>/NNN-<path>.json. Request
headers (they hold the credentials) are never written anywhere. With capture_only it forwards
nothing and answers HTTP 400, so the CLI stops after its first request: the model never runs.

Caveat: with ANTHROPIC_BASE_URL set, the CLI may treat the endpoint as a gateway and change what it
sends; compare the init message with a run without the proxy before relying on a capture.

The captured bodies hold Claude Code's full system prompt. They stay in the records folder outside
the repository; export only the extracts you need (see e0/README.md).
"""

from __future__ import annotations

import http.client
import http.server
import itertools
import json
import ssl
import threading
from pathlib import Path

UPSTREAM = "api.anthropic.com"
HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "accept-encoding",
}


def start(out: Path, capture_only: bool = False) -> tuple[http.server.ThreadingHTTPServer, int]:
    """capture_only: answer every request with HTTP 400 instead of forwarding it (no model turn)."""
    out.mkdir(parents=True, exist_ok=True)
    counter = itertools.count(1)
    lock = threading.Lock()
    # python.org builds may have no CA store of their own; macOS keeps one at /etc/ssl/cert.pem.
    cafile = "/etc/ssl/cert.pem" if Path("/etc/ssl/cert.pem").is_file() else None
    ctx = ssl.create_default_context(cafile=cafile)

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a: object) -> None:  # silence
            pass

        def _forward(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            if body:
                with lock:
                    n = next(counter)
                name = self.path.split("?")[0].strip("/").replace("/", "_") or "root"
                try:
                    data = json.loads(body)
                    (out / f"{n:03d}-{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
                except ValueError:
                    (out / f"{n:03d}-{name}.bin").write_bytes(body)
            if capture_only:
                msg = json.dumps(
                    {
                        "type": "error",
                        "error": {
                            "type": "invalid_request_error",
                            "message": "eqk eval capture-only: request recorded, not sent",
                        },
                    }
                ).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(msg)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(msg)
                self.close_connection = True
                return
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            headers["Accept-Encoding"] = "identity"
            conn = http.client.HTTPSConnection(UPSTREAM, context=ctx, timeout=600)
            try:
                conn.request(self.command, self.path, body=body or None, headers=headers)
                resp = conn.getresponse()
                self.send_response(resp.status, resp.reason)
                for k, v in resp.getheaders():
                    if k.lower() not in HOP:
                        self.send_header(k, v)
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                while True:
                    chunk = resp.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                self.close_connection = True
            finally:
                conn.close()

        do_POST = do_GET = do_PUT = do_DELETE = do_PATCH = _forward

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]
