"""In-process conformance against Sample Lab's *vendored* Sample Lib, never the fake.

Run using qualify_real_samplelib_sync_v1.py: strict sys.path isolation is required.
No sockets, user library, live audio, or external Android devices are involved.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sample_lib.api import app
from sample_lib.db import connect, initialize_database
from sample_lib.settings import Settings

CLIENT = "androidjtools-conformance"
INSTALL = "fresh-install-1"
PAIR_CODE = "test-pairing-code"
MEDIA = bytes(range(256)) * 2


@pytest.fixture
def server(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SAMPLE_LIB_ANDROID_SYNC_SECRET", "isolated-test-only-hmac")
    monkeypatch.setenv("SAMPLE_LIB_ANDROID_PAIRING_CODE", PAIR_CODE)
    settings = Settings(
        data_root=tmp_path / "data",
        database_path=tmp_path / "data" / "test.sqlite3",
        essentia_worker_url=None,
        demucs_worker_url=None,
        basic_pitch_worker_url=None,
    )
    initialize_database(settings.db_path)
    media_file = settings.data_root / "library" / "originals" / "fixture.bin"
    media_file.parent.mkdir(parents=True, exist_ok=True)
    media_file.write_bytes(MEDIA)
    db = connect(settings.db_path)
    try:
        db.execute(
            """INSERT INTO assets
               (id, content_hash_sha256, storage_relpath, duration_ms, title, artist, rating)
               VALUES ('asset-c', 'hash-c', 'originals/fixture.bin', 10000, 'Conformance', 'Fixture', 2)"""
        )
        db.execute(
            """INSERT INTO intervals (id, asset_id, label, start_ms, end_ms)
               VALUES ('interval-c', 'asset-c', 'Loop', 1000, 4000)"""
        )
        db.execute(
            """INSERT INTO markers (id, interval_id, position_ms, label, marker_type, color)
               VALUES ('marker-c', 'interval-c', 1500, 'Start', 'slice', '#112233')"""
        )
        db.execute(
            """INSERT INTO asset_files (id, asset_id, file_role, relpath, mime_type, content_hash_sha256)
               VALUES ('file-c', 'asset-c', 'original', 'library/originals/fixture.bin',
                       'audio/wav', ?)""",
            (hashlib.sha256(MEDIA).hexdigest(),),
        )
        db.commit()
    finally:
        db.close()
    app.state.settings = settings
    app.state.overtone_client = None
    # No lifespan: the application lifespan can start workers and global settings.
    # The vendored upstream suite uses this same isolated TestClient pattern.
    yield TestClient(app), settings


def pair(client, installation=INSTALL, identity=CLIENT):
    response = client.post("/v1/sync/pair", json={
        "type": "pairing_request", "client_id": identity,
        "installation_id": installation, "pairing_code": PAIR_CODE,
    })
    assert response.status_code == 200, response.status_code
    return response.json()


def headers(pairing):
    return {"Authorization": "Bearer " + pairing["access_token"]}


def hello(client, pairing, installation=INSTALL, versions=None):
    return client.post("/v1/sync/hello", headers=headers(pairing), json={
        "type": "hello_request", "protocol_versions": versions or ["1"],
        "client_id": CLIENT, "installation_id": installation, "capabilities": [],
    })


def pull(client, pairing, cursor=None, scopes=None, limit=500):
    return client.post("/v1/sync/pull", headers=headers(pairing), json={
        "type": "pull_request", "protocol_version": "1", "cursor": cursor,
        "scopes": scopes or ["library"], "limit": limit,
    })


def mutation(mid, revision, state, label="Conformance update"):
    return {
        "mutation_id": mid, "entity_type": "interval", "entity_id": "interval-c",
        "base_revision": revision, "operation": "interval.editor_state.replace",
        "payload": {
            "start_ms": state["interval"]["start_ms"],
            "end_ms": state["interval"]["end_ms"],
            "markers": [
                {"id": m["id"], "position_ms": m["position_ms"],
                 "label": label, "marker_type": m["marker_type"], "color": m.get("color")}
                for m in state["markers"]
            ],
            "comment": "in-process conformance",
        },
        "created_at": "2026-11-14T06:00:00Z",
        "provenance": {"source": "androidjtools-conformance"},
    }


def push(client, pairing, item):
    return client.post("/v1/sync/push", headers=headers(pairing), json={
        "type": "push_request", "protocol_version": "1",
        "client_id": CLIENT, "mutations": [item],
    })


def test_pair_hello_capability_and_version_negotiation(server):
    client, _ = server
    bad = client.post("/v1/sync/pair", json={
        "type": "pairing_request", "client_id": CLIENT,
        "installation_id": INSTALL, "pairing_code": "invalid",
    })
    assert bad.status_code == 401
    pairing = pair(client)
    response = hello(client, pairing)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["type"] == "hello_accepted" and body["protocol_version"] == "1"
    assert body["server_id"] == pairing["server_id"]
    assert body["authority_generation"]
    assert "interval.editor_state.replace" in body["capabilities"]["mutations"]
    assert "asset_file" in body["capabilities"]["pull"]
    assert "range" in body["capabilities"]["media"]
    incompatible = hello(client, pairing, versions=["2"])
    assert incompatible.status_code == 426
    assert incompatible.json()["detail"]["type"] == "hello_incompatible"


def test_installation_and_token_binding(server):
    client, _ = server
    pairing = pair(client)
    assert hello(client, pairing, installation="reinstalled").status_code == 401
    no_auth = client.post("/v1/sync/pull", json={
        "type": "pull_request", "protocol_version": "1",
        "cursor": None, "scopes": ["library"], "limit": 50,
    })
    assert no_auth.status_code == 401
    reinstalled = pair(client, installation="reinstalled")
    assert reinstalled["access_token"] != pairing["access_token"]
    # Installation change does not itself imply a new authority generation.
    assert hello(client, reinstalled, installation="reinstalled").json()["authority_generation"] == (
        hello(client, pairing).json()["authority_generation"]
    )


def test_paged_snapshot_incremental_and_tombstone(server):
    client, settings = server
    pairing = pair(client)
    cursor = None
    seen = set()
    for _ in range(15):
        response = pull(client, pairing, cursor, limit=1)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["mode"] == "snapshot"
        seen.update((c["entity_type"], c["entity_id"]) for c in body["changes"])
        cursor = body["next_cursor"]
        if not body["has_more"]:
            break
    else:
        pytest.fail("snapshot pagination failed to terminate")
    assert {("asset", "asset-c"), ("interval", "interval-c"),
            ("marker", "marker-c"), ("asset_file", "file-c")} <= seen
    db = connect(settings.db_path)
    try:
        db.execute("DELETE FROM markers WHERE id='marker-c'")
        db.commit()
    finally:
        db.close()
    changed = pull(client, pairing, cursor)
    assert changed.status_code == 200, changed.text
    assert changed.json()["mode"] == "incremental"
    assert any(t["entity_type"] == "marker" and t["entity_id"] == "marker-c"
               for t in changed.json()["tombstones"])


def test_invalid_cursor_scope_and_reinstall_recovery(server):
    client, _ = server
    pairing = pair(client)
    snapshot = pull(client, pairing).json()
    cursor = snapshot["next_cursor"]
    tampered = cursor[:-2] + ("A" if cursor[-2] != "A" else "B") + cursor[-1]
    for value, scopes in [(tampered, ["library"]), (cursor, ["analysis"])]:
        response = pull(client, pairing, value, scopes=scopes)
        assert response.status_code == 409
        assert response.json()["detail"]["error"]["code"] == "cursor_expired"
    fresh = pair(client, installation="new-install")
    assert pull(client, fresh, None).status_code == 200


def test_push_receipt_replay_collision_and_conflict(server):
    client, settings = server
    pairing = pair(client)
    state = client.get("/v1/intervals/interval-c/editor-state").json()
    item = mutation("android-conformance-mutation-01", state["revision"], state)
    response = push(client, pairing, item)
    assert response.status_code == 200, response.text
    receipt = response.json()["receipts"][0]
    assert receipt["outcome"] == "applied"
    assert push(client, pairing, item).json()["receipts"][0] == receipt
    lookup = client.get("/v1/sync/receipts/" + item["mutation_id"], headers=headers(pairing))
    assert lookup.status_code == 200 and lookup.json()["receipt"] == receipt
    collision = dict(item, payload=dict(item["payload"], comment="Different"))
    result = push(client, pairing, collision).json()["receipts"][0]
    assert result["outcome"] == "rejected"
    assert result["error"]["code"] == "idempotency_key_reused"
    stale = mutation("android-conformance-mutation-02", state["revision"], state, "Stale")
    conflicted = push(client, pairing, stale).json()["receipts"][0]
    assert conflicted["outcome"] == "conflict"
    assert conflicted["conflict"]["merge_class"] == "editor_aggregate"
    db = connect(settings.db_path)
    try:
        assert db.execute(
            "SELECT COUNT(*) FROM interval_editor_mutations"
        ).fetchone()[0] == 1
    finally:
        db.close()


def test_principal_scoped_receipt_and_unsupported_operation(server):
    client, _ = server
    first = pair(client)
    before = client.get("/v1/intervals/interval-c/editor-state").json()
    item = mutation("android-conformance-principal-01", before["revision"], before)
    assert push(client, first, item).json()["receipts"][0]["outcome"] == "applied"
    other = pair(client, installation="different", identity="other-client")
    lookup = client.get("/v1/sync/receipts/" + item["mutation_id"], headers=headers(other))
    assert lookup.status_code == 404
    unsupported = dict(item, mutation_id="android-conformance-unsupported", operation="asset.metadata.patch",
                       entity_type="asset", entity_id="asset-c", payload={"rating": 5})
    receipt = push(client, first, unsupported).json()["receipts"][0]
    assert receipt["outcome"] == "rejected"
    assert receipt["error"]["code"] == "unsupported_operation"


def test_media_descriptor_range_hash_and_conditional(server):
    client, _ = server
    pairing = pair(client)
    changes = pull(client, pairing).json()["changes"]
    descriptor = next(c["value"] for c in changes if c["entity_type"] == "asset_file")
    assert descriptor["sha256"] == hashlib.sha256(MEDIA).hexdigest()
    assert descriptor["size_bytes"] == len(MEDIA)
    assert descriptor["resource_uri"] == "original://file-c"
    url = "/v1/sync/media/file-c"
    full = client.get(url, headers=headers(pairing))
    assert full.status_code == 200 and full.content == MEDIA
    assert hashlib.sha256(full.content).hexdigest() == descriptor["sha256"]
    partial = client.get(url, headers={**headers(pairing), "Range": "bytes=100-199"})
    assert partial.status_code == 206 and partial.content == MEDIA[100:200]
    assert partial.headers["content-range"] == f"bytes 100-199/{len(MEDIA)}"
    match = client.get(url, headers={**headers(pairing), "Range": "bytes=100-",
                                     "If-Range": descriptor["etag"]})
    assert match.status_code == 206 and match.content == MEDIA[100:]
    mismatch = client.get(url, headers={**headers(pairing), "Range": "bytes=100-",
                                        "If-Range": '"old"'})
    assert mismatch.status_code == 200 and mismatch.content == MEDIA
    invalid = client.get(url, headers={**headers(pairing), "Range": "bytes=9999-"})
    assert invalid.status_code == 416
    noauth = client.get(url)
    assert noauth.status_code == 401


def test_generation_rotation_invalidates_token_and_cursor(server, monkeypatch):
    client, _ = server
    original = pair(client)
    old_cursor = pull(client, original).json()["next_cursor"]
    old_generation = hello(client, original).json()["authority_generation"]
    monkeypatch.setenv("SAMPLE_LIB_ANDROID_SYNC_SECRET", "rotated-isolated-test-key")
    assert hello(client, original).status_code == 401
    rotated = pair(client)
    assert hello(client, rotated).json()["authority_generation"] != old_generation
    stale = pull(client, rotated, old_cursor)
    assert stale.status_code == 409
    assert stale.json()["detail"]["error"]["code"] == "cursor_expired"
    assert pull(client, rotated, None).status_code == 200


def test_retry_new_mutation_id_does_not_duplicate_same_state(server):
    client, settings = server
    pairing = pair(client)
    initial = client.get("/v1/intervals/interval-c/editor-state").json()
    first = mutation("android-conformance-retry-001", initial["revision"], initial)
    assert push(client, pairing, first).json()["receipts"][0]["outcome"] == "applied"
    current = client.get("/v1/intervals/interval-c/editor-state").json()
    retry_new_identity = mutation("android-conformance-retry-002", current["revision"], current)
    assert push(client, pairing, retry_new_identity).json()["receipts"][0]["outcome"] == "no_op"
    db = connect(settings.db_path)
    try:
        assert db.execute("SELECT COUNT(*) FROM interval_editor_mutations").fetchone()[0] == 1
    finally:
        db.close()
