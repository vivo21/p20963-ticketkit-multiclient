#!/usr/bin/env python3
"""Black-box harness for the TicketKit verifier (Python 3.13 stdlib only)."""
from __future__ import annotations

import contextlib
import http.client
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
import traceback
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8"))

    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    def header(self, name: str, default: str = "") -> str:
        return self.headers.get(name.lower(), default)


class Client:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.server_stderr: Path | None = None
        self.sanitize_paths: list[tuple[str, str]] = []

    def _server_stderr_tail(self, limit: int = 4000) -> str:
        if self.server_stderr is None:
            return ""
        tail = read_tail(self.server_stderr, limit)
        for prefix, replacement in self.sanitize_paths:
            tail = tail.replace(prefix, replacement)
        return tail

    def request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        json_body: Any = None,
        raw_body: bytes | None = None,
        timeout: float = 30,
        retry: bool = True,
    ) -> Response:
        request_headers = dict(headers or {})
        request_headers.setdefault("User-Agent", "ticketkit-verifier/1.0")
        request_headers["Connection"] = "close"
        body = raw_body
        if json_body is not None:
            body = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        attempts = 2 if retry else 1
        for attempt in range(attempts):
            connection = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
            try:
                connection.request(method, path, body=body, headers=request_headers)
                raw = connection.getresponse()
                payload = raw.read()
                response_headers = {key.lower(): value for key, value in raw.getheaders()}
                return Response(raw.status, response_headers, payload)
            except (TimeoutError, ConnectionError, http.client.HTTPException) as exc:
                if attempt + 1 < attempts:
                    print(
                        f"RETRY {method} {path} after {type(exc).__name__}: {exc}",
                        flush=True,
                    )
                    time.sleep(0.25)
                    continue
                if not retry:
                    raise
                stderr = self._server_stderr_tail()
                detail = f"\n--- server stderr tail ---\n{stderr}" if stderr.strip() else "\n(server stderr empty)"
                raise RuntimeError(
                    f"{method} {path} transport failed after {attempts} attempts: {type(exc).__name__}: {exc}{detail}"
                ) from exc
            finally:
                connection.close()
        raise AssertionError("unreachable transport state")

    def get(
        self,
        path: str,
        headers: dict[str, str] | None = None,
        retry: bool = True,
    ) -> Response:
        return self.request("GET", path, headers=headers, retry=retry)

    def options(
        self,
        path: str,
        headers: dict[str, str] | None = None,
        retry: bool = True,
    ) -> Response:
        return self.request("OPTIONS", path, headers=headers, retry=retry)

    def post(
        self,
        path: str,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        raw_body: bytes | None = None,
        retry: bool = True,
    ) -> Response:
        return self.request(
            "POST", path, headers=headers, json_body=json_body, raw_body=raw_body, retry=retry
        )


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def unlink_when_released(path: Path, timeout: float = 5.0) -> bool:
    """Remove a temporary file, tolerating Windows handle-release lag.

    The server process has already exited when this is called. Windows can
    still report WinError 32 briefly while the kernel releases the SQLite
    file handles, so cleanup failures must not be reported as test failures.
    """
    deadline = time.monotonic() + timeout
    while True:
        try:
            path.unlink(missing_ok=True)
            return True
        except PermissionError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)


def read_tail(path: Path, limit: int = 4000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[-limit:]
    except OSError:
        return ""


def find_go() -> str:
    configured = os.environ.get("GO_BIN")
    if configured:
        path = Path(configured)
        if path.exists():
            return str(path)
        raise RuntimeError(f"GO_BIN does not exist: {configured}")
    found = shutil.which("go")
    if not found:
        raise RuntimeError("Go was not found. Add Go 1.27.5 bin to PATH or set GO_BIN.")
    return found


def build_candidate(
    candidate: Path, build_dir: Path, go_bin: str, vendor_source: Path | None = None
) -> tuple[Path, Path]:
    candidate = candidate.resolve()
    if not (candidate / "go.mod").is_file():
        raise RuntimeError(f"candidate is not a Go module: {candidate}")
    build_dir.mkdir(parents=True, exist_ok=True)
    build_root = candidate
    if not (candidate / "vendor").is_dir():
        if vendor_source is None or not vendor_source.is_dir():
            raise RuntimeError(f"candidate has no vendor directory and no fallback is available: {candidate}")
        build_root = build_dir / "materialized-module"
        shutil.copytree(
            candidate,
            build_root,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "vendor"),
        )
        shutil.copytree(vendor_source, build_root / "vendor")
    suffix = ".exe" if os.name == "nt" else ""
    server = build_dir / f"ticketkit-server{suffix}"
    seed = build_dir / f"ticketkit-seed{suffix}"
    for executable, package in ((server, "./cmd/server"), (seed, "./cmd/seed_multiclient")):
        completed = subprocess.run(
            [go_bin, "build", "-mod=vendor", "-trimpath", "-o", str(executable), package],
            cwd=build_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"go build {package} failed:\n{completed.stdout}\n{completed.stderr}"
            )
    return server, seed


class Harness:
    def __init__(self, candidate: Path, go_bin: str):
        self.candidate = candidate.resolve()
        self.go_bin = go_bin
        self.tmp_root = Path(tempfile.mkdtemp(prefix="ticketkit-verifier-"))
        self.build_dir = self.tmp_root / "build"
        package_root = Path(__file__).resolve().parent.parent
        vendor_source = package_root / "multiclient" / "vendor"
        self.server_exe, self.seed_exe = build_candidate(
            self.candidate, self.build_dir, go_bin, vendor_source=vendor_source
        )
        self.seed_template = self.candidate / "data" / "ticketkit.seed.db"
        if not self.seed_template.is_file():
            raise RuntimeError(f"seed database is missing: {self.seed_template}")

    def close(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def fresh_db(self, label: str = "state") -> Path:
        db_path = self.tmp_root / f"{label}-{uuid.uuid4().hex}.db"
        shutil.copy2(self.seed_template, db_path)
        return db_path

    @contextlib.contextmanager
    def server(self, db_path: Path | None = None) -> Iterator[Client]:
        owns_db = db_path is None
        if db_path is None:
            db_path = self.fresh_db("server")
        elif not db_path.is_file():
            raise RuntimeError(f"server database is missing: {db_path}")
        port = free_port()
        command = [
            str(self.server_exe),
            "--port",
            str(port),
            "--db",
            str(db_path),
            "--migrations",
            str(self.candidate / "migrations"),
        ]
        stderr_path = self.tmp_root / f"server-{uuid.uuid4().hex}.stderr.log"
        stderr_file = stderr_path.open("wb")
        process = subprocess.Popen(
            command,
            cwd=self.candidate,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
        )
        client = Client("127.0.0.1", port)
        client.server_stderr = stderr_path
        client.sanitize_paths = [
            (str(self.tmp_root), "<TMP>"),
            (str(self.candidate), "<CANDIDATE>"),
            (str(Path(__file__).resolve().parent.parent), "<REPO>"),
        ]
        try:
            deadline = time.monotonic() + 10
            last_error = ""
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    stderr = read_tail(stderr_path, 4000)
                    for prefix, replacement in client.sanitize_paths:
                        stderr = stderr.replace(prefix, replacement)
                    raise RuntimeError(f"server exited early with {process.returncode}: {stderr}")
                try:
                    response = client.get("/healthz", retry=False)
                    if response.status == 200:
                        break
                except (OSError, http.client.HTTPException) as exc:
                    last_error = str(exc)
                time.sleep(0.05)
            else:
                raise RuntimeError(f"server did not become healthy: {last_error}")
            yield client
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            stderr_file.close()
            if owns_db:
                unlink_when_released(db_path)

    def run_seed(
        self, seed: int = 20261228, db_path: Path | None = None
    ) -> tuple[Path, str]:
        if db_path is None:
            db_path = self.tmp_root / f"seed-{uuid.uuid4().hex}.db"
        completed = subprocess.run(
            [
                str(self.seed_exe),
                "--db",
                str(db_path),
                "--seed",
                str(seed),
                "--migrations",
                str(self.candidate / "migrations"),
            ],
            cwd=self.candidate,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"seed command failed:\n{completed.stdout}\n{completed.stderr}"
            )
        return db_path, completed.stdout.strip()


@dataclass
class TestCase:
    id: str
    title: str
    group: str
    function: Callable[[Harness], None]


TESTS: list[TestCase] = []

DESKTOP_EVENT_KEYS = {
    "id", "code", "name", "venue", "starts_at", "status", "seat_zone_count",
    "available_seats", "description", "price_min_minor", "price_max_minor", "currency",
}
MOBILE_EVENT_KEYS = {
    "id", "code", "name", "venue", "starts_at", "status", "seat_zone_count",
    "available_seats", "price_min_minor", "currency",
}
V1_DESKTOP_EVENT_KEYS = {
    "id", "code", "name", "venue", "starts_at", "status", "seat_zone_count",
    "available_seats", "description", "price_min", "price_max",
}
V1_MOBILE_EVENT_KEYS = {
    "id", "code", "name", "venue", "starts_at", "status", "seat_zone_count",
    "available_seats", "price_min",
}
DESKTOP_ZONE_KEYS = {
    "id", "event_id", "code", "section", "available", "row_label", "seat_from",
    "seat_to", "total", "price_minor", "currency", "notes",
}
MOBILE_ZONE_KEYS = {"id", "event_id", "code", "section", "available", "price_minor", "currency"}
WEB_ZONE_KEYS = {
    "id", "event_id", "code", "section", "available", "row_label", "seat_from",
    "seat_to", "total", "price_minor", "currency",
}
V1_DESKTOP_ZONE_KEYS = {
    "id", "event_id", "code", "section", "available", "row_label", "seat_from",
    "seat_to", "total", "price", "notes",
}
V1_MOBILE_ZONE_KEYS = {"id", "event_id", "code", "section", "available", "price"}
V1_WEB_ZONE_KEYS = {
    "id", "event_id", "code", "section", "available", "row_label", "seat_from",
    "seat_to", "total", "price",
}
EVENT_PAGE_KEYS = {"items", "next_cursor", "limit", "total", "client", "api_version"}
ZONE_PAGE_KEYS = EVENT_PAGE_KEYS | {"event_id"}
HOLD_KEYS = {
    "id", "hold_code", "event_id", "zone_id", "quantity", "status", "remaining",
    "client_type", "created_at", "api_version",
}


def register(test_id: str, title: str, group: str):
    def decorator(function: Callable[[Harness], None]):
        TESTS.append(TestCase(test_id, title, group, function))
        return function

    return decorator


def query(path: str, **params: Any) -> str:
    if not params:
        return path
    from urllib.parse import urlencode

    return path + "?" + urlencode({key: value for key, value in params.items() if value is not None})


def assert_status(response: Response, expected: int, context: str = "") -> None:
    assert response.status == expected, (
        f"{context}: status={response.status}, want {expected}; body={response.text()[:500]}"
    )


def assert_exact_keys(item: Any, expected: set[str], context: str = "") -> None:
    assert isinstance(item, dict), f"{context}: expected dict, got {type(item).__name__}"
    assert set(item) == expected, f"{context}: keys={sorted(item)} want={sorted(expected)}"


def assert_error_shape(response: Response, context: str = "") -> dict[str, Any]:
    payload = response.json()
    assert isinstance(payload, dict), f"{context}: error body is not an object"
    error = payload.get("error")
    assert isinstance(error, dict), f"{context}: missing unified error object"
    assert isinstance(error.get("code"), str) and error["code"], (
        f"{context}: error.code must be a non-empty string"
    )
    assert isinstance(error.get("message"), str) and error["message"], (
        f"{context}: error.message must be a non-empty string"
    )
    return error


def sqlite_counts(path: Path) -> dict[str, int]:
    connection = sqlite3.connect(path)
    try:
        tables = ["events", "seat_zones", "client_configs", "holds"]
        return {
            table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in tables
        }
    finally:
        connection.close()


def run_all(harness: Harness, selected: list[str] | None = None) -> tuple[int, dict[str, Any]]:
    results: list[dict[str, Any]] = []
    passed = failed = 0
    for test in TESTS:
        if selected and not any(token in test.id for token in selected):
            continue
        started = time.perf_counter()
        print(f"RUN  {test.id}  {test.title}", flush=True)
        try:
            test.function(harness)
        except Exception:
            failed += 1
            detail = traceback.format_exc()
            package_root = Path(__file__).resolve().parent.parent
            detail = detail.replace(str(package_root), "<REPO>")
            results.append(
                {
                    "id": test.id,
                    "title": test.title,
                    "group": test.group,
                    "status": "failed",
                    "seconds": round(time.perf_counter() - started, 3),
                    "detail": detail,
                }
            )
            print(f"FAIL {test.id}  {test.title}", flush=True)
            print(detail, flush=True)
        else:
            passed += 1
            results.append(
                {
                    "id": test.id,
                    "title": test.title,
                    "group": test.group,
                    "status": "passed",
                    "seconds": round(time.perf_counter() - started, 3),
                }
            )
            print(f"PASS {test.id}  {test.title}", flush=True)
    summary = {"passed": passed, "failed": failed, "total_run": passed + failed, "tests": results}
    print(f"SUMMARY passed={passed} failed={failed} total_run={passed + failed}", flush=True)
    return (1 if failed else 0), summary
