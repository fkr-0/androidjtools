"""Negative HTTP wire contract against the actual vendored FastAPI server.

Supplementary Python proof only. Does NOT execute Kotlin/OkHttp/JUnit.
"""
from __future__ import annotations

import pytest

from test_real_samplelib_sync_v1 import (CLIENT, INSTALL, PAIR_CODE, server, pair, headers, hello, pull)


def assert_detail(response, status, *, code=None, kind=None):
    assert response.status_code == status, (response.status_code, response.text[:300])
    payload = response.json()
    assert isinstance(payload.get("detail"), (dict, list)), payload
    if code:
        assert payload["detail"]["error"]["code"] == code
    if kind:
        assert payload["detail"]["type"] == kind
    return payload


def test_wrong_pairing_code_is_http_401(server):
    client, _ = server
    response = client.post("/v1/sync/pair", json={
        "type": "pairing_request", "client_id": CLIENT,
        "installation_id": INSTALL, "pairing_code": "not-the-code",
    })
    assert_detail(response, 401, code="pairing_rejected")
    assert "access_token" not in response.text


@pytest.mark.parametrize("authorization", [None, "Bearer invalid", "Basic not-a-token", "Bearer "])
def test_invalid_or_missing_authorization_is_http_401(server, authorization):
    client, _ = server
    kw = {"headers": {"Authorization": authorization}} if authorization is not None else {}
    response = client.post("/v1/sync/pull", json={
        "type": "pull_request", "protocol_version": "1", "cursor": None,
        "scopes": ["library"], "limit": 2,
    }, **kw)
    assert_detail(response, 401, code="auth_required")
    assert "not-a-token" not in response.text


def test_installation_identity_mismatch_is_http_401(server):
    client, _ = server
    token = pair(client)
    response = hello(client, token, installation="different-install")
    assert_detail(response, 401, code="auth_required")


@pytest.mark.parametrize("versions", [["2"], ["0", "2"]])
def test_protocol_426_preserves_nested_version_fields(server, versions):
    client, _ = server
    token = pair(client)
    detail = assert_detail(hello(client, token, versions=versions), 426, kind="hello_incompatible")["detail"]
    assert detail["requested_versions"] == versions
    assert "1" in detail["supported_versions"]


def test_cursor_integrity_error_is_http_409_with_generation(server):
    client, _ = server
    token = pair(client)
    detail = assert_detail(pull(client, token, cursor="invalid-cursor"), 409,
                           code="cursor_expired", kind="pull_cursor_expired")["detail"]
    assert detail["authority_generation"]


def test_cursor_scope_change_is_http_409(server):
    client, _ = server
    token = pair(client)
    cursor = pull(client, token).json()["next_cursor"]
    assert cursor
    assert_detail(pull(client, token, cursor=cursor, scopes=["analysis"]), 409,
                  code="cursor_expired")


def test_unknown_pull_scope_is_http_400(server):
    client, _ = server
    token = pair(client)
    response = pull(client, token, scopes=["nonexistent"])
    assert_detail(response, 400, code="unsupported_pull_scope")


@pytest.mark.parametrize("limit", [0, 501])
def test_invalid_page_limits_are_http_422(server, limit):
    client, _ = server
    token = pair(client)
    response = client.post("/v1/sync/pull", headers=headers(token), json={
        "type": "pull_request", "protocol_version": "1", "cursor": None,
        "scopes": ["library"], "limit": limit,
    })
    assert_detail(response, 422)


def test_unknown_receipt_returns_http_404(server):
    client, _ = server
    token = pair(client)
    response = client.get("/v1/sync/receipts/never-existing-mutation",
                          headers=headers(token))
    assert_detail(response, 404)


def test_unsupported_pull_protocol_returns_http_426(server):
    client, _ = server
    token = pair(client)
    response = client.post("/v1/sync/pull", headers=headers(token), json={
        "type": "pull_request", "protocol_version": "2", "cursor": None,
        "scopes": ["library"], "limit": 2,
    })
    assert_detail(response, 426)


def test_mutation_revision_conflict_is_receipt_not_http_409(server):
    from test_real_samplelib_sync_v1 import mutation, push
    client, _ = server
    token = pair(client)
    state = client.get("/v1/intervals/interval-c/editor-state").json()
    first = mutation("independent-qualify-001", state["revision"], state, "first")
    assert push(client, token, first).json()["receipts"][0]["outcome"] == "applied"
    second = mutation("independent-qualify-002", state["revision"], state, "stale")
    response = push(client, token, second)
    assert response.status_code == 200
    receipt = response.json()["receipts"][0]
    assert receipt["outcome"] == "conflict"
    assert receipt["conflict"]["authoritative_revision"]
