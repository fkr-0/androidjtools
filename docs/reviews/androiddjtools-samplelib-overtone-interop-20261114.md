# AndroidDJTools ↔ Sample Lib / Overtone interop qualification — 2026-11-14

Task: `ANDROIDJTOOLS-20261114-DJ-CLIENT-INTEROP`

## Authority and observed contract

- AndroidDJTools source baseline: `7b530ea96cef` (isolated worktree).
- Contract: `contracts/sync/v1/sync-contract.yml`; negotiation: `docs/protocol-negotiation/samplelab-overtone.md`.
- Actual Sample Lab vendored server examined read-only: `third_party/sample-lib/src/sample_lib/android_sync.py`.
- Vendored v1 supports pairing, authenticated hello, cursor pull, serial push with principal-scoped receipts, media, and only advertised mutation families `interval.editor_state.replace` and `analysis_suggestion.accept`. It does **not** advertise every operation listed as possible in the Android abstract contract.
- FastAPI emits domain error structures as `{"detail":{...}}`, notably 426 `hello_incompatible` and 409 `pull_cursor_expired`. This differs from direct fixture structures and requires correct unwrapping.
- Sample Lib is the canonical library authority; Overtone is the performance/runtime authority. No Android→Overtone direct transport is created.

## Changes

- Preserve typed 401/403/426 responses even when an intermediate proxy returns HTML or unparseable text. Successful malformed JSON still fails closed.
- Parse FastAPI-nested 426 version lists, 409 authority generation, and 403 scope errors, while retaining direct-response compatibility.
- Added seven in-process loopback HTTP regression scenarios, exercising real OkHttp response decoding without credentials or devices.

## Acceptance matrix

| Predicate | Result | Evidence / limitation |
| --- | --- | --- |
| Existing clean checkout and isolated exact-file claims | PASS | HEAD `7b530ea`, claim `49ae7a48-41b3-4e93-aa66-dada211dfa88` |
| Actual vendored server wire-v1 source examined | PASS | `AndroidSyncFacade.hello/pull/push/receipt` and `_cursor_expired` |
| 401, 403, 426, cursor-expiry handling hardened | CODE COMPLETE / TEST BLOCKED | Seven new tests, not executed |
| Pair/hello/pull/push actual server end-to-end | UNMEASURED | Existing opt-in live contract needs disposable seeded server and installed build dependencies |
| Generation reset / offline journal atomicity | UNMEASURED | Existing sync engine and journal tests not executed in this run |
| Idempotent replay vs collision and principal isolation | UNMEASURED | Vendored implementation reviewed, no executed client/server integration |
| Media hash / range / 401 / 403 | UNMEASURED | Not exercised |
| Overtone integrated runtime endpoints | BLOCKED | No proven mediating integration endpoint in this task |
| Real decoded PCM hash/peak/RMS/onset | UNMEASURED | Audio deliberately untouched |

## Build attempt and resource constraints

`./gradlew --offline --no-daemon :app:testDebugUnitTest --tests dev.androidjtools.remote.samplelib.AndroidSyncInteropQualificationTest --tests dev.androidjtools.sync.samplelib.SampleLibSessionManagerTest`

- Default Java 27.0.1 fails Gradle 8.7 before project configuration.
- With `JAVA_HOME=/usr/lib/jvm/java-17-openjdk`, Gradle 8.7 starts but offline resolution fails: `com.android.application:8.5.2` unavailable in existing plugin cache.
- No network dependency installation, Android pairing, device install, media rendering, or mutation of :9822/:9000 was performed.
- **Seven test methods written; zero executed, zero passed.** Treat this as BLOCKED, not PASS.

## Next qualification gate

Use an already provisioned Android Gradle 8.5.2 cache or operator-authorized bounded dependency provisioning, then run the exact focused JVM tests under Java 17. Next run the existing `scripts/run_live_samplelib_contract.sh` only with disposable seeded Sample Lib fixtures, independent ports and credentials, to measure paired v1 operations and receipts. Separately review unsupported family rejection, principal-scoped receipt recovery, media SHA/ranges, and journal crash atomicity. Do not characterize that as Overtone live performance or audio acceptance.

## Delegation

No child OCP task dispatched: work remains narrow to claimed Android paths, while additional cross-repository API conformance needs its own independent task and non-overlapping claims after capacity/presence review.
