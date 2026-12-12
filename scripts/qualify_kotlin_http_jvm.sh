#!/usr/bin/env bash
# Run real Kotlin HTTP contracts against an exact, clean disposable Sample Lib export.
# Requires a pre-provisioned Python environment with Sample Lib dependencies.
# Usage: bash scripts/qualify_kotlin_http_jvm.sh CHECKOUT FULL_SHA PYTHON EVIDENCE_DIR
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
checkout="$(realpath "$1")"
revision="$2"
python="$(realpath -s "$3")"
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
[[ "$(git -C "$checkout" rev-parse "$revision^{commit}")" == "$revision" ]]
[[ -x "$python" ]]
# A new directory only. Never reuse an existing server or database.
mkdir "$4"
work="$(realpath "$4")"
mkdir "$work/src-export" "$work/home"
pid=""
cleanup() {
  if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
git -C "$checkout" archive "$revision" src pyproject.toml | tar -x -C "$work/src-export"
printf '%s\n' "$revision" > "$work/backend-revision.txt"
cd "$work/src-export"
env -i HOME="$work/home" PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  "$python" -I "$repo/scripts/seed_live_samplelib.py" "$work/src-export" "$work/data" > "$work/seed.log"
port="$("$python" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')"
code="$("$python" -c 'import secrets; print(f"{secrets.randbelow(10**6):06d}")')"
secret="$("$python" -c 'import secrets; print(secrets.token_hex(32))')"
env -i HOME="$work/home" PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$work/src-export/src" SAMPLE_LIB_DATA_ROOT="$work/data" \
  SAMPLE_LIB_DATABASE_PATH="$work/data/sample-lib.sqlite3" \
  SAMPLE_LIB_ANDROID_SYNC_SECRET="$secret" SAMPLE_LIB_ANDROID_PAIRING_CODE="$code" \
  SAMPLE_LIB_OVERTONE_WS_URL=ws://127.0.0.1:1 \
  "$python" -m uvicorn sample_lib.api:app --host 127.0.0.1 --port "$port" > "$work/server.log" 2>&1 &
pid=$!
ready=0
for _ in $(seq 1 40); do
  if curl -fs --max-time 1 "http://127.0.0.1:$port/healthz" >/dev/null; then ready=1; break; fi
  kill -0 "$pid" 2>/dev/null || break
  sleep .5
done
[[ "$ready" == 1 ]] || { echo "Disposable server startup failed; see server.log" >&2; exit 1; }
cd "$repo"
export SAMPLE_LIB_LIVE_URL="http://127.0.0.1:$port" SAMPLE_LIB_LIVE_PAIRING_CODE="$code"
# Only pinned offline dependencies; do not install on a device.
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/android-sdk}"
./gradlew --offline --no-daemon --max-workers=1 \
  -Dorg.gradle.jvmargs="-Xmx768m -XX:MaxMetaspaceSize=384m" \
  -Pkotlin.compiler.execution.strategy=in-process --console=plain \
  :app:cleanTestDebugUnitTest :app:testDebugUnitTest \
  --tests '*AndroidSyncInteropQualificationTest' \
  --tests '*SampleLibAnalysisProtocolTest' \
  --tests '*SampleLibHttpTransportPathTest' \
  --tests '*SampleLibWireLiveQualificationTest' \
  --tests '*SampleLibLiveContractTest' > "$work/gradle.log" 2>&1 || build_status=$?
# Keep actual reports even on failure; never report absent or skipped XML as pass.
cp -n app/build/test-results/testDebugUnitTest/TEST-*.xml "$work/" 2>/dev/null || true
if [[ "${build_status:-0}" != 0 ]]; then exit "$build_status"; fi
"$python" -I - "$work" <<'PY'
import pathlib, shutil, sys, xml.etree.ElementTree as ET
out = pathlib.Path(sys.argv[1])
root = pathlib.Path("app/build/test-results/testDebugUnitTest")
for cls, minimum in [("AndroidSyncInteropQualificationTest", 7), ("SampleLibWireLiveQualificationTest", 3), ("SampleLibLiveContractTest", 21), ("SampleLibAnalysisProtocolTest", 13), ("SampleLibHttpTransportPathTest", 4)]:
    files = list(root.glob(f"TEST-*{cls}.xml"))
    if len(files) != 1:
        raise SystemExit(f"{cls}: missing or ambiguous JUnit XML")
    f = files[0]
    shutil.copy2(f, out / f.name)
    s = ET.parse(f).getroot().attrib
    n, failures, errors, skipped = (int(s.get(k, 0)) for k in ("tests", "failures", "errors", "skipped"))
    print(f"{cls}: {n} tests, {failures} failures, {errors} errors, {skipped} skipped")
    if n < minimum or failures or errors or skipped:
        raise SystemExit(f"{cls}: gate failed")
PY
