# Android Kotlin HTTP offline execution gate — 2026-11-14

## Identity and immutable boundaries

- Canonical OCP: `ANDROIDJTOOLS-20261114-DJ-R2-ANDROID-KOTLIN-AGP-QUALIFY`.
- Inspected AndroidDJTools main: `f1493cb155c7`; isolated candidate `3b7eb7a21f04f1688dd59d10b814fb7881c2df37` remains unmerged.
- Scope restricted to new `scripts/qualify_android_kotlin_http_offline.sh`, `scripts/check_agp_availability.py`, `tests/test_android_kotlin_http_qualifier.py`, and this review.
- No Kotlin source edits, Gradle/SDK configuration changes, downloads, Android device access, live server, PCM/audio, credentials, or media access.

## Reproduction

Run from repository root:

    python3 -m unittest discover -s tests -p test_android_kotlin_http_qualifier.py -v
    bash scripts/qualify_android_kotlin_http_offline.sh

Expected in the inspected environment: four Python tests pass, offline qualifier returns **3 (blocked)**; this is not a Kotlin test failure or success. The qualifier checks pre-existing Gradle 8.7, Java 17, local AGP implementation POM/module/JAR, and AGP/Kotlin plugin markers without writing to the caches. It runs no Gradle task when the required local artifacts are missing. Even complete markers only authorize attempting Gradle resolution; they never certify transitive dependency completeness.

If prerequisite files become locally available, it requires at least 2 GiB free, creates a temporary detached worktree at the exact candidate commit, invokes `./gradlew --offline --no-daemon --max-workers=1` with Java 17, only `:app:testDebugUnitTest --tests dev.androidjtools.remote.samplelib.AndroidSyncInteropQualificationTest`, and insists on exactly one XML suite with **7 tests, 0 failures/errors, 0 skipped**. The temporary owned worktree is removed on exit. Offline mode prevents network dependency retrieval, while Gradle may write modest local build/cache data in the successful prerequisite branch; do not run that branch without sufficient disk headroom.

## Actual receipt (fresh run)

| Probe | Result |
| --- | --- |
| Gradle wrapper 8.7 | present |
| /usr/lib/jvm/java-17-openjdk | present |
| `com.android.tools.build:gradle:8.5.2` JAR | **missing** |
| AGP implementation POM/module | **missing** |
| `com.android.application:com.android.application.gradle.plugin:8.5.2` marker | **missing** |
| `org.jetbrains.kotlin.android:org.jetbrains.kotlin.android.gradle.plugin:1.9.24` marker | **missing** |
| Qualifier tests | **4/4 PASS** |
| Qualifier exit | **3 / blocked_missing_local_prerequisites** |
| Candidate Kotlin tests | **0/7 executed** |
| Kotlin test XML | not produced |
| Kotlin compatibility claim | **UNMEASURED** |
| Downloads | none |

The synthetic-marker regression ensures the checker cannot report available AGP merely because a plugin marker exists. The full synthetic-cache test ensures even all presence checks never report `offline_resolution_verified=true` or fabricated executed test counts.

## Separate upstream evidence, not substitutions

- Main `f1493cb` documents **16/16 PASS** for the Python vendored FastAPI negative-wire fixtures. Those are server-side tests, not JVM/OkHttp execution.
- Candidate `3b7eb7a` contains seven authored Kotlin JUnit cases, but the HTTP transport and error classification remain unexecuted in this environment.
- The prior review `docs/reviews/android-http-error-merge-gate-20261114.md` also flags malformed error field shape and injected OkHttpClient redirect policy. Those require follow-up Kotlin test coverage and review; the present gate does not waive them.
- The upstream Sample Lib HTTP 426 envelope / mutation-name discrepancies still block any broader compatibility or release claim.

## Decision

- **ready_for_merge: false** — candidate is not executed at all on this offline host.
- **ready_for_release: false** — additional real-wire transport, contract, and end-to-end validation is outstanding.
- Independent next step: use an approved, disk-bounded dependency provisioning/CI runner providing AGP 8.5.2 plus transitive dependencies, execute the exact seven focused Kotlin tests, retain XML evidence and re-review the candidate before any merge. No merge or dependency provisioning is authorized by this receipt.
