"""Contract tests for gate integrity, especially its false-green prevention."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("agp_probe", ROOT / "scripts/check_agp_availability.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class QualifierTest(unittest.TestCase):
    def test_missing_cache_is_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            result = MODULE.check(Path(td), Path(td) / "java")
            self.assertFalse(result["prerequisites_present"])
            self.assertEqual(result["status"], "blocked_missing_local_prerequisites")
            self.assertEqual(result["kotlin_tests_executed"], 0)

    def test_only_markers_is_not_false_green(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / "caches/modules-2/files-2.1/com.android.application/com.android.application.gradle.plugin/8.5.2/x").mkdir(parents=True)
            (home / "caches/modules-2/files-2.1/com.android.application/com.android.application.gradle.plugin/8.5.2/x/marker.pom").touch()
            result = MODULE.check(home, home / "java")
            self.assertFalse(result["prerequisites_present"])
            self.assertFalse(result["artifact_presence"]["agp_jar"])
            self.assertEqual(result["kotlin_tests_executed"], 0)

    def test_complete_synthetic_cache_still_requires_execution(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for relative in [
                "caches/modules-2/files-2.1/com.android.tools.build/gradle/8.5.2/x/gradle-8.5.2.jar",
                "caches/modules-2/files-2.1/com.android.tools.build/gradle/8.5.2/x/gradle-8.5.2.pom",
                "caches/modules-2/files-2.1/com.android.application/com.android.application.gradle.plugin/8.5.2/x/marker.pom",
                "caches/modules-2/files-2.1/org.jetbrains.kotlin.android/org.jetbrains.kotlin.android.gradle.plugin/1.9.24/x/marker.pom",
                "wrapper/dists/gradle-8.7-bin/hash/gradle-8.7/bin/gradle",
            ]:
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            java = home / "jdk/bin/java"
            java.parent.mkdir(parents=True)
            java.touch()
            result = MODULE.check(home, home / "jdk")
            self.assertTrue(result["prerequisites_present"])
            self.assertFalse(result["offline_resolution_verified"])
            self.assertEqual(result["status"], "attempt_required")
            self.assertEqual(result["kotlin_tests_executed"], 0)

    def test_cli_nonzero_on_empty_cache(self):
        with tempfile.TemporaryDirectory() as td:
            run = subprocess.run([sys.executable, str(ROOT / "scripts/check_agp_availability.py"),
                                  "--gradle-home", td, "--java-home", td], capture_output=True, text=True)
            self.assertEqual(run.returncode, 3)
            self.assertIn("gradle:8.5.2", run.stdout)


if __name__ == "__main__":
    unittest.main()
