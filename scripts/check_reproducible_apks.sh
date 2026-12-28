#!/usr/bin/env bash
# Build twice from the same checkout with unchanged signing inputs and compare the release APK.
# The debug APK is assembled only because later CI steps upload it after this clean build.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"
revision="$(git rev-parse --verify HEAD)"
check_revision() {
  if [[ "$(git rev-parse HEAD)" != "$revision" ]]; then
    echo "Source HEAD changed while checking reproducibility; retry from a stable revision." >&2
    exit 2
  fi
}
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for pass in first second; do
  check_revision
  ./gradlew --no-daemon :app:clean :app:assembleDebug :app:assembleRelease "-PrequireReleaseSigning=${REQUIRE_RELEASE_SIGNING:-false}"
  mkdir -p "$tmp/$pass"
  cp app/build/outputs/apk/release/app-release.apk "$tmp/$pass/"
  check_revision
done
check_revision
python3 scripts/verify_apk_reproducible.py "$tmp/first" "$tmp/second" --out "${REPRODUCIBILITY_REPORT:-$repo/app/build/reports/reproducible-apks.json}"
