# Android DJ Tools ↔ Sample Lab vendored Sample Lib v1 conformance

- OCP: `ANDROIDJTOOLS-20261114-DJ-ANDROID-REAL-SERVER-CONFORMANCE`
- Date: 2026-11-14
- Android DJ Tools baseline: `7b530ea`
- Sample Lab checkout inspected: `282c9ea`
- Standalone Sample Lib inspected: `07edef9` (not assumed API-equivalent)
- Test source: `/home/user/code/sample-lab/third_party/sample-lib/src/sample_lib/android_sync.py`
- Android contract: `contracts/sync/v1/sync-contract.yml`, `protocol.json`, `sync.schema.json`
- Vendored upstream source/tests: `android_sync.py`, `tests/test_android_sync_api.py`, `tests/test_android_sync_media.py` (read-only)

## Execution

```sh
python3 e2e/parity/qualify_real_samplelib_sync_v1.py
# SOURCE: actual Sample Lab vendored Sample Lib
# 9 passed in 1.15s
```

The wrapper explicitly selects the vendored `.venv/bin/python`, isolates `PYTHONPATH`
to its `src` tree, refuses missing source or dependencies, disables automatic pytest
plugins/cache/bytecode, and runs no long-lived server. Each pytest fixture initializes
a private temporary DB and media fixture and binds `app.state.settings` without
executing app lifespan or starting worker services. Local pairing credentials are
test-only and never sourced from Android or production settings.

## Acceptance predicates

| Predicate | Outcome | Evidence / boundary |
|---|---|---|
| Actual vendored server used, not fake | PASS | Explicit source check; in-process FastAPI TestClient |
| Pair, scoped token, Hello v1 negotiation | PASS | Wrong pairing 401; Hello 200; incompatible 426 |
| Installation binding and reinstall | PASS | Mismatched installation 401; fresh credential works |
| Snapshot pagination and incremental cursor | PASS | Pages traverse asset, interval, marker, asset_file; incremental mode |
| Tombstones | PASS | Deletion of a marker emits tombstone |
| Invalid cursor and mismatched scopes | PASS | Explicit 409 `cursor_expired` |
| Changed generation/token | PASS | Test-only HMAC secret rotation: old token 401; old cursor 409 |
| Revision-checked editor mutation | PASS | Applied receipt, conflict on stale revision |
| Receipt recovery and replay | PASS | GET receipt equals original; same mutation id/body gives same receipt |
| Collision and cross-principal lookup | PASS | Collision rejected; another principal receives 404 |
| Retry of equivalent state | PASS | Different ID with current revision returns `no_op`; single editor mutation |
| Media descriptor and integrity | PASS | SHA-256 matches actual bytes; 200 full response |
| Media HTTP partial delivery | PASS | 206 bounded/open range; If-Range; 416; unauthenticated 401 |
| Client ↔ server physical network integration | UNMEASURED | In-process TestClient cannot qualify Android HTTP transport |
| Real PCM / DJXML performance | UNMEASURED | No audio, no DJXML encoding/decoding performed |
| Contract-wide mutation support | BLOCKED | Vendored server advertises only `interval.editor_state.replace` and `analysis_suggestion.accept` |

9 independent pytest functions passed. These are not a claim that every edge case in the Android
wire schema is fully supported. Existing vendored upstream tests provide additional coverage,
but are not counted as newly executed cases here.

## Contract discrepancies / unsupported cases

1. The Android synthesis contract lists `asset.metadata.patch`, `tag.ensure_attach`,
   `tag.detach`, and `analysis.suggestion.accept`. The vendored server's actual
   mutation set is `interval.editor_state.replace` and `analysis_suggestion.accept`.
   The latter naming differs from the contract; capability negotiation is mandatory,
   and attempting `asset.metadata.patch` returns an authoritative rejected receipt.
   Neither the Android client nor the server may silently invent these operations.
2. The vendored server additionally advertises canonical `playlist` and `playlist_item`
   pull families. Mutations for playlists are not advertised. Ordered DJ playlist state
   must use explicit canonical IDs/positions, not infer authority from local cache.
3. The checked-out standalone `/home/user/code/sample-lib` at `07edef9` has no matching
   `/v1/sync/{pair,hello,pull,push,media,receipts}` route implementation in its
   `src/sample_lib` tree (static text inspection). It must not be swapped in as a
   backend without a separate adapter/version review.
4. Time-based retention expiry, large-page limits, real HTTP/TLS pairing, actual Android
   app state migration, websocket wakeups, and live DJXML/sample metadata translation
   are not established by this suite. No live Android device or user media was accessed.

## Decision / follow-up

Use `hello.capabilities` as authoritative per-server feature gating. The separate Android
client worker must prove its capability gate refuses unsupported mutation families.
A later end-to-end worker should explicitly test real Android ⇄ actual Sample Lab sync
through a private test server and synthetic owned dataset, with distinct device authorization
and no production service access. DJXML transport must be qualified separately against
Overtone; it is not interchangeable with sync-v1 canonical library receipts.

## Safety and provenance

Read-only external source inspection; only three new owned files in Android DJ Tools.
No resets/stashes/merges, no push, no tags, no access to production audio ports 9822/9000,
no PipeWire changes, no new dependencies, and no Android pairing secrets or user media.
