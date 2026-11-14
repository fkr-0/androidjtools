# Android HTTP error merge gate — 2026-11-14

## Scope and provenance

- OCP: `ANDROIDJTOOLS-20261114-DJ-FUP-ANDROID-KOTLIN-HTTP-QUALIFY`.
- Independent baseline: `androidjtools/main b83150835ddf`; candidate Kotlin commit `3b7eb7a21f04` **not merged**.
- Reviewer inspected `git show 3b7eb7a` for `SampleLibHttpTransport.kt` and `AndroidSyncInteropQualificationTest.kt`; neither Kotlin file modified.
- Owned changes: `e2e/parity/{qualify_kotlin_http_error_contract.py,test_kotlin_http_error_contract.py}` and this review.
- All Python execution imports the actual `/home/user/code/sample-lab/third_party/sample-lib/src/sample_lib` via its pre-existing isolated venv; isolated temporary SQLite/media fixture, in-process FastAPI TestClient, no pairing with a phone, external HTTP listener, audio engine, installed dependencies, credentials or media assets.
- Python tests are **server-side HTTP response evidence**, NOT JVM/OkHttp tests or proof of the candidate patch.

## Verification and outcomes

| Gate | Outcome | Notes |
| --- | --- | --- |
| Vendored real-server baseline | Previously reported 9/9 pass on main | Not reinterpreted as Kotlin coverage |
| Independent negative HTTP wire regressions | **16/16 PASS** | `python3 e2e/parity/qualify_kotlin_http_error_contract.py` |
| Offline focused Kotlin JUnit | **UNMEASURED / BLOCKED** | `JAVA_HOME=/usr/lib/jvm/java-17-openjdk ./gradlew --offline --no-daemon :app:testDebugUnitTest --tests '*AndroidSyncInteropQualificationTest'` cannot resolve `com.android.application:8.5.2`; Gradle 8.7 exists; Java 17 exists. No download attempted |
| Candidate Kotlin test cases | **7 authored / 0 executed** | Candidate `3b7eb7a` remains outside main |
| Real Android device / live sync / PCM playback | **UNMEASURED** | Not in permitted scope |
| Kotlin branch merge | **NOT APPROVED** | Focused JUnit + review below necessary |
| Full release | **NOT READY** | Additional cross-project protocol, mutation and transport gates outstanding |

The 16 negative wire cases cover rejected pairing (401), four absent/invalid/bad-scheme bearer cases (401), installation identity mismatch (401), two unsupported protocol offers (426 with nested versions), corrupt cursor and cursor scope mismatch (409 with authority generation), unsupported pull scope (400), two invalid limits (422), receipt not found (404), unsupported pull protocol (426), and stale revision receipt conflict (HTTP 200 with `outcome=conflict`).

**Important first-run finding:** The real vendored FastAPI server returns **HTTP 400 `unsupported_pull_scope`** for an unknown scope, not 403. A valid but insufficiently privileged signed credential is a separate 403 `scope_forbidden` case. Tests were corrected to reflect actual wire truth; do not conflate these cases.

## Independent Kotlin code review (candidate 3b7eb7a)

1. **401 and pairing:** The candidate maps a non-JSON HTTP 401 to `AuthRequired` (or `PairingRejected` on pairing) instead of a JSON parsing failure. No credential/token is interpolated into failure text in the reviewed delta. This is source-level evidence only, not executed Kotlin.
2. **403:** Nested `detail.error.code` is now inspected; `scope_forbidden` and `insufficient_scope` classify as `ScopeForbidden`. Other 403 results map to `AuthRequired`. Real server currently emits `scope_forbidden` for a signed credential lacking a required scope; no such restricted credential was fabricated in these tests.
3. **426:** Nested FastAPI `detail.type=hello_incompatible` now yields `Incompatible` with requested/supported versions; non-JSON 426 preserves the HTTP error class. Python verifies the nested server envelope; Kotlin mapping remains unexecuted.
4. **409 cursor:** Nested `pull_cursor_expired` and `error.code=cursor_expired` map to `CursorExpired`, including `authority_generation`. Unrelated 409 errors remain generic `InvalidResponse`; verify exception distinctions with focused JUnit.
5. **Revision conflict:** Vendored push returns HTTP 200 with a conflict **receipt**, not necessarily HTTP 409. Code must preserve receipt decoding and not force all conflicts into HTTP-error mapping.
6. **Identity:** Real server rejects a token-bound installation mismatch with 401. Invalid bearer variants do not expose input token text in HTTP response. Android response/type enforcement still needs executed Kotlin JUnit.
7. **Redirect/origin:** The candidate's default `OkHttpClient` disables `followRedirects` and `followSslRedirects`, and `resolveResource` checks username/password, scheme, host and port. However the constructor **accepts an injected OkHttpClient**; if supplied with redirect-following enabled, the default safety policy is not enforced by this class. Confirm all injection callsites or enforce policy before granting a redirect-safety release gate. These Python tests do not exercise Android redirect handling.
8. **Error shape hardening:** Candidate `domain?.get("type")?.jsonPrimitive`, `error?.get("code")?.jsonPrimitive` and `authority_generation` assume scalar JSON values. A malformed but well-formed JSON error with nested objects can raise a serialization shape exception rather than a typed `SampleLibFailure`. Needs explicit Kotlin negative test and defensive extraction before merging.
9. **Credential/log redaction:** Reviewed diff introduces no bearer into error strings and retains same-origin resource checks. Cannot assert full logger/HTTP interceptor redaction or credential safety without executed transport tests and injected-client callsite inspection.

## Follow-up gates

- Provision AGP 8.5.2 **through an authorized safe dependency process** (no forced download or cache mutation in this task); execute the seven candidate JUnit tests using Java 17, record test XML/counts and failures.
- Add Kotlin tests for malformed JSON error field types, redirect to foreign origin with injected client, malformed 200 rejection and nested FastAPI 401/403/409/426, then rerun offline/CI focused suite.
- Reconcile Android `analysis.suggestion.accept` versus vendored `analysis_suggestion.accept` and other declared-but-unimplemented mutations before release. The 9/9 server conformance does not remove these contract gaps.
- Do not merge `3b7eb7a` based solely on these Python fixtures. **Ready for merge: NO. Ready for release: NO.**
