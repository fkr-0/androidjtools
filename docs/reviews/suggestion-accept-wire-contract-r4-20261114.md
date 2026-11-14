# R4 suggestion acceptance: wire authority reconciliation (2026-11-14)

Task: `ANDROIDJTOOLS-20261114-DJ-R4-SUGGESTION-WIRE-CONTRACT`
Base: AndroidDJTools `9a9f7593ec326a00470ded6e632643f58b7c2efa` (isolated managed worktree).

## Decision

Define **two different v1 operation contracts**, not an alias:

| Operation | Entity authority | Revision authority | Vendor status |
| --- | --- | --- | --- |
| `analysis_suggestion.accept` | Pulled `analysis_suggestion.entity_id` (suggestion ID) | Pulled suggestion's opaque `revision` | Implemented and selectively advertised |
| `analysis.suggestion.accept` | Asset or interval ID | Asset or interval opaque revision | Reserved normative operation, **not advertised** by current vendored server |

The additive `analysis_suggestion.accept` operation is opt-in via exact
`hello_accepted.capabilities.mutations` membership. It never changes protocol
version, changes the separate normative operation, enables all writes by
default, or treats a missing optional family as a 426/incompatible hello.
`hello_incompatible`/426 is only for protocol-version non-overlap.

The new mutation has `entity_type=analysis_suggestion`,
`entity_id=<pulled suggestion ID>`, `base_revision=<pulled suggestion revision>`,
and payload `{"target_interval_id": "<interval ID>"}` with optional finite
positive numeric `bpm` (the application limits a chosen tempo to a suggested
alternative). Stale revisions are authoritative conflicts; never silently
refresh or substitute an asset/interval revision. The vendor additionally
checks suggestion kind, ownership, target asset/interval, choice and repeat
receipts. Those database/domain checks cannot be proven by a JSON Schema.

The `protocol.json.capabilities.mutations` and YAML mutation_families entries
describe **defined protocol operations**, not a claim that every server
advertises every entry. Real vendor hello currently includes
`analysis_suggestion.accept` and `interval.editor_state.replace`, and
excludes `analysis.suggestion.accept`; a read-only server may return `[]`.
The Kotlin operation enum and `SampleLibClient.validateMutation` already
use this correct wire name and require exact negotiated capability, entity
type and non-null suggestion revision. No Kotlin source was changed.

## Additional response compatibility

Vendor stale-accept receipt includes `merge_class=analysis_suggestion`,
`code=suggestion_changed`, and optional top-level
`entity_revision`/`canonical`. The response schema now allows exactly this
additional conflict classification and optional fields; it still forbids
`merge_safe_fields` for non-safe-fieldwise conflicts. This is not permission
for clients to auto-merge or automatically retry a stale suggestion.

## Scope and evidence

Changed only:
- `contracts/sync/v1/protocol.json`
- `contracts/sync/v1/sync.schema.json`
- `contracts/sync/v1/sync-contract.yml`
- `tests/contract/test_suggestion_accept_operation_schema.py`
- this review file

The offline test vectors derive from vendored
`sample-lab/third_party/sample-lib/tests/test_android_sync_analysis.py`
(`_accept_mutation`), `test_android_sync_analysis_operation_alias.py`,
`src/sample_lib/android_sync.py`, and Kotlin
`AnalysisSuggestionAcceptanceCoordinator` and `SampleLibClient`.
They check positive operations, invalid identities, missing/stale revision
wire forms, forbidden alias, bad payload, hello read-only capability,
stale conflict and Kotlin wire-name preservation.
Stale revision conflicts are represented as returned receipts rather than
falsely calling the stale request schema-invalid.

Caveat: Python's installed JSON Schema format checker lacks the optional
date-time validation dependency, so this offline qualification does not
independently prove that malformed `created_at` values are rejected.
The server must still validate dates and domain invariants at runtime.

## Release gates

- `ready_for_merge: true` conditional on clean independent review of the
  contract edits and focused tests.
- `ready_for_release: false` until real Android Kotlin JUnit with AGP 8.5.2,
  private DJ PCM verification and a separate full wire/DTO safety pass.
- No device, live media, token, DB, Gradle download or unrelated repository
  modifications performed.
