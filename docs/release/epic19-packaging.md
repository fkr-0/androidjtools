# EPIC-19: APK reproducibility, upgrades, protocol release evidence

## Reproducibility

Run bash scripts/check_reproducible_apks.sh from the checkout. Clean Gradle outputs
are assembled twice for debug/release; the verifier compares complete APK SHA-256
and ZIP entry order, timestamps and metadata. CI blocks on any difference and emits
app/build/reports/reproducible-apks.json. Gradle archive tasks normalize ordering
and timestamps, but Android Gradle Plugin owns final APK packaging.

Reproducibility is measured for the same commit, runner, signing key, JDK 17,
AGP, NDK, Android SDK/build-tools and environment. Different certificates, signing
algorithms with random signatures (e.g., ECDSA), toolchain changes, compiler paths
or embedded build identifiers can break cross-host byte equality. CI does not
promise reproducibility across unrelated hosts or signers.

**Observed local blocker (2026-11-01, JDK 17, AGP 8.5.2, fixed HEAD 89706d7):**
clean-to-clean debug builds changed the payloads in five classes*.dex entries
(classes6, classes7, classes8, classes13, classes15). Release ZIP members
matched byte-for-byte, yet the signed APK files differed in bytes near the
APK Signing Block. This is a reproducibility **failure**, not a qualified hash
guarantee. The CI double-build must fail closed until dex determinism and
signing-envelope determinism are addressed. A concurrent source HEAD change
was separately observed and is now rejected by the checker before comparison.

## Upgrades

Current SQLite cache schema marker is 1, not Room. Earlier v0.1.x app releases
have no Room database migration path. SQLite v1 cache is preserved on reopen;
file-backed journal v1 is converted to v2 by the existing decoder on write.
Pairing credential bytes and offline download state remain in separate files.
JVM upgrade tests cover reopening these stores. A future schema version bump must
introduce a non-destructive migration: the current cache resets unknown versions.
Android PackageManager/Keystore upgrades still need real-device qualification.

## Release compatibility

python3 scripts/release_protocol_note.py --check reads contracts/sync/v1/protocol.json
and the Android SampleLibModels.kt supported-version declaration, checks the
current versioned CHANGELOG section, and emits JSON for GitHub releases.
The release body uses that version-specific changelog section.
