from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERIFIER = Path(__file__).resolve().parents[2] / "verifier"
sys.path.insert(0, str(VERIFIER))
from harness import Client  # noqa: E402


class FlakyHandler(BaseHTTPRequestHandler):
    attempts = 0
    lock = threading.Lock()

    def do_GET(self):  # noqa: N802
        with type(self).lock:
            type(self).attempts += 1
            attempt = type(self).attempts
        if attempt == 1:
            self.connection.close()
            return
        body = json.dumps({"attempt": attempt}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        return


server = ThreadingHTTPServer(("127.0.0.1", 0), FlakyHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    client = Client("127.0.0.1", server.server_address[1])
    response = client.get("/probe", retry=True)
    print("status", response.status)
    print("body", response.text())
    print("server_attempts", FlakyHandler.attempts)
    assert response.status == 200
    assert response.json()["attempt"] == 2
    assert FlakyHandler.attempts == 2
    print("TRANSPORT_RETRY_OK")
finally:
    server.shutdown()
    server.server_close()
