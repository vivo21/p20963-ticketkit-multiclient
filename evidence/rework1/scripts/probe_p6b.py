#!/usr/bin/env python3
"""P6b follow-up: ETag invalidation when the held zone IS inside the queried page."""
from __future__ import annotations

import http.client
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def req(port, method, path, headers=None, body=None, timeout=30):
    hdrs = dict(headers or {})
    hdrs["Connection"] = "close"
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request(method, path, body=body, headers=hdrs)
        raw = conn.getresponse()
        payload = raw.read()
        return raw.status, {k.lower(): v for k, v in raw.getheaders()}, payload
    finally:
        conn.close()


def main() -> int:
    server_exe, seed_db, migrations = (Path(sys.argv[i]).resolve() for i in (1, 2, 3))
    tmp = Path(tempfile.mkdtemp(prefix="ticketkit-p6b-"))
    db = tmp / "p6b.db"
    shutil.copy2(seed_db, db)
    port = free_port()
    proc = subprocess.Popen(
        [str(server_exe), "--port", str(port), "--db", str(db), "--migrations", str(migrations)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                if req(port, "GET", "/healthz")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.05)

        # page containing zones 1..5, then hold zone 3 (inside the page)
        status, headers, payload = req(port, "GET", "/api/v1/events/1/seat-zones?limit=5",
                                       headers={"X-Client-Type": "desktop"})
        old_etag = headers.get("etag", "")
        before = {it["id"]: it["available"] for it in json.loads(payload)["items"]}
        print(f"page zones={sorted(before)} etag={old_etag!r}")

        status, headers, payload = req(port, "POST", "/api/v1/holds",
                                       headers={"X-Client-Type": "desktop",
                                                "Idempotency-Key": "p6b-" + uuid.uuid4().hex[:8]},
                                       body=json.dumps({"event_id": 1, "zone_id": 3, "quantity": 1}).encode())
        print(f"hold zone 3 qty 1 -> status={status} remaining={json.loads(payload).get('remaining')}")

        status, headers, payload = req(port, "GET", "/api/v1/events/1/seat-zones?limit=5",
                                       headers={"X-Client-Type": "desktop", "If-None-Match": old_etag})
        after = {it["id"]: it["available"] for it in json.loads(payload)["items"]} if status == 200 else {}
        new_etag = headers.get("etag", "")
        ok1 = status == 200 and new_etag != old_etag and after.get(3) == before[3] - 1
        print(f"stale etag on containing page -> status={status} etag_changed={new_etag != old_etag} "
              f"zone3 {before[3]}->{after.get(3)} => {'OK' if ok1 else 'MISMATCH'}")

        # page NOT containing zone 3 (zones 1..2): representation unchanged; 304 or 200 both acceptable
        status, headers, payload = req(port, "GET", "/api/v1/events/1/seat-zones?limit=2",
                                       headers={"X-Client-Type": "desktop"})
        page2_etag = headers.get("etag", "")
        status, headers, payload = req(port, "GET", "/api/v1/events/1/seat-zones?limit=2",
                                       headers={"X-Client-Type": "desktop", "If-None-Match": page2_etag})
        print(f"unchanged page (zones 1..2) with fresh etag -> status={status} (304 expected; 200 also tolerable)")

        # event list invalidation (available_seats changed)
        status, headers, payload = req(port, "GET", "/api/v1/events?limit=1",
                                       headers={"X-Client-Type": "desktop"})
        ev_etag = headers.get("etag", "")
        status, headers, payload = req(port, "POST", "/api/v1/holds",
                                       headers={"X-Client-Type": "desktop",
                                                "Idempotency-Key": "p6b-ev-" + uuid.uuid4().hex[:8]},
                                       body=json.dumps({"event_id": 1, "zone_id": 6, "quantity": 2}).encode())
        print(f"hold zone 6 qty 2 -> status={status}")
        status, headers, payload = req(port, "GET", "/api/v1/events?limit=1",
                                       headers={"X-Client-Type": "desktop", "If-None-Match": ev_etag})
        data = json.loads(payload) if status == 200 else {}
        ok2 = status == 200 and headers.get("etag", "") != ev_etag
        avail = data.get("items", [{}])[0].get("available_seats") if status == 200 else None
        print(f"event list stale etag after hold -> status={status} etag_changed={headers.get('etag', '') != ev_etag} available_seats={avail} => {'OK' if ok2 else 'MISMATCH'}")
        return 0 if (ok1 and ok2) else 1
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())