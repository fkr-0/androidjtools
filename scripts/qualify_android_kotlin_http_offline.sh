#!/usr/bin/env bash
# Reproducible, bounded Kotlin HTTP JUnit gate; never downloads or edits app sources.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$(pwd -P)"
candidate="${ANDROID_HTTP_CANDIDATE:-3b7eb7a21f04f1688dd59d10b814fb7881c2df37}"
java_home="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk}"
gradle_home="${GRADLE_USER_HOME:-$HOME/.gradle}"
if [[ ! -x "$java_home/bin/java" ]]; then
  echo "BLOCKED Java 17 not found: $java_home" >&2; exit 3
fi
if ! python3 scripts/check_agp_availability.py --gradle-home "$gradle_home" --java-home "$java_home"; then
  echo "BLOCKED: 0/7 Kotlin tests executed; missing cached AGP/plugin coordinate(s); no network attempted." >&2
  exit 3
fi
if [[ "$(df -Pk "$root" | awk 'END {print $4}')" -lt 2097152 ]]; then
  echo "BLOCKED: less than 2 GiB free; refusing Gradle build." >&2; exit 3
fi
git cat-file -e "$candidate^{commit}"
tmp="$(mktemp -d -t android-kotlin-http-XXXXXXXX)"
cleanup() {
  git -C "$root" worktree remove --force "$tmp" >/dev/null 2>&1 || true
  rmdir "$tmp" >/dev/null 2>&1 || true
}
trap cleanup EXIT
git worktree add --detach "$tmp" "$candidate" >/dev/null
test -f "$tmp/app/src/test/java/dev/androidjtools/remote/samplelib/AndroidSyncInteropQualificationTest.kt"
cd "$tmp"
# Explicitly offline; only focused tests; local Java17, bounded memory and workers.
JAVA_HOME="$java_home" GRADLE_USER_HOME="$gradle_home" \
  ./gradlew --offline --no-daemon --max-workers=1 \
  -Dorg.gradle.jvmargs="-Xmx768m -XX:MaxMetaspaceSize=384m" \
  :app:testDebugUnitTest --tests 'dev.androidjtools.remote.samplelib.AndroidSyncInteropQualificationTest'
python3 - <<'PY'
from pathlib import Path
import xml.etree.ElementTree as ET
files=list(Path('app/build/test-results/testDebugUnitTest').glob('TEST-*AndroidSyncInteropQualificationTest.xml'))
if len(files)!=1:
    raise SystemExit("BLOCKED: expected exactly one focused test XML, found "+str(len(files)))
root=ET.parse(files[0]).getroot()
count=int(root.attrib.get("tests",0)); failed=int(root.attrib.get("failures",0))+int(root.attrib.get("errors",0)); skipped=int(root.attrib.get("skipped",0))
print(f"Kotlin HTTP JUnit receipt: {count} executed, {failed} failures/errors, {skipped} skipped")
if (count,failed,skipped)!=(7,0,0):
    raise SystemExit("FAIL: Kotlin 7/7 gate not satisfied")
PY
