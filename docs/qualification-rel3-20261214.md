# REL-3 — Android release qualification (2026-12-14)

**Verdict:** PASS for the authorized local host qualification; API 35 device/emulator instrumentation, version advancement and publication remain open/not authorized. No installation was attempted. This is not a new public release.

## Identity and provenance

- OCP: `SAMPLE-LAB-CAMP-20261214-QUAL-ANDROID`, attempt `c1a4228d160f4a8b9cc16e4785be8af2`.
- Android base: `232de20c9d7a7d23569dcc7061ac0bf1069b53c7` (verified main and clean initial worktree); qualification branch `qual/20261214-android`.
- Minimal tooling fix: `23ac0e062aee4661669d2942a51083fa3c2f7707`, adds `SAMPLE_LIB_ROOT` to the HTTP parity qualifier. Other executable qualifiers already accept `--sample-lib-root` or `--vendored-root`; historical matrix strings are evidence, not execution defaults. No Android production source changed during qualification.
- Sample Lib pin: `f718f31eb77e7012d074ed73b2b92a5389a62750`, verified checkout HEAD. The live script archives committed HEAD and seeds a temporary DB; unrelated dirty Sample Lib files were left untouched. The supplementary Python HTTP qualifier used the existing checkout and is not substituted for the live archived-source evidence.
- Worktree: `/home/user/.ws-bridge/worktrees/androidjtools-b2d54245`.
- Gate source: `/home/user/code/sample-lab/docs/implementation/music-release-acceptance-20261214.yml`, REL-3.
- Toolchain: OpenJDK 17.0.21.0.3, Gradle 8.7, AGP 8.5.2, Kotlin 1.9.24, compile/target API 35, min API 28, SDK build-tools 34.0.0, NDK 25.0.8775105.
- Existing Gradle cache: `/home/user/code/androidjtools/.gradle-local`; bounded two workers, no daemon reuse, offline. Existing Sample Lib Python environment used without syncing. No device, production DB/media writes, key generation, publication, version bump or push.

## Commands and outcomes

Common Android environment:

    export JAVA_HOME=/usr/lib/jvm/java-17-openjdk
    export ANDROID_HOME=/opt/android-sdk ANDROID_SDK_ROOT=/opt/android-sdk
    export GRADLE_USER_HOME=/home/user/code/androidjtools/.gradle-local

Canonical combined gate (actual invocation used the credential loader in the then-named .rel3 directory; retained at build/qualification-rel3/RunSigned.java):

    "$JAVA_HOME/bin/java" build/qualification-rel3/RunSigned.java \
      ./gradlew --offline --no-daemon --max-workers=2 --console=plain \
      -PrequireReleaseSigning=true :app:testDebugUnitTest \
      :app:compileDebugAndroidTestKotlin :app:lintDebug \
      :app:assembleDebug :app:assembleRelease

The loader reads the existing git-ignored source-checkout properties in-process, checks the specified key path, passes the four signing values only in the child environment, and does not print/copy them. Only the later explicit owner authorization for the existing key is used.

Combined exit **0**, BUILD SUCCESSFUL in 2m42s; 122/122 tasks executed. All five named tasks completed in the same process, so the exit code is the shared invocation exit, not five independently measured process exits.

| Named Gradle task | Result |
|---|---|
| :app:testDebugUnitTest | PASS; 73 suites, 623 cases, 599 passed, 24 skipped (21 live-contract + 3 live-wire), 0 failed/error |
| :app:compileDebugAndroidTestKotlin | PASS; compilation only, no instrumentation execution |
| :app:lintDebug | PASS; 0 errors, 11 warnings, 1 informational |
| :app:assembleDebug | PASS |
| :app:assembleRelease | PASS, requireReleaseSigning=true |

AGP emitted the compileSdk 35 recommendation and existing Kotlin deprecation/other warnings; no failing lint or unit test required a production source change.

Python contract invocations (based on androidjtools-s2/.superpowers/sdd/t1.sh; no pipeline that could hide a failure):

    export PYTHONDONTWRITEBYTECODE=1 UV_OFFLINE=1
    uv run --offline --quiet --with-requirements test-server/requirements-test.txt \
      python -I -m unittest discover -s test-server -p 'test_*.py'
    PYTHONPATH=test-server/samplelib uv run --offline --quiet \
      --with-requirements test-server/requirements-test.txt \
      python -m unittest discover -s test-server/samplelib -p 'test_*.py'

First: exit 0, 34/34. Second: exit 0, 40/40.

Supplementary HTTP qualifier:

    SAMPLE_LIB_ROOT=/home/user/code/sample-lab/third_party/sample-lib \
      PYTHONDONTWRITEBYTECODE=1 python3 e2e/parity/qualify_kotlin_http_error_contract.py

Exit 0, 16/16. Explicit nonexistent SAMPLE_LIB_ROOT returned exit 3 with "vendored Sample Lib source unavailable", verifying the override is honored rather than silently falling back.

## Actual live archived-source contract

    export UV_NO_SYNC=1 UV_OFFLINE=1
    export UV_PROJECT_ENVIRONMENT=/home/user/code/sample-lab/third_party/sample-lib/.venv
    export GRADLE_ARGS='--offline --no-daemon --max-workers=2'
    bash scripts/run_live_samplelib_contract.sh /home/user/code/sample-lab/third_party/sample-lib

Positive: exit 0, 21 executed, 0 skipped, 0 failed/error. The server used a newly seeded temporary database and disposable pairing credentials. The current Sample Lib checkout is selected explicitly; no worktree-relative fallback.

Negative: copy only committed `src` and `pyproject.toml` using `git archive f718f31` into scratch, change exactly one hello response key in `src/sample_lib/android_sync.py`:

    "type": "hello_accepted",
    "protocol_version": PROTOCOL_VERSION,

to:

    "type": "hello_accepted",
    "protocol_version_renamed": PROTOCOL_VERSION,

Initialize and commit the isolated synthetic scratch repository so the live runner archives the modified HEAD; retained fixture commit `4354b62cf690285361f5d519708c4b5775125bf7`. This is not a Sample Lib project branch or change. Actual invocation:

    bash scripts/run_live_samplelib_contract.sh "$PWD/.rel3/mutant"

(the fixture is now retained as build/qualification-rel3/mutant). Exit **1**; 21 tests executed, 20 failed, 1 passed, zero skipped. The server was healthy and seeded, so failure was not startup/dependency failure. The XML for pairingNegotiatesCapabilitiesAndPinsServerIdentity confirms SampleLibFailure.InvalidResponse referencing protocol_version.

Final positive including the three previously skipped wire tests:

    export GRADLE_ARGS='--offline --no-daemon --max-workers=2 --tests *SampleLibWireLiveQualificationTest'
    bash scripts/run_live_samplelib_contract.sh /home/user/code/sample-lab/third_party/sample-lib

Exit 0: SampleLibLiveContractTest 21/21, SampleLibWireLiveQualificationTest 3/3, all 24 executed, no failures/errors/skips. Combined with the ordinary gate, all 623 JVM cases now have passing execution evidence (599 ordinary + 24 live). Three disposable server ports verified closed after the runs.

## APK verification

Both outputs remain local in app/build/outputs/apk/ and were rehashed after the final live rerun and cleanup.

| Variant | Package/version | Bytes | SHA-256 |
|---|---|---:|---|
| debug | dev.androidjtools.debug, 6 / 0.2.0-rc.2-debug | 68590438 | 9405922e8b9233f743f70822bcad98333be9dfcf53d771155d22b8e41cac1e8d |
| release | dev.androidjtools, 6 / 0.2.0-rc.2 | 50965604 | e25ce168b7694b9f1e233952862e0fa384e4d0d5c8770900462b4a15ffdc005e |

    /opt/android-sdk/build-tools/34.0.0/apksigner verify --print-certs -v app/build/outputs/apk/debug/app-debug.apk
    /opt/android-sdk/build-tools/34.0.0/apksigner verify --print-certs -v app/build/outputs/apk/release/app-release.apk
    /opt/android-sdk/build-tools/34.0.0/aapt dump badging app/build/outputs/apk/debug/app-debug.apk
    /opt/android-sdk/build-tools/34.0.0/aapt dump badging app/build/outputs/apk/release/app-release.apk

All exit 0. Both APKs have one signer and verified APK Signature Scheme v2; debug is debuggable, Android Debug certificate SHA-256 `8d6c5d74321df01d3affce39c14bf0bec213e2d8bb6b2859f6e15c98a309453e`; release is not debuggable, CN=Android DJ Tools, certificate SHA-256 `1cc66aec4e65bae015bec45a37dff163e2c5fad955abae23a4d9cbca88201ca6`. Both have arm64-v8a, armeabi-v7a, x86, x86_64; min 28, target/compile 35.

Newest former release obtained read-only from GitHub fkr-0/androidjtools: v0.2.0-rc.2 published 2026-10-23T19:30:19Z, asset androidjtools-v0.2.0-rc.2.apk, 50,973,796 bytes, SHA-256 `972a5bde27cdc2c53185a87fb4076d4d3b13942c64abf9e767366a4fd73cea0d`.

    gh release download v0.2.0-rc.2 --repo fkr-0/androidjtools --pattern '*.apk' --dir build/qualification-rel3/former
    /opt/android-sdk/build-tools/34.0.0/apksigner verify --print-certs -v build/qualification-rel3/former/androidjtools-v0.2.0-rc.2.apk
    python3 scripts/verify_release_signature.py app/build/outputs/apk/release/app-release.apk \
      --expected-sha256 1cc66aec4e65bae015bec45a37dff163e2c5fad955abae23a4d9cbca88201ca6

All exit 0. The newest former APK has exactly the same release certificate fingerprint. No new key, backup, or key rotation needed. This is a local signed qualification artifact, not a release/tag action.

## Evidence retention and resource closeout

Retained ignored worktree directory `build/qualification-rel3/`: per-invocation *.log and *.exit, full ordinary JVM XML (unit-results/), positive and negative XML (live-positive-results/, live-negative-results/), final live XML (live-all-results/), signature and badging output, downloaded former APK, synthetic negative source fixture, signing launcher with no secret values, and archived invocation script. The latter records original scratch paths; use the commands above to reproduce after moving evidence.

Retained `app/build/outputs/apk/`, `app/build/reports/`, and test-results. Removed only worktree-local regenerable intermediates, tmp, Kotlin and native build intermediates after process completion, reducing app/build from 532820 KiB to 117704 KiB; 415116 KiB released. Evidence directory 52824 KiB. No shared caches, worktrees, refs or other workers' files removed. Git source changes limited to the qualifier override and this receipt.

Remaining release gates: API35 instrumentation on a suitable emulator/device is explicitly open (not run); versionCode/versionName unchanged pending approval; no tag, install, public release, or campaign-wide acceptance ledger mutation. These are not failures of the authorized REL-3 host qualification.
