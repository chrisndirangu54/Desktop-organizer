import os
import sys
import tempfile
import unittest
from unittest.mock import patch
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

    def test_windows_protected_names_only_apply_on_windows(self):
        protected = self.root / "Windows"
        protected.mkdir()
        if os.name == "nt":
            with self.assertRaises(ValueError):
                validate_root(protected)
        else:
            self.assertEqual(validate_root(protected), protected.resolve())

    @unittest.skipUnless(sys.platform == "darwin", "macOS system path check")
    def test_rejects_macos_system_root(self):
        with self.assertRaises(ValueError):
            validate_root(Path("/System"))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux system path check")
    def test_rejects_linux_system_root(self):
        with self.assertRaises(ValueError):
            validate_root(Path("/etc"))

    def test_rejects_macos_user_library_when_running_on_other_platform(self):
        home = self.root / "mac-home"
        library_folder = home / "Library" / "Preferences"
        library_folder.mkdir(parents=True)
        with (
            patch("filesystem_safety.sys.platform", "darwin"),
            patch("filesystem_safety.tempfile.gettempdir", return_value="/private/var/folders/test/T"),
            patch.object(Path, "home", return_value=home),
        ):
            with self.assertRaises(ValueError):
                validate_root(library_folder)


if __name__ == "__main__":
    unittest.main()
