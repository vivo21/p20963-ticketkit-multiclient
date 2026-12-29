from __future__ import annotations

from harness import (
    DESKTOP_EVENT_KEYS,
    EVENT_PAGE_KEYS,
    HOLD_KEYS,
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
        for header in ("X-Client-Type", "X-API-Version", "If-None-Match", "Idempotency-Key", "Content-Type"):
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


@register("w04_web_hold_post_cors", "Web 端提交 hold：CORS 与 hold 返回结构", "web")
def w04(h):
    with h.server() as client:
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
        assert response.header("Access-Control-Allow-Origin") == WEB_ORIGIN
        assert "ETag" in response.header("Access-Control-Expose-Headers")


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
