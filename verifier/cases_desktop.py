from __future__ import annotations

from datetime import datetime

from harness import (
    DESKTOP_EVENT_KEYS,
    DESKTOP_ZONE_KEYS,
    EVENT_PAGE_KEYS,
    ZONE_PAGE_KEYS,
    assert_error_shape,
    assert_exact_keys,
    assert_status,
    query,
    register,
)


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@register("d01_desktop_event_contract", "桌面端事件契约：全字段、排序与值域", "desktop")
def d01(h):
    with h.server() as client:
        response = client.get(
            "/api/v1/events?limit=5",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v2"},
        )
        assert_status(response, 200, "desktop events")
        assert response.header("X-Client-Type") == "desktop"
        assert response.header("X-API-Version") == "v2"
        payload = response.json()
        assert_exact_keys(payload, EVENT_PAGE_KEYS, "events page")
        assert payload["client"] == "desktop" and payload["api_version"] == "v2"
        assert payload["limit"] == 5 and payload["total"] == 30
        assert payload["next_cursor"] is not None
        items = payload["items"]
        assert len(items) == 5
        assert all(set(item) == DESKTOP_EVENT_KEYS for item in items)
        first = items[0]
        assert first["id"] == 1 and first["code"] == "EV-0001"
        assert first["seat_zone_count"] == 400 and first["available_seats"] > 0
        assert first["description"] and first["currency"] == "CNY"
        assert first["price_min_minor"] < first["price_max_minor"]
        keys = [(parse_time(item["starts_at"]), item["id"]) for item in items]
        assert keys == sorted(keys), keys


@register("d02_desktop_event_cursor", "桌面端事件游标完整滚动 30 场", "desktop")
def d02(h):
    with h.server() as client:
        collected = []
        cursor = None
        for page_number in range(20):
            response = client.get(
                query("/api/v1/events", limit=7, cursor=cursor),
                headers={"X-Client-Type": "desktop"},
            )
            assert_status(response, 200, f"desktop events page {page_number}")
            payload = response.json()
            assert_exact_keys(payload, EVENT_PAGE_KEYS, "desktop page")
            assert payload["client"] == "desktop" and payload["api_version"] == "v2"
            assert all(set(item) == DESKTOP_EVENT_KEYS for item in payload["items"])
            collected.extend(payload["items"])
            cursor = payload["next_cursor"]
            if cursor is None:
                break
        else:
            raise AssertionError("desktop event cursor did not terminate")
        ids = [item["id"] for item in collected]
        assert len(ids) == 30 and ids == list(range(1, 31)), ids
        assert len(set(ids)) == 30
        keys = [(parse_time(item["starts_at"]), item["id"]) for item in collected]
        assert keys == sorted(keys)


@register("d03_desktop_seat_zone_contract", "桌面端座位区契约：全字段与首屏", "desktop")
def d03(h):
    with h.server() as client:
        response = client.get(
            "/api/v1/events/1/seat-zones?limit=20",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(response, 200, "desktop seat zones")
        assert response.header("X-Client-Type") == "desktop"
        payload = response.json()
        assert_exact_keys(payload, ZONE_PAGE_KEYS, "zone page")
        assert payload["event_id"] == 1
        assert payload["client"] == "desktop" and payload["api_version"] == "v2"
        assert payload["limit"] == 20 and payload["total"] == 400
        items = payload["items"]
        assert len(items) == 20
        assert all(set(item) == DESKTOP_ZONE_KEYS for item in items)
        first = items[0]
        assert first["id"] == 1 and first["event_id"] == 1
        assert first["code"] == "EV-0001-Z-0001"
        assert first["row_label"] and first["notes"]
        assert 1 <= first["available"] <= first["total"] == 20
        assert 0 < first["price_minor"] and first["currency"] == "CNY"
        codes = [item["code"] for item in items]
        assert codes == sorted(codes)


@register("d04_desktop_seat_zone_cursor", "桌面端座位区游标完整滚动 400 个", "desktop")
def d04(h):
    with h.server() as client:
        collected = []
        cursor = None
        for page_number in range(20):
            response = client.get(
                query("/api/v1/events/1/seat-zones", limit=50, cursor=cursor),
                headers={"X-Client-Type": "desktop"},
            )
            assert_status(response, 200, f"desktop zone page {page_number}")
            payload = response.json()
            assert_exact_keys(payload, ZONE_PAGE_KEYS, "desktop zone page")
            assert payload["total"] == 400 and payload["event_id"] == 1
            assert all(set(item) == DESKTOP_ZONE_KEYS for item in payload["items"])
            collected.extend(payload["items"])
            cursor = payload["next_cursor"]
            if cursor is None:
                break
        else:
            raise AssertionError("desktop zone cursor did not terminate")
        ids = [item["id"] for item in collected]
        codes = [item["code"] for item in collected]
        assert len(ids) == 400 and len(set(ids)) == 400
        assert ids == list(range(1, 401)), (ids[:3], ids[-3:])
        assert codes == sorted(codes)
        assert codes[0] == "EV-0001-Z-0001" and codes[-1] == "EV-0001-Z-0400"


@register("d05_desktop_query_validation", "桌面端查询与客户端头错误路径", "desktop")
def d05(h):
    with h.server() as client:
        for path in (
            "/api/v1/events?limit=0",
            "/api/v1/events?limit=51",
            "/api/v1/events?limit=abc",
        ):
            response = client.get(path, headers={"X-Client-Type": "desktop"})
            assert_status(response, 400, path)
            assert_error_shape(response, path)
        bad_cursor = client.get(
            "/api/v1/events?cursor=not-a-cursor",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(bad_cursor, 400, "bad cursor")
        assert bad_cursor.json()["error"]["code"] == "invalid_cursor"
        missing_event = client.get(
            "/api/v1/events/999/seat-zones?limit=1",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(missing_event, 404, "missing event")
        invalid_client = client.get(
            "/api/v1/events?limit=1", headers={"X-Client-Type": "watch"}
        )
        assert_status(invalid_client, 400, "invalid client")
        assert invalid_client.json()["error"]["code"] == "invalid_client_type"

        default_client = client.get("/api/v1/events?limit=1")
        assert_status(default_client, 200, "default client")
        assert default_client.header("X-Client-Type") == "desktop"
        assert default_client.json()["client"] == "desktop"

        normalized = client.get(
            "/api/v1/events?limit=1", headers={"X-Client-Type": "  DeSkToP  "}
        )
        assert_status(normalized, 200, "normalized client")
        assert normalized.header("X-Client-Type") == "desktop"
        assert normalized.json()["client"] == "desktop"

        default_events = client.get(
            "/api/v1/events", headers={"X-Client-Type": "desktop"}
        )
        assert_status(default_events, 200, "desktop default limit")
        default_payload = default_events.json()
        assert default_payload["limit"] == 50 and len(default_payload["items"]) == 30
        default_zones = client.get(
            "/api/v1/events/1/seat-zones", headers={"X-Client-Type": "desktop"}
        )
        assert_status(default_zones, 200, "desktop default zone limit")
        default_zone_payload = default_zones.json()
        assert default_zone_payload["limit"] == 50 and len(default_zone_payload["items"]) == 50

        first_page = client.get(
            "/api/v1/events?limit=1", headers={"X-Client-Type": "desktop"}
        )
        assert_status(first_page, 200, "event cursor source")
        event_cursor = first_page.json()["next_cursor"]
        wrong_resource = client.get(
            query("/api/v1/events/1/seat-zones", limit=1, cursor=event_cursor),
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(wrong_resource, 400, "event cursor on zones")
        assert wrong_resource.json()["error"]["code"] == "invalid_cursor"

        zone_page = client.get(
            "/api/v1/events/1/seat-zones?limit=1",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(zone_page, 200, "zone cursor source")
        zone_cursor = zone_page.json()["next_cursor"]
        wrong_event = client.get(
            query("/api/v1/events/2/seat-zones", limit=1, cursor=zone_cursor),
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(wrong_event, 400, "zone cursor on another event")
        assert wrong_event.json()["error"]["code"] == "invalid_cursor"
