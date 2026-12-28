# EPIC-19: APK reproducibility, upgrades, protocol release evidence

## Reproducibility

Run bash scripts/check_reproducible_apks.sh from the checkout. Clean Gradle outputs
are assembled twice; the verifier compares the complete **release** APK SHA-256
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
matched byte-for-byte. A byte-level APK Signing Block comparison then showed
that the *RSA-PKCS1-v1_5 SHA-512 signature* (scheme v2 ID 0x7109871a) was
identical, but AGP's optional dependency-info pair (ID 0x504b4453) changed.
The dependency-info block is now excluded with
android.includeDependencyInfoInApks=false; this does not disable APK signing,
change the signing certificate, or alter the app's sync protocol. The full
byte-level double-build gate remains in place, not a partial payload check.
**Release qualification:** two independent clean builds of the same commit and
signing key produced the identical signed release APK SHA-256
47746015a5af02e4a3034ccafe815c44794567fc3c4251a0e47e0a5744a6014c;
Android release-signature verification passed (CN=Android DJ Tools).
The D8-produced ExternalSyntheticLambda fingerprint metadata in the debug DEX
remains the other observed source of byte differences. Full-classpath dexing,
Gradle --max-workers=1 and --no-parallel, and process-wide taskset -c 0 were
each tested but did not resolve the five changed DEX members (classes6/7/8/13/15).
One-core debug SHA-256 comparison remained unequal:
c8658895d85bd570fe8b9d93bf99a7dccd0de0de18fba772d6b5a56eab3fc15f vs
80f4ee21c6097dfb5cb07975bca75083c06304e40822d73b620baebdd3f442ea.
**Decision (2026-12-28):** the owner limited the CI gate to the release APK, the
only variant that is distributed. The release comparison stays byte-for-byte.
Debug APKs are not reproducible and are no longer compared, so do not declare
both variants reproducible. A concurrent source HEAD change
was separately observed and is now rejected by the checker before comparison.

## Upgrades

Current SQLite cache schema marker is 1, not Room. Earlier v0.1.x app releases
have no Room database migration path. SQLite v1 cache is preserved on reopen;
file-backed journal v1 is converted to v2 by the existing decoder on write.
Pairing credential bytes and offline download state remain in separate files.
JVM upgrade tests cover reopening these stores. The SQL cache now uses the
transactional SqlCacheSchemaManager. It preserves the deployed v1 data and
metadata without rewriting them, refuses unknown/forward/unversioned-but-populated
schemas instead of dropping cached rows, and only applies explicitly registered,
forward-only steps inside the database transaction. A simulated v1-to-v2
transition and an injected-failure rollback test exercise that framework;
**production still uses schema v1** because no actual schema change was needed.
For future version changes, register the exact migration and fresh-install
schema before increasing CURRENT_VERSION. Android PackageManager/Keystore
upgrades still need real-device qualification.

## Release compatibility

python3 scripts/release_protocol_note.py --check reads contracts/sync/v1/protocol.json
and the Android SampleLibModels.kt supported-version declaration, checks the
current versioned CHANGELOG section, and emits JSON for GitHub releases.
The release body uses that version-specific changelog section.
