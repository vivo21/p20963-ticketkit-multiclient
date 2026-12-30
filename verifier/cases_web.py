from __future__ import annotations

from harness import (
    DESKTOP_EVENT_KEYS,
    EVENT_PAGE_KEYS,
    HOLD_KEYS,
    WEB_ZONE_KEYS,
    ZONE_PAGE_KEYS,
    assert_exact_keys,
    assert_status,
    register,
)

WEB_ORIGIN = "https://tickets.example.test"


@register("w01_web_event_contract_and_cors", "Web 端事件读取：完整字段与 CORS 响应头", "web")
def w01(h):
    with h.server() as client:
        response = client.get(
            "/api/v1/events?limit=3",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(response, 200, "web events")
        assert response.header("X-Client-Type") == "web"
        assert response.header("X-API-Version") == "v2"
        payload = response.json()
        assert_exact_keys(payload, EVENT_PAGE_KEYS, "web events page")
        assert payload["client"] == "web" and payload["api_version"] == "v2"
        assert len(payload["items"]) == 3 and payload["total"] == 30
        assert all(set(item) == DESKTOP_EVENT_KEYS for item in payload["items"])
        assert response.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        expose = response.header("Access-Control-Expose-Headers")
        for token in ("ETag", "X-API-Version", "X-Client-Type"):
            assert token in expose, expose
        vary = {token.strip() for token in response.header("Vary").split(",")}
        assert {"X-Client-Type", "X-API-Version", "Origin"} <= vary, vary

        default_events = client.get(
            "/api/v1/events",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(default_events, 200, "web default event limit")
        assert default_events.json()["limit"] == 25
        assert len(default_events.json()["items"]) == 25

        zones = client.get(
            "/api/v1/events/1/seat-zones?limit=3",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(zones, 200, "web v2 seat zones")
        assert zones.header("X-Client-Type") == "web"
        assert zones.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        zone_payload = zones.json()
        assert_exact_keys(zone_payload, ZONE_PAGE_KEYS, "web v2 zone page")
        assert zone_payload["client"] == "web" and zone_payload["api_version"] == "v2"
        assert zone_payload["event_id"] == 1 and zone_payload["total"] == 400
        assert zone_payload["limit"] == 3 and len(zone_payload["items"]) == 3
        assert all(set(item) == WEB_ZONE_KEYS for item in zone_payload["items"])
        first_zone = zone_payload["items"][0]
        assert "notes" not in first_zone
        assert first_zone["row_label"] and first_zone["price_minor"] > 0
        assert first_zone["currency"] == "CNY"

        default_zones = client.get(
            "/api/v1/events/1/seat-zones",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(default_zones, 200, "web default zone limit")
        assert default_zones.json()["limit"] == 25
        assert len(default_zones.json()["items"]) == 25


@register("w02_web_preflight_get", "Web 端 GET 预检：204、方法、允许头与缓存时长", "web")
def w02(h):
    with h.server() as client:
        response = client.options(
            "/api/v1/events",
            headers={
                "Origin": WEB_ORIGIN,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Client-Type, X-API-Version, If-None-Match",
            },
        )
        assert_status(response, 204, "web preflight get")
        assert response.body == b""
        assert response.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        methods = {token.strip().upper() for token in response.header("Access-Control-Allow-Methods").split(",")}
        assert {"GET", "POST", "OPTIONS"} <= methods, methods
        allowed = response.header("Access-Control-Allow-Headers")
        for header in ("X-Client-Type", "X-API-Version", "If-None-Match", "Idempotency-Key", "Content-Type", "Origin"):
            assert header in allowed, allowed
        assert response.header("Access-Control-Max-Age") == "600"
        vary = {token.strip() for token in response.header("Vary").split(",")}
        assert {"Origin", "Access-Control-Request-Method", "Access-Control-Request-Headers"} <= vary


@register("w03_web_preflight_post_and_origin_guard", "Web 端 POST 预检与非法 Origin 拒绝", "web")
def w03(h):
    with h.server() as client:
        accepted = client.options(
            "/api/v1/holds",
            headers={
                "Origin": WEB_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-Client-Type, X-API-Version, Idempotency-Key, Content-Type",
            },
        )
        assert_status(accepted, 204, "web preflight post")
        assert accepted.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        assert "POST" in accepted.header("Access-Control-Allow-Methods")
        denied = client.options(
            "/api/v1/holds",
            headers={
                "Origin": "https://evil.example.test",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert_status(denied, 403, "denied preflight")
        assert denied.json()["error"]["code"] == "cors_origin_denied"
        assert denied.header("Access-Control-Allow-Origin") == ""
        missing_origin = client.options(
            "/api/v1/events",
            headers={"Access-Control-Request-Method": "GET"},
        )
        assert_status(missing_origin, 400, "missing preflight origin")
        assert missing_origin.json()["error"]["code"] == "cors_origin_required"
        bad_method = client.options(
            "/api/v1/events",
            headers={
                "Origin": WEB_ORIGIN,
                "Access-Control-Request-Method": "DELETE",
            },
        )
        assert_status(bad_method, 403, "preflight bad method")
        assert bad_method.json()["error"]["code"] == "cors_method_denied"


@register("w04_web_hold_post_cors", "Web 端提交 hold：CORS 与 hold 返回结构", "web")
def w04(h):
    with h.server() as client:
        missing_key = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 1},
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(missing_key, 400, "missing idempotency key")
        assert missing_key.json()["error"]["code"] == "missing_idempotency_key"
        long_key = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "k" * 129,
            },
        )
        assert_status(long_key, 400, "long idempotency key")
        assert long_key.json()["error"]["code"] == "invalid_idempotency_key"
        raw_body = b'{"event_id":'
        bad_json = client.post(
            "/api/v1/holds",
            raw_body=raw_body,
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "bad-json",
                "Content-Type": "application/json",
            },
        )
        assert_status(bad_json, 400, "invalid hold json")
        assert bad_json.json()["error"]["code"] == "invalid_json"
        extra_json = client.post(
            "/api/v1/holds",
            raw_body=b'{"event_id":1,"zone_id":1,"quantity":1}{"event_id":2}',
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "extra-json",
                "Content-Type": "application/json",
            },
        )
        assert_status(extra_json, 400, "extra hold json value")
        assert extra_json.json()["error"]["code"] == "invalid_json"
        unknown_field = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 1, "extra": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "unknown-field",
            },
        )
        assert_status(unknown_field, 400, "unknown hold field")
        assert unknown_field.json()["error"]["code"] == "invalid_json"
        validation_bodies = (
            ({}, "missing all hold fields"),
            ({"zone_id": 1, "quantity": 1}, "missing event_id"),
            ({"event_id": 1, "zone_id": 1}, "missing quantity"),
            ({"event_id": "1", "zone_id": 1, "quantity": 1}, "string event_id"),
            ({"event_id": 1, "zone_id": 1, "quantity": 1.5}, "fractional quantity"),
            ({"event_id": 1, "zone_id": None, "quantity": 1}, "null zone_id"),
            ({"event_id": 0, "zone_id": 1, "quantity": 1}, "non-positive event_id"),
            ({"event_id": 1, "zone_id": -1, "quantity": 1}, "negative zone_id"),
        )
        for index, (body, label) in enumerate(validation_bodies):
            invalid = client.post(
                "/api/v1/holds",
                json_body=body,
                headers={
                    "X-Client-Type": "web",
                    "Origin": WEB_ORIGIN,
                    "Idempotency-Key": f"hold-validation-{index}",
                },
            )
            assert_status(invalid, 422, label)
            assert invalid.json()["error"]["code"] == "validation_error"
        for index, quantity in enumerate((0, 21)):
            invalid_quantity = client.post(
                "/api/v1/holds",
                json_body={"event_id": 1, "zone_id": 1, "quantity": quantity},
                headers={
                    "X-Client-Type": "web",
                    "Origin": WEB_ORIGIN,
                    "Idempotency-Key": f"invalid-quantity-{index}",
                },
            )
            assert_status(invalid_quantity, 422, "invalid quantity")
            assert invalid_quantity.json()["error"]["code"] == "validation_error"
        unknown_event = client.post(
            "/api/v1/holds",
            json_body={"event_id": 999, "zone_id": 1, "quantity": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "unknown-event",
            },
        )
        assert_status(unknown_event, 404, "unknown hold event")
        assert unknown_event.json()["error"]["code"] == "not_found"
        unknown_zone = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 999999, "quantity": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "unknown-zone",
            },
        )
        assert_status(unknown_zone, 404, "unknown hold zone")
        assert unknown_zone.json()["error"]["code"] == "not_found"
        mismatch = client.post(
            "/api/v1/holds",
            json_body={"event_id": 2, "zone_id": 1, "quantity": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "zone-event-mismatch",
            },
        )
        assert_status(mismatch, 422, "zone event mismatch")
        assert mismatch.json()["error"]["code"] == "validation_error"

        response = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 1},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "web-hold-1",
            },
        )
        assert_status(response, 201, "web hold")
        payload = response.json()
        assert_exact_keys(payload, HOLD_KEYS, "web hold")
        assert payload["client_type"] == "web" and payload["api_version"] == "v2"
        assert payload["status"] == "held" and payload["quantity"] == 1
        assert payload["remaining"] >= 0
        assert payload["created_at"].endswith("Z")
        assert response.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        assert response.header("X-Client-Type") == "web"
        assert "ETag" in response.header("Access-Control-Expose-Headers")
        assert "no-store" in response.header("Cache-Control")
        assert response.header("ETag") == ""
        assert response.header("Location")
        assert response.header("X-API-Version") == "v2"

        conflict = client.post(
            "/api/v1/holds",
            json_body={"event_id": 1, "zone_id": 1, "quantity": 2},
            headers={
                "X-Client-Type": "web",
                "Origin": WEB_ORIGIN,
                "Idempotency-Key": "web-hold-1",
            },
        )
        assert_status(conflict, 409, "same key different hold")
        assert conflict.json()["error"]["code"] == "idempotency_conflict"


@register("w05_web_disallowed_origin_get", "Web 端非法 Origin 的 GET 被拒绝且不带 CORS 放行头", "web")
def w05(h):
    with h.server() as client:
        denied = client.get(
            "/api/v1/events?limit=1",
            headers={"X-Client-Type": "web", "Origin": "https://evil.example.test"},
        )
        assert_status(denied, 403, "web denied get")
        assert denied.json()["error"]["code"] == "cors_origin_denied"
        assert denied.header("Access-Control-Allow-Origin") == ""
        allowed = client.get(
            "/api/v1/events?limit=1",
            headers={"X-Client-Type": "web", "Origin": WEB_ORIGIN},
        )
        assert_status(allowed, 200, "web allowed get")
        assert allowed.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        non_web = client.get(
            "/api/v1/events?limit=1",
            headers={"X-Client-Type": "desktop", "Origin": WEB_ORIGIN},
        )
        assert_status(non_web, 200, "desktop ignores web origin")
        assert non_web.header("Access-Control-Allow-Origin") == ""
