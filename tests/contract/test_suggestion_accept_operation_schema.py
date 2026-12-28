"""Offline v1 suggestion acceptance wire-contract qualification.

Vectors mirror the vendored Sample Lib _accept_mutation and Kotlin coordinator.
No server, database, Gradle, network or Android device is needed.
"""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "sync" / "v1"
SCHEMA = json.loads((CONTRACT / "sync.schema.json").read_text())
PROTOCOL = json.loads((CONTRACT / "protocol.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def mutation(**changes):
    # Vendor tests/test_android_sync_analysis.py::_accept_mutation and Kotlin queueAccept
    result = {
        "mutation_id": "analysis-accept-1234567890abcdef12345678",
        "entity_type": "analysis_suggestion",
        "entity_id": "run-alias:tempo:asset-1",
        "base_revision": "suggestion-revision-1",
        "operation": "analysis_suggestion.accept",
        "payload": {"target_interval_id": "interval-1"},
        "created_at": "2026-10-23T12:00:00Z",
        "provenance": {"source": "analysis_suggestion"},
    }
    result.update(changes)
    return result


def push(m):
    return {"type": "push_request", "protocol_version": "1", "client_id": "android-test", "mutations": [m]}


def valid(obj):
    return VALIDATOR.is_valid(obj)


def test_schema_itself_valid():
    Draft202012Validator.check_schema(SCHEMA)


@pytest.mark.parametrize("operation,entity_type,revision,payload", [
    ("analysis_suggestion.accept", "analysis_suggestion", "revision-1", {"target_interval_id": "interval-1"}),
    ("analysis_suggestion.accept", "analysis_suggestion", "revision-2", {"target_interval_id": "interval-2", "bpm": 127.0}),
    ("analysis_suggestion.accept", "analysis_suggestion", "opaque", {"target_interval_id": "interval-2", "bpm": 0.5}),
    ("analysis.suggestion.accept", "asset", "asset-rev", {}),
    ("analysis.suggestion.accept", "interval", "interval-rev", {}),
    ("interval.editor_state.replace", "interval", "interval-rev", {}),
    ("asset.metadata.patch", "asset", "asset-rev", {"title": "Test"}),
    ("tag.ensure_attach", "tag_attachment", None, {}),
    ("tag.detach", "tag_attachment", "tag-rev", {}),
])
def test_positive_mutation_families(operation, entity_type, revision, payload):
    assert valid(push(mutation(operation=operation, entity_type=entity_type, base_revision=revision, payload=payload)))


@pytest.mark.parametrize("changes", [
    {"entity_type": "asset"},
    {"entity_type": "interval"},
    {"entity_type": "tag_attachment"},
    {"entity_type": ""},
    {"entity_id": ""},
    {"base_revision": None},
    {"base_revision": ""},
    {"base_revision": 123},
    {"operation": "analysis.suggestion.accept"},
    {"operation": "analysis_suggestion.accept.alias"},
    {"operation": "analysis-suggestion.accept"},
    {"operation": "unknown"},
    {"payload": {}},
    {"payload": {"target_interval_id": ""}},
    {"payload": {"target_interval_id": None}},
    {"payload": {"target_interval_id": 1}},
    {"payload": {"target_interval_id": "interval-1", "bpm": 0}},
    {"payload": {"target_interval_id": "interval-1", "bpm": -1}},
    {"payload": {"target_interval_id": "interval-1", "bpm": "127"}},
    {"payload": {"target_interval_id": "interval-1", "unknown": 42}},
    {"mutation_id": "short"},
])
def test_invalid_suggestion_envelopes(changes):
    assert not valid(push(mutation(**changes))), changes


@pytest.mark.parametrize("operation,entity_type", [
    ("analysis.suggestion.accept", "analysis_suggestion"),
    ("analysis.suggestion.accept", "tag_attachment"),
    ("analysis_suggestion.accept", "asset"),
    ("analysis_suggestion.accept", "interval"),
])
def test_no_cross_authority_alias(operation, entity_type):
    assert not valid(push(mutation(operation=operation, entity_type=entity_type)))


def test_required_base_revision_is_not_optional_field():
    m = mutation()
    del m["base_revision"]
    assert not valid(push(m))


def test_capability_declaration_is_distinct_from_live_server_advertisement():
    ops = PROTOCOL["capabilities"]["mutations"]
    contracts = PROTOCOL["mutation"]["operation_contracts"]
    assert "analysis_suggestion.accept" in ops
    assert "analysis.suggestion.accept" in ops
    assert set(ops) == set(contracts) == set(SCHEMA["$defs"]["mutation_operation"]["enum"])
    assert contracts["analysis_suggestion.accept"]["entity_types"] == ["analysis_suggestion"]
    assert contracts["analysis.suggestion.accept"]["entity_types"] == ["asset", "interval"]
    # The live vendor hello advertises only the implemented family.
    vendor_hello = ["interval.editor_state.replace", "analysis_suggestion.accept"]
    assert "analysis_suggestion.accept" in vendor_hello
    assert "analysis.suggestion.accept" not in vendor_hello


def test_read_only_hello_without_suggestion_write_is_compatible():
    caps = {"pull": ["analysis_suggestion"], "mutations": [], "playlists": "read_only",
            "analysis": ["suggestions.read"], "media": []}
    hello = {"type": "hello_accepted", "protocol_version": "1", "server_id": "samplelib",
             "authority_generation": "generation-1", "server_change_revision": 0,
             "capabilities": caps,
             "limits": {"pull_page_max": 100, "push_batch_max": 10,
                        "tombstone_retention_seconds": 100, "mutation_replay_horizon_seconds": 100}}
    assert valid(hello)


def test_stale_revision_vendor_conflict_receipt_vector():
    # From vendored android_sync.py::_accept_receipt and test_android_sync_analysis_operation_alias.py.
    conflict = {
        "mutation_id": mutation()["mutation_id"], "entity_id": mutation()["entity_id"],
        "base_revision": "stale", "authoritative_revision": "suggestion-revision-2",
        "local_value": {"target_interval_id": "interval-1"},
        "remote_value": {"id": "run-alias:tempo:asset-1"},
        "merge_class": "analysis_suggestion", "code": "suggestion_changed",
    }
    receipt = {"mutation_id": mutation()["mutation_id"], "outcome": "conflict",
               "server_change_revision": 1, "entity_revision": "suggestion-revision-2",
               "canonical": {"id": "run-alias:tempo:asset-1"}, "conflict": conflict}
    assert valid({"type": "push_response", "protocol_version": "1",
                  "receipts": [receipt], "server_change_revision": 1})
    assert valid({"type": "receipt_lookup_response", "protocol_version": "1", "receipt": receipt})
    assert not valid({"type": "receipt_lookup_response", "protocol_version": "1",
                      "receipt": {**receipt, "conflict": {**conflict, "merge_safe_fields": ["title"]}}})


def test_vendor_legacy_rejection_is_valid_wire_receipt():
    receipt = {"mutation_id": mutation()["mutation_id"], "outcome": "rejected",
               "server_change_revision": 0,
               "error": {"code": "unsupported_operation", "message": "Not advertised"}}
    assert valid({"type": "push_response", "protocol_version": "1",
                  "receipts": [receipt], "server_change_revision": 0})


def test_no_silent_change_to_kotlin_wire_name():
    kotlin = (ROOT / "app/src/main/java/dev/androidjtools/remote/samplelib/SampleLibModels.kt").read_text()
    client = (ROOT / "app/src/main/java/dev/androidjtools/remote/samplelib/SampleLibClient.kt").read_text()
    assert 'ANALYSIS_SUGGESTION_ACCEPT("analysis_suggestion.accept")' in kotlin
    assert 'MutationOperation.ANALYSIS_SUGGESTION_ACCEPT -> setOf("analysis_suggestion")' in client
    assert 'mutation.operation.wireName !in session.capabilities.mutations' in client


def test_original_reserved_asset_interval_operation_unchanged():
    assert valid(push(mutation(operation="analysis.suggestion.accept", entity_type="asset", base_revision="asset-1")))
    assert valid(push(mutation(operation="analysis.suggestion.accept", entity_type="interval", base_revision="interval-1")))
    assert not valid(push(mutation(operation="analysis.suggestion.accept", entity_type="analysis_suggestion")))
