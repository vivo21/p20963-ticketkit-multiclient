from __future__ import annotations

import hashlib
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

from harness import (
    V1_MOBILE_EVENT_KEYS,
    assert_exact_keys,
    assert_status,
    register,
    sqlite_counts,
)


@register("r01_health_and_seed_counts", "健康检查与 seed_multiclient 固定种子计数", "regression")
def r01(h):
    db_path, stdout = h.run_seed(20261228)
    counts = sqlite_counts(db_path)
    assert counts == {"events": 30, "seat_zones": 12000, "client_configs": 3, "holds": 0}, counts
    assert "seed=20261228" in stdout, stdout

    second_path, second_stdout = h.run_seed(20261228)
    assert second_stdout == stdout
    assert sqlite_counts(second_path) == counts
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == hashlib.sha256(
        second_path.read_bytes()
    ).hexdigest(), "two fresh fixed-seed databases must be identical"

    connection = sqlite3.connect(second_path)
    try:
        connection.execute(
            """INSERT INTO holds
               (hold_code, idempotency_key, fingerprint, event_id, zone_id, quantity,
                status, client_type, remaining_after, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "H-DUMMY",
                "dummy-key",
                "v1:1:1:1",
                1,
                1,
                1,
                "held",
                "desktop",
                19,
                "2026-01-01T00:00:00Z",
            ),
        )
        connection.commit()
    finally:
        connection.close()
    assert sqlite_counts(second_path)["holds"] == 1
    reseeded_path, reseed_stdout = h.run_seed(20261228, db_path=second_path)
    assert reseeded_path == second_path and reseed_stdout == stdout
    assert sqlite_counts(second_path) == counts, "re-seeding must clear holds and reproduce counts"

    with h.server() as client:
        health = client.get("/healthz")
        assert_status(health, 200, "healthz")
        payload = health.json()
        assert payload["status"] == "ok" and payload["service"] == "ticketkit"


@register("r02_basic_event_list_regression", "基础事件列表：limit 20 返回 20/30 且 id 唯一", "regression")
def r02(h):
    with h.server() as client:
        response = client.get("/api/v1/events?limit=20")
        assert_status(response, 200, "basic events")
        payload = response.json()
        assert payload["total"] == 30
        assert len(payload["items"]) == 20
        ids = [item["id"] for item in payload["items"]]
        assert ids == list(range(1, 21))


@register("r03_v1_legacy_regression", "v1 旧客户端事件读取保持兼容", "regression")
def r03(h):
    with h.server() as client:
        response = client.get(
            "/api/v1/events?limit=5",
            headers={"X-Client-Type": "mobile", "X-API-Version": "v1"},
        )
        assert_status(response, 200, "legacy v1 mobile events")
        assert response.header("X-API-Version") == "v1"
        payload = response.json()
        assert payload["api_version"] == "v1"
        assert len(payload["items"]) == 5
        assert all(set(item) == V1_MOBILE_EVENT_KEYS for item in payload["items"])


@register("r04_hold_weak_retry_and_concurrency", "弱网同键重试只扣一次与多端并发不超卖", "regression")
def r04(h):
    db_path = h.fresh_db("restart")
    with h.server(db_path) as client:
        before = client.get(
            "/api/v1/events/1/seat-zones?limit=1",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(before, 200, "zone before retry")
        available_before = before.json()["items"][0]["available"]

        headers = {"X-Client-Type": "desktop", "Idempotency-Key": "weak-retry-1"}
        body = {"event_id": 1, "zone_id": 1, "quantity": 2}
        first = client.post("/api/v1/holds", json_body=body, headers=headers)
        assert_status(first, 201, "first hold")
        second = client.post("/api/v1/holds", json_body=body, headers=headers)
        assert_status(second, 201, "retry hold")
        assert second.body == first.body
        assert second.header("Idempotent-Replayed") == "true"
        assert not first.header("Idempotent-Replayed")
        assert second.json()["hold_code"] == first.json()["hold_code"]
        assert second.json()["remaining"] == available_before - 2

        after = client.get(
            "/api/v1/events/1/seat-zones?limit=1",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(after, 200, "zone after retry")
        assert after.json()["items"][0]["available"] == available_before - 2

        zones = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(zones, 200, "zones before concurrency")
        third = zones.json()["items"][2]
        same_key_available = int(third["available"])
        same_key_barrier = threading.Barrier(4)

        def same_key_worker(index: int):
            client_type = ("desktop", "mobile", "web")[index % 3]
            headers = {
                "X-Client-Type": client_type,
                "Idempotency-Key": "concurrent-same-key",
            }
            if client_type == "web":
                headers["Origin"] = "https://tickets.example.test"
            same_key_barrier.wait(timeout=10)
            return client.post(
                "/api/v1/holds",
                json_body={"event_id": 1, "zone_id": 3, "quantity": 1},
                headers=headers,
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            same_key_responses = list(pool.map(same_key_worker, range(4)))
        assert all(response.status == 201 for response in same_key_responses), [
            (response.status, response.text()[:120]) for response in same_key_responses
        ]
        assert len({response.body for response in same_key_responses}) == 1
        assert len({response.json()["hold_code"] for response in same_key_responses}) == 1
        assert sum(response.header("Idempotent-Replayed") == "true" for response in same_key_responses) == 3
        zone_three = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(zone_three, 200, "zone three after same-key concurrency")
        assert zone_three.json()["items"][2]["available"] == same_key_available - 1

        second = zones.json()["items"][1]
        quantity = int(second["available"])
        assert 1 <= quantity <= 20, quantity
        barrier = threading.Barrier(6)

        def worker(index: int):
            client_type = ("desktop", "mobile", "web")[index % 3]
            headers = {
                "X-Client-Type": client_type,
                "Idempotency-Key": f"concurrent-hold-{index}",
            }
            if client_type == "web":
                headers["Origin"] = "https://tickets.example.test"
            barrier.wait(timeout=10)
            return client.post(
                "/api/v1/holds",
                json_body={"event_id": 1, "zone_id": 2, "quantity": quantity},
                headers=headers,
            )

        with ThreadPoolExecutor(max_workers=6) as pool:
            responses = list(pool.map(worker, range(6)))
        created = [response for response in responses if response.status == 201]
        conflicted = [response for response in responses if response.status == 409]
        assert len(created) == 1, [(response.status, response.text()[:120]) for response in responses]
        assert len(conflicted) == 5, [response.status for response in responses]
        assert all(
            response.json()["error"]["code"] == "insufficient_availability"
            for response in conflicted
        )
        remaining = client.get(
            "/api/v1/events/1/seat-zones?limit=2",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(remaining, 200, "zone after concurrency")
        assert remaining.json()["items"][1]["available"] == 0

        final_zones = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(final_zones, 200, "final zones before restart")
        final_available = [item["available"] for item in final_zones.json()["items"]]
        first_hold_body = first.body

    with h.server(db_path) as client:
        restarted = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(restarted, 200, "zones after restart")
        assert [item["available"] for item in restarted.json()["items"]] == final_available
        replay = client.post("/api/v1/holds", json_body=body, headers=headers)
        assert_status(replay, 201, "same-key replay after restart")
        assert replay.body == first_hold_body
        assert replay.header("Idempotent-Replayed") == "true"
        after_replay = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(after_replay, 200, "zones after restart replay")
        assert [item["available"] for item in after_replay.json()["items"]] == final_available
