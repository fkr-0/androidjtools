#!/usr/bin/env python3
"""Read-only, fail-closed offline prerequisite probe for Android Kotlin JUnit."""
import argparse
import json
import os
from pathlib import Path

AGP = "com.android.tools.build:gradle:8.5.2"
KOTLIN = "org.jetbrains.kotlin.android:org.jetbrains.kotlin.android.gradle.plugin:1.9.24"


def check(gradle_home: Path, java_home: Path) -> dict:
    base = gradle_home / "caches/modules-2/files-2.1"
    agp = base / "com.android.tools.build/gradle/8.5.2"
    plugin = base / "com.android.application/com.android.application.gradle.plugin/8.5.2"
    kotlin = base / "org.jetbrains.kotlin.android/org.jetbrains.kotlin.android.gradle.plugin/1.9.24"
    wrapper = gradle_home / "wrapper/dists/gradle-8.7-bin"
    # Cache presence is necessary, never sufficient for offline resolution.
    artifacts = {
        "agp_jar": any(agp.glob("**/gradle-8.5.2.jar")),
        "agp_module": any(agp.glob("**/gradle-8.5.2.pom")) or any(agp.glob("**/gradle-8.5.2.module")),
        "agp_plugin_marker": any(plugin.glob("**/*.pom")) or any(plugin.glob("**/*.module")),
        "kotlin_plugin_marker": any(kotlin.glob("**/*.pom")) or any(kotlin.glob("**/*.module")),
        "gradle_8_7": any(wrapper.glob("**/bin/gradle")),
        "java17": (java_home / "bin/java").is_file(),
    }
    # Plugin marker can be present even when the implementation or transitive jars are absent.
    blocked = [name for name, exists in artifacts.items() if not exists]
    return {
        "required_coordinate": AGP,
        "kotlin_plugin_coordinate": KOTLIN,
        "artifact_presence": artifacts,
        "missing": blocked,
        "prerequisites_present": not blocked,
        "offline_resolution_verified": False,
        "kotlin_tests_executed": 0,
        "kotlin_tests_expected": 7,
        "status": "blocked_missing_local_prerequisites" if blocked else "attempt_required",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gradle-home", type=Path, default=Path(os.environ.get("GRADLE_USER_HOME", "~/.gradle")).expanduser())
    parser.add_argument("--java-home", type=Path, default=Path("/usr/lib/jvm/java-17-openjdk"))
    args = parser.parse_args()
    result = check(args.gradle_home, args.java_home)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 3 if result["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
