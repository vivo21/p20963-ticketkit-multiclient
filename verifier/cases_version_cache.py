from __future__ import annotations

import re

from harness import (
    DESKTOP_EVENT_KEYS,
    V1_DESKTOP_EVENT_KEYS,
    V1_DESKTOP_ZONE_KEYS,
    V1_MOBILE_ZONE_KEYS,
    V1_WEB_ZONE_KEYS,
    assert_exact_keys,
    assert_status,
    register,
)

WEB_ORIGIN = "https://tickets.example.test"


def format_cents(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


@register("v01_default_and_explicit_v2", "版本缺省与显式 v2 协商", "version")
def v01(h):
    with h.server() as client:
        default = client.get(
            "/api/v1/events?limit=2", headers={"X-Client-Type": "desktop"}
        )
        assert_status(default, 200, "default version")
        assert default.header("X-API-Version") == "v2"
        payload = default.json()
        assert payload["api_version"] == "v2"
        assert all(set(item) == DESKTOP_EVENT_KEYS for item in payload["items"])

        explicit = client.get(
            "/api/v1/events?limit=2",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v2"},
        )
        assert_status(explicit, 200, "explicit version")
        assert explicit.header("X-API-Version") == "v2"
        assert explicit.json() == payload


@register("v02_v1_event_downgrade", "v1 事件结构：价格字符串与 v2 数值一致", "version")
def v02(h):
    with h.server() as client:
        v1 = client.get(
            "/api/v1/events?limit=3",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v1"},
        )
        assert_status(v1, 200, "v1 events")
        assert v1.header("X-API-Version") == "v1"
        payload = v1.json()
        assert payload["api_version"] == "v1"
        assert all(set(item) == V1_DESKTOP_EVENT_KEYS for item in payload["items"])
        v2 = client.get(
            "/api/v1/events?limit=3",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v2"},
        )
        assert_status(v2, 200, "v2 events comparison")
        v2_items = v2.json()["items"]
        for old, new in zip(payload["items"], v2_items):
            assert old["price_min"] == format_cents(new["price_min_minor"])
            assert old["price_max"] == format_cents(new["price_max_minor"])
            assert "currency" not in old and "price_min_minor" not in old


@register("v03_v1_seat_zone_downgrade", "v1 座位区结构：桌面与移动端价格字符串一致", "version")
def v03(h):
    with h.server() as client:
        desktop_v1 = client.get(
            "/api/v1/events/1/seat-zones?limit=2",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v1"},
        )
        assert_status(desktop_v1, 200, "desktop v1 zones")
        assert desktop_v1.header("X-API-Version") == "v1"
        desktop_v2 = client.get(
            "/api/v1/events/1/seat-zones?limit=2",
            headers={"X-Client-Type": "desktop", "X-API-Version": "v2"},
        )
        assert_status(desktop_v2, 200, "desktop v2 zones")
        for old, new in zip(desktop_v1.json()["items"], desktop_v2.json()["items"]):
            assert set(old) == V1_DESKTOP_ZONE_KEYS
            assert old["price"] == format_cents(new["price_minor"])
            assert "currency" not in old

        mobile_v1 = client.get(
            "/api/v1/events/1/seat-zones?limit=2",
            headers={"X-Client-Type": "mobile", "X-API-Version": "v1"},
        )
        assert_status(mobile_v1, 200, "mobile v1 zones")
        assert len(mobile_v1.body) <= 4096
        assert all(set(item) == V1_MOBILE_ZONE_KEYS for item in mobile_v1.json()["items"])
        for old, new in zip(mobile_v1.json()["items"], desktop_v2.json()["items"]):
            assert old["price"] == format_cents(new["price_minor"])
            assert "price_minor" not in old and "currency" not in old

        web_v1 = client.get(
            "/api/v1/events/1/seat-zones?limit=2",
            headers={
                "X-Client-Type": "web",
                "X-API-Version": "v1",
                "Origin": WEB_ORIGIN,
            },
        )
        assert_status(web_v1, 200, "web v1 zones")
        assert web_v1.header("X-API-Version") == "v1"
        assert web_v1.header("X-Client-Type") == "web"
        web_items = web_v1.json()["items"]
        assert all(set(item) == V1_WEB_ZONE_KEYS for item in web_items)
        for old, new in zip(web_items, desktop_v2.json()["items"]):
            assert old["price"] == format_cents(new["price_minor"])
            assert "notes" not in old and "currency" not in old and "price_minor" not in old


@register("v04_unsupported_version", "未知 API 版本返回 400 与 supported 列表", "version")
def v04(h):
    with h.server() as client:
        for path, version in (
            ("/api/v1/events?limit=1", "v3"),
            ("/api/v1/events?limit=1", "2"),
            ("/api/v1/events/1/seat-zones?limit=1", "v9"),
        ):
            response = client.get(
                path,
                headers={"X-Client-Type": "desktop", "X-API-Version": version},
            )
            assert_status(response, 400, version)
            error = response.json()["error"]
            assert error["code"] == "unsupported_api_version"
            assert error.get("supported") == ["v1", "v2"]


@register("c01_web_etag_304", "Web 强 ETag、304 空体、CORS 保留与弱比较", "cache")
def c01(h):
    with h.server() as client:
        response = client.get(
            "/api/v1/events?limit=3",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(response, 200, "web etag get")
        assert response.header("X-Client-Type") == "web"
        etag = response.header("ETag")
        assert re.fullmatch(r'"[0-9a-f]{64}"', etag), etag
        cache_control = response.header("Cache-Control").lower()
        assert "private" in cache_control and "max-age=0" in cache_control and "must-revalidate" in cache_control
        vary = {token.strip() for token in response.header("Vary").split(",")}
        assert {"X-Client-Type", "X-API-Version", "Origin"} <= vary

        not_modified = client.get(
            "/api/v1/events?limit=3",
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "If-None-Match": etag,
            },
        )
        assert_status(not_modified, 304, "web 304")
        assert not_modified.body == b""
        assert not_modified.header("ETag") == etag
        assert not_modified.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        assert not_modified.header("X-Client-Type") == "web"
        assert not_modified.header("X-API-Version") == "v2"

        weak = client.get(
            "/api/v1/events?limit=3",
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "If-None-Match": "W/" + etag,
            },
        )
        assert_status(weak, 304, "web weak 304")


@register("c02_client_version_etag_isolation", "客户端与版本的 ETag 隔离、旧 ETag 不复用", "cache")
def c02(h):
    with h.server() as client:
        def events(client_type: str, version: str, extra: dict | None = None) -> str:
            headers = {"X-Client-Type": client_type, "X-API-Version": version}
            if client_type == "web":
                headers["Origin"] = WEB_ORIGIN
            headers.update(extra or {})
            response = client.get("/api/v1/events?limit=1", headers=headers)
            assert_status(response, 200, f"events {client_type} {version}")
            etag = response.header("ETag")
            assert etag
            return etag

        tags = {
            "desktop_v2": events("desktop", "v2"),
            "mobile_v2": events("mobile", "v2"),
            "web_v2": events("web", "v2"),
            "desktop_v1": events("desktop", "v1"),
            "mobile_v1": events("mobile", "v1"),
            "web_v1": events("web", "v1"),
        }
        assert len(set(tags.values())) == 6, tags
        mobile_stale = client.get(
            "/api/v1/events?limit=1",
            headers={
                "X-Client-Type": "mobile",
                "X-API-Version": "v2",
                "If-None-Match": tags["desktop_v2"],
            },
        )
        assert_status(mobile_stale, 200, "desktop etag with mobile")
        v1_stale = client.get(
            "/api/v1/events?limit=1",
            headers={
                "X-Client-Type": "desktop",
                "X-API-Version": "v1",
                "If-None-Match": tags["desktop_v2"],
            },
        )
        assert_status(v1_stale, 200, "v2 etag with v1")

        def zones(client_type: str, version: str) -> str:
            headers = {"X-Client-Type": client_type, "X-API-Version": version}
            if client_type == "web":
                headers["Origin"] = WEB_ORIGIN
            response = client.get("/api/v1/events/1/seat-zones?limit=1", headers=headers)
            assert_status(response, 200, f"zones {client_type} {version}")
            etag = response.header("ETag")
            assert etag
            return etag

        zone_tags = {
            "desktop_v2": zones("desktop", "v2"),
            "mobile_v2": zones("mobile", "v2"),
            "web_v2": zones("web", "v2"),
            "desktop_v1": zones("desktop", "v1"),
            "mobile_v1": zones("mobile", "v1"),
            "web_v1": zones("web", "v1"),
        }
        assert len(set(zone_tags.values())) == 6, zone_tags
        for client_type, version, stale_tag in (
            ("web", "v1", zone_tags["web_v2"]),
            ("web", "v2", zone_tags["web_v1"]),
            ("mobile", "v2", zone_tags["web_v2"]),
        ):
            headers = {
                "X-Client-Type": client_type,
                "X-API-Version": version,
                "If-None-Match": stale_tag,
            }
            if client_type == "web":
                headers["Origin"] = WEB_ORIGIN
            stale = client.get("/api/v1/events/1/seat-zones?limit=1", headers=headers)
            assert_status(stale, 200, f"stale zone etag {client_type} {version}")


@register("c03_etag_invalidation_after_hold", "hold 后座位区与事件 ETag 失效并反映余量", "cache")
def c03(h):
    with h.server() as client:
        zone_before = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "desktop"},
        )
        assert_status(zone_before, 200, "zone before hold")
        old_zone_etag = zone_before.header("ETag")
        old_available = zone_before.json()["items"][0]["available"]

        event_before = client.get(
            "/api/v1/events?limit=1", headers={"X-Client-Type": "desktop"}
        )
        assert_status(event_before, 200, "event before hold")
        old_event_etag = event_before.header("ETag")
        old_event_available = event_before.json()["items"][0]["available_seats"]

        hold = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 1},
            headers={"X-Client-Type": "desktop", "Idempotency-Key": "cache-hold-1"},
        )
        assert_status(hold, 201, "hold for invalidation")

        zone_after = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={
                "X-Client-Type": "desktop",
                "If-None-Match": old_zone_etag,
            },
        )
        assert_status(zone_after, 200, "zone changed")
        new_zone_etag = zone_after.header("ETag")
        assert new_zone_etag and new_zone_etag != old_zone_etag
        assert zone_after.json()["items"][0]["available"] == old_available - 1

        event_after = client.get(
            "/api/v1/events?limit=1",
            headers={
                "X-Client-Type": "desktop",
                "If-None-Match": old_event_etag,
            },
        )
        assert_status(event_after, 200, "event changed")
        new_event_etag = event_after.header("ETag")
        assert new_event_etag and new_event_etag != old_event_etag
        assert event_after.json()["items"][0]["available_seats"] == old_event_available - 1
