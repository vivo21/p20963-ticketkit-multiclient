#!/usr/bin/env python3
"""Independent boundary probes for the TicketKit reference implementation.

Standalone: does NOT import any verifier case code. Talks to the server with
http.client only. Expected values are derived from TASK.md / bid scope.
Records input -> expected -> actual for every probe.
"""
from __future__ import annotations

import http.client
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent
RESULTS: list[tuple[str, str, str, str]] = []  # (probe, input, expected, actual)


def record(probe: str, inp: str, expected: str, actual: str) -> None:
    RESULTS.append((probe, inp, expected, actual))
    mark = "OK  " if expected == actual or actual.startswith("NOTE") else "DIFF"
    print(f"[{mark}] {probe} | input={inp} | expected={expected} | actual={actual}", flush=True)


def note(probe: str, inp: str, detail: str) -> None:
    RESULTS.append((probe, inp, "NOTE", detail))
    print(f"[NOTE] {probe} | input={inp} | {detail}", flush=True)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Svc:
    def __init__(self, server_exe: Path, db: Path, migrations: Path):
        self.port = free_port()
        self.db = db
        self.proc = subprocess.Popen(
            [str(server_exe), "--port", str(self.port), "--db", str(db),
             "--migrations", str(migrations)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server exited early rc={self.proc.returncode}")
            try:
                status, _, _ = self.req("GET", "/healthz")
                if status == 200:
                    return
            except OSError:
                pass
            time.sleep(0.05)
        raise RuntimeError("server never became healthy")

    def req(self, method: str, path: str, headers: dict | None = None,
            body: bytes | None = None, timeout: float = 30):
        hdrs = dict(headers or {})
        hdrs.setdefault("User-Agent", "probe/1.0")
        hdrs["Connection"] = "close"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.request(method, path, body=body, headers=hdrs)
            raw = conn.getresponse()
            payload = raw.read()
            return raw.status, {k.lower(): v for k, v in raw.getheaders()}, payload
        finally:
            conn.close()

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)


def jbody(status: int, headers: dict, payload: bytes):
    try:
        return json.loads(payload.decode("utf-8"))
    except Exception:
        return None


def main() -> int:
    server_exe = Path(sys.argv[1]).resolve()
    seed_db = Path(sys.argv[2]).resolve()
    migrations = Path(sys.argv[3]).resolve()
    tmp = Path(tempfile.mkdtemp(prefix="ticketkit-probes-"))
    db = tmp / "probes.db"
    shutil.copy2(seed_db, db)

    svc = Svc(server_exe, db, migrations)
    WEB = "https://tickets.example.test"
    try:
        # ---- P1 client/version header normalization ----
        p = "P1-header-normalization"
        for raw, want_type in (("  Mobile ", "mobile"), ("WEB", "web"), ("Desktop", "desktop")):
            status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                               headers={"X-Client-Type": raw})
            data = jbody(status, headers, payload)
            ok = status == 200 and headers.get("x-client-type") == want_type and data and data.get("client") == want_type
            record(p, f"X-Client-Type={raw!r}", "200 + normalized echo",
                   f"{status} echo={headers.get('x-client-type')!r} body_client={data and data.get('client')!r} {'ok' if ok else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                           headers={"X-Client-Type": "mobileX"})
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        record(p, "X-Client-Type=mobileX", "400 invalid_client_type",
               f"{status} code={code!r} {'ok' if status == 400 and code == 'invalid_client_type' else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                           headers={"X-Client-Type": ""})
        data = jbody(status, headers, payload)
        note(p, "X-Client-Type='' (empty)",
             f"status={status} client={data and data.get('client')!r} (TASK silent on empty value; observed behavior recorded)")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                           headers={"X-API-Version": "V2"})
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        note(p, "X-API-Version=V2 (uppercase)",
             f"status={status} code={code!r} api_version={data and data.get('api_version')!r} (TASK says only v1/v2; observed)")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1")
        data = jbody(status, headers, payload)
        record(p, "no X-API-Version / no X-Client-Type", "default desktop + v2",
               f"{status} client={data and data.get('client')!r} ver={data and data.get('api_version')!r} hdr_ver={headers.get('x-api-version')!r} {'ok' if status == 200 and data and data.get('client') == 'desktop' and data.get('api_version') == 'v2' else 'MISMATCH'}")

        # ---- P2 limit boundaries & per-client effective limit ----
        p = "P2-limit-boundaries"
        for lim, want in (("1", 200), ("50", 200), ("0", 400), ("51", 400),
                          ("abc", 400), ("-1", 400), ("1.5", 400), ("", 400)):
            qs = f"limit={lim}" if lim else "limit="
            status, headers, payload = svc.req("GET", f"/api/v1/events?{qs}",
                                               headers={"X-Client-Type": "desktop"})
            data = jbody(status, headers, payload)
            got_eff = data and data.get("limit")
            expect = f"{want}" + (f" effective={got_eff}" if want == 200 else "")
            ok = status == want
            record(p, f"desktop {qs}", f"status {want}",
                   f"status={status} echo_limit={got_eff!r} {'ok' if ok else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=25",
                                           headers={"X-Client-Type": "mobile"})
        data = jbody(status, headers, payload)
        ok = status == 200 and data and data.get("limit") == 10 and len(data.get("items", [])) <= 10 and len(payload) <= 4096
        record(p, "mobile limit=25", "200 effective limit=10, <=4096 bytes",
               f"status={status} echo_limit={data and data.get('limit')!r} items={data and len(data.get('items', []))!r} bytes={len(payload)} {'ok' if ok else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=30",
                                           headers={"X-Client-Type": "web", "Origin": WEB})
        data = jbody(status, headers, payload)
        ok = status == 200 and data and data.get("limit") == 25
        record(p, "web limit=30", "200 effective limit=25",
               f"status={status} echo_limit={data and data.get('limit')!r} {'ok' if ok else 'MISMATCH'}")

        # ---- P3 ETag semantics: *, weak, mismatch, invalidation ----
        p = "P3-etag-semantics"
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=2",
                                           headers={"X-Client-Type": "web", "Origin": WEB})
        etag = headers.get("etag", "")
        record(p, "GET events web (etag format)", "quoted 64-hex strong etag",
               f"status={status} etag={etag!r} cache-control={headers.get('cache-control')!r} vary={headers.get('vary')!r} {'ok' if status == 200 and etag.startswith(chr(34)) and len(etag) == 66 else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=2",
                                           headers={"X-Client-Type": "web", "Origin": WEB, "If-None-Match": "*"})
        record(p, "If-None-Match: *", "304 (TASK: supports *)",
               f"status={status} body_len={len(payload)} {'ok' if status == 304 else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=2",
                                           headers={"X-Client-Type": "web", "Origin": WEB, "If-None-Match": "W/" + etag})
        record(p, "If-None-Match: W/<etag>", "304 (weak comparison)",
               f"status={status} {'ok' if status == 304 else 'MISMATCH'}")
        bogus = '"0' + "a" * 63 + '"'
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=2",
                                           headers={"X-Client-Type": "web", "Origin": WEB, "If-None-Match": bogus})
        record(p, "If-None-Match: bogus etag", "200 full body",
               f"status={status} {'ok' if status == 200 else 'MISMATCH'}")

        # ---- P4 hold field boundaries & no oversell ----
        p = "P4-hold-boundaries"
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=1",
                                           headers={"X-Client-Type": "desktop"})
        zone1_avail = jbody(status, headers, payload)["items"][0]["available"]
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-exact-" + uuid.uuid4().hex[:8]},
                                           body=json.dumps({"event_id": 1, "zone_id": 1, "quantity": zone1_avail}).encode())
        data = jbody(status, headers, payload)
        ok = status == 201 and data and data.get("remaining") == 0 and data.get("status") == "held"
        record(p, f"hold quantity=available({zone1_avail}) on zone 1", "201 remaining=0",
               f"status={status} remaining={data and data.get('remaining')!r} {'ok' if ok else 'MISMATCH'}")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-over-" + uuid.uuid4().hex[:8]},
                                           body=json.dumps({"event_id": 1, "zone_id": 1, "quantity": 1}).encode())
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        record(p, "hold quantity=1 on exhausted zone (new key)", "409 insufficient_availability",
               f"status={status} code={code!r} {'ok' if status == 409 and code == 'insufficient_availability' else 'MISMATCH'}")
        for qty, want_code, want_status in ((21, "validation_error", 422), (0, "validation_error", 422),
                                            (-3, "validation_error", 422)):
            status, headers, payload = svc.req("POST", "/api/v1/holds",
                                               headers={"X-Client-Type": "desktop", "Idempotency-Key": f"probe-qty-{qty}-{uuid.uuid4().hex[:6]}"},
                                               body=json.dumps({"event_id": 2, "zone_id": 1, "quantity": qty}).encode())
            data = jbody(status, headers, payload)
            code = data and data.get("error", {}).get("code")
            record(p, f"hold quantity={qty}", f"{want_status} {want_code}",
                   f"status={status} code={code!r} {'ok' if status == want_status and code == want_code else 'MISMATCH'}")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-mismatch-" + uuid.uuid4().hex[:6]},
                                           body=json.dumps({"event_id": 2, "zone_id": 1, "quantity": 1}).encode())
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        record(p, "hold zone 1 under event 2 (zone belongs to event 1)", "422 validation_error",
               f"status={status} code={code!r} {'ok' if status == 422 and code == 'validation_error' else 'MISMATCH'}")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-array-" + uuid.uuid4().hex[:6]},
                                           body=b"[1,2,3]")
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        note(p, "hold body = JSON array [1,2,3]",
             f"status={status} code={code!r} (TASK: body must be a single JSON object; non-object observed as {code!r})")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-empty-" + uuid.uuid4().hex[:6]},
                                           body=b"")
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        note(p, "hold body = empty", f"status={status} code={code!r} (TASK silent on empty body; observed)")

        # ---- P5 concurrent duplicate holds, same key (8 threads) ----
        p = "P5-concurrent-same-key"
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=5",
                                           headers={"X-Client-Type": "desktop"})
        items = jbody(status, headers, payload)["items"]
        zone = next(it for it in items if it["available"] >= 2)
        key = "probe-same-key-" + uuid.uuid4().hex[:8]
        avail_before = zone["available"]
        barrier = threading.Barrier(8)

        def worker(i: int):
            ctype = ("desktop", "mobile", "web")[i % 3]
            hdrs = {"X-Client-Type": ctype, "Idempotency-Key": key}
            if ctype == "web":
                hdrs["Origin"] = WEB
            barrier.wait(timeout=10)
            return svc.req("POST", "/api/v1/holds", headers=hdrs,
                           body=json.dumps({"event_id": 1, "zone_id": zone["id"], "quantity": 1}).encode())

        with ThreadPoolExecutor(max_workers=8) as pool:
            resp_list = list(pool.map(worker, range(8)))
        statuses = [r[0] for r in resp_list]
        bodies = {r[2] for r in resp_list}
        replays = sum(1 for r in resp_list if r[1].get("idempotent-replayed") == "true")
        ok = all(s == 201 for s in statuses) and len(bodies) == 1 and replays == 7
        record(p, f"8 concurrent same-key holds zone {zone['id']} qty 1",
               "8x201, 1 unique body, 7 replays",
               f"statuses={statuses} unique_bodies={len(bodies)} replays={replays} {'ok' if ok else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=5",
                                           headers={"X-Client-Type": "desktop"})
        after = {it["id"]: it["available"] for it in jbody(status, headers, payload)["items"]}
        record(p, "zone available after 8-way same-key", f"decremented exactly 1 ({avail_before}->{avail_before - 1})",
               f"actual={after[zone['id']]} {'ok' if after[zone['id']] == avail_before - 1 else 'MISMATCH'}")

        # ---- P6 ETag invalidation after hold (web + desktop) ----
        p = "P6-etag-invalidation"
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=2",
                                           headers={"X-Client-Type": "desktop"})
        old_zone_etag = headers.get("etag", "")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                           headers={"X-Client-Type": "desktop"})
        old_event_etag = headers.get("etag", "")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-inval-" + uuid.uuid4().hex[:6]},
                                           body=json.dumps({"event_id": 1, "zone_id": 4, "quantity": 1}).encode())
        record(p, "hold zone 4 for invalidation", "201", f"status={status} {'ok' if status == 201 else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=2",
                                           headers={"X-Client-Type": "desktop", "If-None-Match": old_zone_etag})
        new_zone_etag = headers.get("etag", "")
        record(p, "stale zone etag after hold", "200 + new etag (not 304)",
               f"status={status} changed={new_zone_etag != old_zone_etag} {'ok' if status == 200 and new_zone_etag != old_zone_etag else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=1",
                                           headers={"X-Client-Type": "desktop", "If-None-Match": old_event_etag})
        new_event_etag = headers.get("etag", "")
        record(p, "stale event etag after hold", "200 + new etag (not 304)",
               f"status={status} changed={new_event_etag != old_event_etag} {'ok' if status == 200 and new_event_etag != old_event_etag else 'MISMATCH'}")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "desktop", "Idempotency-Key": "probe-nostore-" + uuid.uuid4().hex[:6]},
                                           body=json.dumps({"event_id": 1, "zone_id": 5, "quantity": 1}).encode())
        record(p, "hold response cache headers", "no-store, Location, no ETag",
               f"cache-control={headers.get('cache-control')!r} location={headers.get('location')!r} etag={headers.get('etag')!r} {'ok' if 'no-store' in headers.get('cache-control', '') and headers.get('location') and not headers.get('etag') else 'MISMATCH'}")

        # ---- P7 unknown event id / unknown route ----
        p = "P7-error-paths"
        status, headers, payload = svc.req("GET", "/api/v1/events/0/seat-zones?limit=1",
                                           headers={"X-Client-Type": "desktop"})
        data = jbody(status, headers, payload)
        code = data and data.get("error", {}).get("code")
        note(p, "GET /api/v1/events/0/seat-zones", f"status={status} code={code!r} (event id 0 does not exist; TASK requires 404 not_found for missing events)")
        status, headers, payload = svc.req("GET", "/api/v1/definitely-not-a-route",
                                           headers={"X-Client-Type": "desktop"})
        note(p, "GET /api/v1/definitely-not-a-route", f"status={status} body={payload[:80]!r} (TASK does not define unknown routes; observed)")

        # ---- P8 cursor reuse across different limits (verifier gap probe) ----
        p = "P8-cursor-limit-change"
        status, headers, payload = svc.req("GET", "/api/v1/events?limit=3",
                                           headers={"X-Client-Type": "desktop"})
        page1 = jbody(status, headers, payload)
        cursor = page1["next_cursor"]
        ids1 = [it["id"] for it in page1["items"]]
        status, headers, payload = svc.req("GET", f"/api/v1/events?limit=7&cursor={cursor}",
                                           headers={"X-Client-Type": "desktop"})
        data = jbody(status, headers, payload)
        ids2 = [it["id"] for it in data.get("items", [])] if data else []
        ok = status == 200 and ids1[0] == 1 and ids2 and ids2[0] == ids1[-1] + 1 and not (set(ids1) & set(ids2))
        record(p, "page1 limit=3 then page2 limit=7 with same cursor",
               "200, contiguous ids, no overlap/dup",
               f"status={status} ids1={ids1} ids2={ids2} {'ok' if ok else 'MISMATCH'}")
        # full walk with mixed limits
        all_ids = list(ids1)
        cur = cursor
        lims = [7, 2, 50, 1, 9]
        idx = 0
        while cur is not None and idx < 20:
            status, headers, payload = svc.req("GET", f"/api/v1/events?limit={lims[idx % len(lims)]}&cursor={cur}",
                                               headers={"X-Client-Type": "mobile"})
            data = jbody(status, headers, payload)
            if status != 200:
                note(p, f"mixed-limit walk status={status}", f"code={data and data.get('error', {}).get('code')!r}")
                break
            all_ids.extend(it["id"] for it in data["items"])
            cur = data["next_cursor"]
            idx += 1
        record(p, "mixed-limit full walk (mobile, alternating limits)", "all 30 ids once, ordered",
               f"collected={len(all_ids)} unique={len(set(all_ids))} ordered={all_ids == sorted(all_ids)} {'ok' if all_ids == list(range(1, 31)) else 'MISMATCH'}")

        # ---- P9 restart persistence + same-key replay after restart ----
        p = "P9-restart-persistence"
        restart_key = "probe-restart-" + uuid.uuid4().hex[:8]
        restart_body = json.dumps({"event_id": 1, "zone_id": 10, "quantity": 3}).encode()
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "web", "Origin": WEB, "Idempotency-Key": restart_key},
                                           body=restart_body)
        first_body = payload
        record(p, "initial hold before restart", "201", f"status={status} {'ok' if status == 201 else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=10",
                                           headers={"X-Client-Type": "desktop"})
        avail_before_restart = {it["id"]: it["available"] for it in jbody(status, headers, payload)["items"]}
        svc.stop()
        time.sleep(0.5)
        svc = Svc(server_exe, db, migrations)
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=10",
                                           headers={"X-Client-Type": "desktop"})
        avail_after_restart = {it["id"]: it["available"] for it in jbody(status, headers, payload)["items"]}
        record(p, "zone availabilities after server restart", "identical to before restart",
               f"same={avail_before_restart == avail_after_restart} {'ok' if avail_before_restart == avail_after_restart else 'MISMATCH'}")
        status, headers, payload = svc.req("POST", "/api/v1/holds",
                                           headers={"X-Client-Type": "web", "Origin": WEB, "Idempotency-Key": restart_key},
                                           body=restart_body)
        replay_ok = status == 201 and payload == first_body and headers.get("idempotent-replayed") == "true"
        record(p, "same-key replay after restart", "201, identical body, Idempotent-Replayed: true",
               f"status={status} body_equal={payload == first_body} replayed={headers.get('idempotent-replayed')!r} {'ok' if replay_ok else 'MISMATCH'}")
        status, headers, payload = svc.req("GET", "/api/v1/events/1/seat-zones?limit=10",
                                           headers={"X-Client-Type": "desktop"})
        avail_after_replay = {it["id"]: it["available"] for it in jbody(status, headers, payload)["items"]}
        record(p, "zone availabilities after replay", "unchanged by replay",
               f"same={avail_after_restart == avail_after_replay} {'ok' if avail_after_restart == avail_after_replay else 'MISMATCH'}")
    finally:
        try:
            svc.stop()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    diff_count = sum(1 for r in RESULTS if r[3].endswith("MISMATCH"))
    print(f"TOTAL rows={len(RESULTS)} mismatches={diff_count}")
    return 1 if diff_count else 0


if __name__ == "__main__":
    raise SystemExit(main())