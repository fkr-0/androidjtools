import tempfile
import unittest
import zipfile
from pathlib import Path
import verify_apk_reproducible as apks


class ApkReproducibilityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a, self.b = (Path(tmp.name) / x for x in ("a", "b"))
        self.a.mkdir()
        self.b.mkdir()
        for directory in (self.a, self.b):
            for name in apks.NAMES:
                self.write_apk(directory / name, b"one")

    @staticmethod
    def write_apk(path, data, dt=(1980, 1, 1, 0, 0, 0)):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(zipfile.ZipInfo("AndroidManifest.xml", date_time=dt), data)

    def test_matching_apks_pass(self):
        self.assertEqual(len(apks.verify(self.a, self.b)["variants"]), 1)

    def test_hash_mismatch_fails(self):
        self.write_apk(self.b / "app-release.apk", b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
            apks.verify(self.a, self.b)

    def test_timestamp_mismatch_fails(self):
        self.write_apk(self.b / "app-release.apk", b"one", (2020, 1, 1, 0, 0, 0))
        with self.assertRaisesRegex(ValueError, "ZIP entry order"):
            apks.verify(self.a, self.b)

    def test_non_member_bytes_are_detected(self):
        with zipfile.ZipFile(self.b / "app-release.apk", "a") as archive:
            archive.comment = b"extra envelope bytes"
        with self.assertRaisesRegex(ValueError, "ZIP member contents match"):
            apks.verify(self.a, self.b)

    def test_missing_variant_fails(self):
        (self.b / "app-release.apk").unlink()
        with self.assertRaisesRegex(ValueError, "Missing assembled"):
            apks.verify(self.a, self.b)


if __name__ == "__main__":
    unittest.main()
