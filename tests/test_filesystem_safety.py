import tempfile
import unittest
from pathlib import Path

from filesystem_safety import ScanCancelled as SharedScanCancelled, validate_root
from tandao_file_agent import ScanCancelled as AppScanCancelled
from metadata_intelligence import ScanCancelled as MetadataScanCancelled


class FilesystemSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_application_and_metadata_share_one_cancellation_type(self):
        self.assertIs(AppScanCancelled, SharedScanCancelled)
        self.assertIs(MetadataScanCancelled, SharedScanCancelled)

    def test_accepts_existing_non_root_directory(self):
        self.assertEqual(validate_root(self.root), self.root.resolve())

    def test_rejects_home_directory(self):
        with self.assertRaises(ValueError):
            validate_root(Path.home())

    def test_rejects_symlink_root(self):
        link = self.root.parent / "workspace-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic-link creation is not permitted in this environment.")
        with self.assertRaises(ValueError):
            validate_root(link)


if __name__ == "__main__":
    unittest.main()
