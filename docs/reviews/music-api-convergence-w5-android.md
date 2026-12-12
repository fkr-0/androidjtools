# W5 Android qualification — 2026-12-12

OCP: MUSIC-API-20261212-W5-ANDROID; attempt 293f4d9af698432285ebfdd0c690df6a.

## Source and dependency provenance

Android base: 9a9f7593ec326a00470ded6e632643f58b7c2efa. Audited preserved candidate 3b7eb7a21f04f1688dd59d10b814fb7881c2df37; applied its scoped patch from common ancestor 7b530ea96cef0ca6d3aa59126d614c15927bf4ff, not its entire tree. Preserved all newer files. Additional fixes: typed HTTP status survives non-string error fields; fixture capability expectation follows server negotiation; dedicated analysis seed for mutating wire test.

Java17 / Gradle8.7 / AGP8.5.2 / Kotlin1.9.24 / SDK35 / NDK25.0.8775105 unchanged. Missing plugin artifacts restored via bounded standard declared repositories. Subsequent build and tests offline. AGP warns it was tested through SDK34; no version change. No cache purge or signing key changes.

Actual backend: clean archive of Sample Lib W2 child 8a550c29632867a87b14fa99f4cabb5d280390ca, not dirty checkout. Parent Sample Lab 890b67e40eaaeb26681accc8e5f9bfdee3aa614c still pins W1 178116a62492982dfdb8d3c058ca548272560327; W6 queued at observation. W9 should rerun on final joined pin if different.

## Reproduction

From an isolated Android checkout with the declared dependencies cached:

    bash scripts/qualify_kotlin_http_jvm.sh /home/user/code/sample-lab/third_party/sample-lib 8a550c29632867a87b14fa99f4cabb5d280390ca /tmp/samplelib-api-audit.oSL7gD/venv/bin/python w5-live-results-r3

Use a fresh evidence directory and a provisioned Python environment with Sample Lib dependencies. Runner exports exact backend source, seeds isolated DB and media, starts actual private HTTP server and waits for shutdown. No live production endpoint or credentials. Actual backend tests are not mocks; seven separately labeled loopback tests qualify response parsing. First live attempt exposed stale all-capabilities assertion (retained), corrected against negotiated availability; second passed 31/31; final rerun included adjacent regression suites and malformed JSON field negatives.

Final offline test XML (tests/failures/errors/skipped):

| Suite | Counts | SHA256 |
|---|---|---|
| AndroidSyncInteropQualificationTest | 7/0/0/0 | 5c84e5badd1e7f297edae1f4003c6763bfd7feb3440f00d44983df1bc3886bbd |
| SampleLibAnalysisProtocolTest | 13/0/0/0 | b77618159be770fee4b8bca6121b0b9ca3c7891c6ee4ba03f87e89f459d31e2c |
| SampleLibHttpTransportPathTest | 4/0/0/0 | 8fb07761136f495bac05065b43495c2728b1d058bc30533253fb9d8e6d14e50e |
| SampleLibLiveContractTest | 21/0/0/0 | bce976edde52e88824a16cb7c1a2b406914abe5b7c611a5365494b1ca549d170 |
| SampleLibWireLiveQualificationTest | 3/0/0/0 | 942dc4c83998c8ca7a42b31ac2cf165b5c508172efb52b1bd5fb1c56df27e4b2 |

Total 48 passed, none skipped. Real HTTP 426, analysis acceptance, receipts and replay, media hash/range, negative wrong hash and cross-installation receipt isolation verified. Malformed-field 401/426 regressions also verified. Kotlin JVM tests are not device instrumentation.

Final offline :app:assembleDebug succeeded, native ABIs arm64-v8a, armeabi-v7a, x86, x86_64. APK 68,902,418 bytes, SHA256 336ad3df13a2d79e6eae2596796edc48e5bb83106cebd4df652f8ed3b5f81689; apksigner verify exited 0. No install.

Evidence root: /home/user/.ws-bridge/worktrees/androidjtools-bfa20c83
- w5-live-results-r3/ (XML, logs, exact backend revision, disposable seed/source)
- w5-apk-final.log
- app/build/outputs/apk/debug/app-debug.apk
- w5-baseline-results/, w5-live-results/, w5-live-results-r2/ (historical evidence)

No production writes, model downloads, data deletion, push, or directory/Git-history migration. Evidence worktree retained for review. APK build reproducibility here means executable offline rebuild with pinned declared dependencies; byte-identical independent APK builds not claimed.
