from __future__ import annotations

from harness import (
    EVENT_PAGE_KEYS,
    MOBILE_EVENT_KEYS,
    MOBILE_ZONE_KEYS,
    V1_MOBILE_EVENT_KEYS,
    V1_MOBILE_ZONE_KEYS,
    ZONE_PAGE_KEYS,
    assert_exact_keys,
    assert_status,
    query,
    register,
)

WEB_ORIGIN = "https://tickets.example.test"


@register("m01_mobile_event_summary", "移动端事件摘要：裁剪字段、页上限与 4096 字节预算", "mobile")
def m01(h):
    with h.server() as client:
        summary = client.get(
            "/api/v1/events?limit=50",
            headers={"X-Client-Type": "mobile"},
        )
        assert_status(summary, 200, "mobile events")
        assert summary.header("X-Client-Type") == "mobile"
        assert summary.header("X-API-Version") == "v2"
        assert len(summary.body) <= 4096, len(summary.body)
        payload = summary.json()
        assert_exact_keys(payload, EVENT_PAGE_KEYS, "mobile events page")
        assert payload["client"] == "mobile" and payload["api_version"] == "v2"
        assert 1 <= payload["limit"] <= 10 and len(payload["items"]) <= payload["limit"]
        assert payload["total"] == 30
        items = payload["items"]
        assert len(items) == 10
        assert all(set(item) == MOBILE_EVENT_KEYS for item in items)
        first_mobile = items[0]
        assert "description" not in first_mobile and "price_max_minor" not in first_mobile

        desktop = client.get(
            "/api/v1/events?limit=1", headers={"X-Client-Type": "desktop"}
        )
        assert_status(desktop, 200, "desktop comparison")
        first_desktop = desktop.json()["items"][0]
        for key in ("id", "code", "name", "venue", "starts_at", "status", "seat_zone_count", "available_seats", "price_min_minor", "currency"):
            assert first_mobile[key] == first_desktop[key], key

        default_events = client.get(
            "/api/v1/events", headers={"X-Client-Type": "mobile"}
        )
        assert_status(default_events, 200, "mobile default event limit")
        assert default_events.json()["limit"] == 10
        assert len(default_events.json()["items"]) == 10


@register("m02_mobile_zone_summary", "移动端座位区摘要：裁剪字段、页上限与字节预算", "mobile")
def m02(h):
    with h.server() as client:
        summary = client.get(
            "/api/v1/events/1/seat-zones?limit=50",
            headers={"X-Client-Type": "mobile"},
        )
        assert_status(summary, 200, "mobile zones")
        assert summary.header("X-Client-Type") == "mobile"
        assert len(summary.body) <= 4096, len(summary.body)
        payload = summary.json()
        assert_exact_keys(payload, ZONE_PAGE_KEYS, "mobile zone page")
        assert payload["client"] == "mobile" and payload["api_version"] == "v2"
        assert 1 <= payload["limit"] <= 10 and len(payload["items"]) <= payload["limit"]
        assert payload["total"] == 400 and payload["event_id"] == 1
        items = payload["items"]
        assert len(items) == 10
        assert all(set(item) == MOBILE_ZONE_KEYS for item in items)
        first_mobile = items[0]
        for excluded in ("row_label", "seat_from", "seat_to", "total", "notes"):
            assert excluded not in first_mobile, excluded

        desktop = client.get(
            "/api/v1/events/1/seat-zones?limit=1",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(desktop, 200, "desktop zone comparison")
        first_desktop = desktop.json()["items"][0]
        for key in ("id", "event_id", "code", "section", "available", "price_minor", "currency"):
            assert first_mobile[key] == first_desktop[key], key

        default_zones = client.get(
            "/api/v1/events/1/seat-zones", headers={"X-Client-Type": "mobile"}
        )
        assert_status(default_zones, 200, "mobile default zone limit")
        assert len(default_zones.body) <= 4096
        assert default_zones.json()["limit"] == 10
        assert len(default_zones.json()["items"]) == 10


@register("m03_three_client_cursor_consistency", "桌面/手机/Web 同 limit 游标与 ID 序列一致", "mobile")
def m03(h):
    with h.server() as client:
        per_client = {}
        for client_type in ("desktop", "mobile", "web"):
            headers = {"X-Client-Type": client_type}
            if client_type == "web":
                headers["Origin"] = WEB_ORIGIN
            pages = []
            cursor = None
            for _ in range(12):
                response = client.get(
                    query("/api/v1/events", limit=5, cursor=cursor), headers=headers
                )
                assert_status(response, 200, f"{client_type} events")
                payload = response.json()
                assert payload["client"] == client_type
                pages.append(([item["id"] for item in payload["items"]], payload["next_cursor"]))
                cursor = payload["next_cursor"]
                if cursor is None:
                    break
            per_client[client_type] = pages
        assert per_client["desktop"] == per_client["mobile"] == per_client["web"]
        assert [item for page in per_client["desktop"] for item in page[0]] == list(range(1, 31))

        v1_pages = []
        cursor = None
        for _ in range(12):
            response = client.get(
                query("/api/v1/events", limit=5, cursor=cursor),
                headers={"X-Client-Type": "desktop", "X-API-Version": "v1"},
            )
            assert_status(response, 200, "desktop v1 events")
            payload = response.json()
            v1_pages.append(([item["id"] for item in payload["items"]], payload["next_cursor"]))
            cursor = payload["next_cursor"]
            if cursor is None:
                break
        assert v1_pages == per_client["desktop"]

        zone_tokens = {}
        for client_type in ("desktop", "mobile", "web"):
            headers = {"X-Client-Type": client_type}
            if client_type == "web":
                headers["Origin"] = WEB_ORIGIN
            response = client.get(
                "/api/v1/events/1/seat-zones?limit=3", headers=headers
            )
            assert_status(response, 200, f"{client_type} zones")
            payload = response.json()
            assert [item["id"] for item in payload["items"]] == [1, 2, 3]
            zone_tokens[client_type] = payload["next_cursor"]
        assert len(set(zone_tokens.values())) == 1 and zone_tokens["desktop"] is not None


@register("m04_mobile_v1_summary", "移动端 v1 降级摘要：价格字符串、字节预算与字段集合", "mobile")
def m04(h):
    with h.server() as client:
        events = client.get(
            "/api/v1/events?limit=50",
            headers={"X-Client-Type": "mobile", "X-API-Version": "v1"},
        )
        assert_status(events, 200, "mobile v1 events")
        assert len(events.body) <= 4096
        assert events.header("X-API-Version") == "v1"
        event_payload = events.json()
        assert event_payload["api_version"] == "v1" and event_payload["client"] == "mobile"
        assert event_payload["limit"] <= 10
        assert all(set(item) == V1_MOBILE_EVENT_KEYS for item in event_payload["items"])
        first = event_payload["items"][0]
        assert first["price_min"].count(".") == 1 and len(first["price_min"].split(".")[1]) == 2
        assert "currency" not in first and "price_min_minor" not in first

        zones = client.get(
            "/api/v1/events/1/seat-zones?limit=50",
            headers={"X-Client-Type": "mobile", "X-API-Version": "v1"},
        )
        assert_status(zones, 200, "mobile v1 zones")
        assert len(zones.body) <= 4096
        assert zones.header("X-API-Version") == "v1"
        zone_payload = zones.json()
        assert all(set(item) == V1_MOBILE_ZONE_KEYS for item in zone_payload["items"])
        first_zone = zone_payload["items"][0]
        assert first_zone["price"].count(".") == 1 and len(first_zone["price"].split(".")[1]) == 2
        assert "currency" not in first_zone and "price_minor" not in first_zone


@register("m05_mobile_all_pages_budget", "移动端完整翻页每页均不超 4096 字节", "mobile")
def m05(h):
    with h.server() as client:
        event_ids = []
        cursor = None
        for _ in range(12):
            response = client.get(
                query("/api/v1/events", limit=50, cursor=cursor),
                headers={"X-Client-Type": "mobile"},
            )
            assert_status(response, 200, "mobile event page")
            assert len(response.body) <= 4096, len(response.body)
            payload = response.json()
            assert payload["limit"] <= 10
            assert all(set(item) == MOBILE_EVENT_KEYS for item in payload["items"])
            event_ids.extend(item["id"] for item in payload["items"])
            cursor = payload["next_cursor"]
            if cursor is None:
                break
        else:
            raise AssertionError("mobile event pages did not terminate")
        assert event_ids == list(range(1, 31))

        zone_ids = []
        cursor = None
        for page_number in range(60):
            response = client.get(
                query("/api/v1/events/1/seat-zones", limit=50, cursor=cursor),
                headers={"X-Client-Type": "mobile"},
            )
            assert_status(response, 200, f"mobile zone page {page_number}")
            assert len(response.body) <= 4096, len(response.body)
            payload = response.json()
            assert payload["limit"] <= 10
            assert all(set(item) == MOBILE_ZONE_KEYS for item in payload["items"])
            zone_ids.extend(item["id"] for item in payload["items"])
            cursor = payload["next_cursor"]
            if cursor is None:
                break
        else:
            raise AssertionError("mobile zone pages did not terminate")
        assert zone_ids == list(range(1, 401))
