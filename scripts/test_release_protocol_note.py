import json
import tempfile
import unittest
from pathlib import Path
import release_protocol_note as release


class CompatibilityNoteTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "contracts/sync/v1").mkdir(parents=True)
        (self.root / "app/src/main/java/dev/androidjtools/remote/samplelib").mkdir(parents=True)
        (self.root / "contracts/sync/v1/protocol.json").write_text(
            json.dumps({"version": 1, "protocol_versions": ["1"]}))
        self.model = self.root / "app/src/main/java/dev/androidjtools/remote/samplelib/SampleLibModels.kt"
        self.model.write_text('val protocolVersions: List<String> = listOf("1")')
        (self.root / "app/build.gradle.kts").write_text('versionName = "0.2.0-rc.2"')
        self.changelog = self.root / "CHANGELOG.md"
        self.changelog.write_text("## Unreleased\n\n## 0.2.0-rc.2 - 2026-10-23\n")

    def test_matches_contract_client_and_versioned_changelog(self):
        note = release.compatibility(self.root)
        self.assertEqual(note["contract_version"], "1")
        self.assertEqual(note["client_protocol_versions"], ["1"])
        self.assertEqual(note["mutually_supported_protocol_versions"], ["1"])
        self.changelog.write_text(self.changelog.read_text() + note["statement"])
        self.assertEqual(release.generate(self.root, check=True)[0], note)

    def test_rejects_client_contract_mismatch(self):
        self.model.write_text('val protocolVersions: List<String> = listOf("2")')
        with self.assertRaisesRegex(ValueError, "no mutually supported"):
            release.compatibility(self.root)

    def test_rejects_dynamic_client_declaration(self):
        self.model.write_text('val protocolVersions: List<String> = supportedVersions()')
        with self.assertRaisesRegex(ValueError, "Cannot locate"):
            release.compatibility(self.root)

    def test_versioned_section_only(self):
        note = release.compatibility(self.root)
        self.changelog.write_text("## Unreleased\n" + note["statement"] +
                                  "\n## 0.2.0-rc.2 - 2026-10-23\nNot compatible\n")
        with self.assertRaisesRegex(ValueError, "lacks"):
            release.generate(self.root, check=True)


if __name__ == "__main__":
    unittest.main()
