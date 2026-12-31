import tempfile
import unittest
from pathlib import Path

from tandao_file_agent import Journal, execute, move_no_replace, scan, undo_last, validate_root


class FileAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace"
        self.root.mkdir()
        self.canonical_root = self.root.resolve(strict=True)
        self.db = Path(self.tmp.name) / "history.sqlite3"
        self.journal = Journal(self.db)

    def tearDown(self):
        self.journal.close()
        self.tmp.cleanup()

    def test_classifies_and_plans_without_moving(self):
        source = self.root / "paper.pdf"
        source.write_text("research", encoding="utf-8")
        plan, totals, size = scan(self.root)
        self.assertEqual(len(plan), 1)
        self.assertEqual(
            plan[0].destination,
            self.canonical_root / "Documents" / "paper.pdf",
        )
        self.assertTrue(source.exists())
        self.assertEqual(totals["Documents"], 1)
        self.assertEqual(size, 8)

    def test_exact_duplicates_are_flagged(self):
        (self.root / "a.pdf").write_bytes(b"same")
        (self.root / "b.pdf").write_bytes(b"same")
        plan, _, _ = scan(self.root)
        self.assertEqual(len(plan), 2)
        self.assertTrue(all(item.duplicate for item in plan))
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual(moved, 0)
        self.assertEqual(len(errors), 2)

    def test_move_and_undo(self):
        source = self.root / "notes.txt"
        source.write_text("hello", encoding="utf-8")
        plan, _, _ = scan(self.root)
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual((moved, errors), (1, []))
        destination = self.canonical_root / "Documents" / "notes.txt"
        self.assertTrue(destination.exists())
        restored, errors = undo_last(self.journal, self.root)
        self.assertEqual((restored, errors), (1, []))
        self.assertTrue(source.exists())
        self.assertFalse(destination.exists())

    def test_stale_preview_is_rejected(self):
        source = self.root / "notes.txt"
        source.write_text("before", encoding="utf-8")
        plan, _, _ = scan(self.root)
        source.write_text("changed content", encoding="utf-8")
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual(moved, 0)
        self.assertIn("changed since preview", errors[0])

    def test_content_change_with_restored_metadata_is_rejected(self):
        source = self.root / "notes.txt"
        source.write_text("before", encoding="utf-8")
        plan, _, _ = scan(self.root)
        original_stat = source.stat()
        source.write_text("after!", encoding="utf-8")
        import os
        os.utime(source, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual(moved, 0)
        self.assertIn("content changed since preview", errors[0])

    def test_existing_destination_is_not_overwritten(self):
        source = self.root / "notes.txt"
        source.write_text("source", encoding="utf-8")
        plan, _, _ = scan(self.root)
        destination = self.canonical_root / "Documents"
        destination.mkdir()
        (destination / "notes.txt").write_text("keep", encoding="utf-8")
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual(moved, 0)
        self.assertEqual((destination / "notes.txt").read_text(), "keep")
        self.assertTrue(source.exists())
        self.assertTrue(errors)

    def test_move_rejects_source_identity_mismatch_without_losing_source(self):
        source = self.root / "source.txt"
        destination = self.root / "destination.txt"
        source.write_text("keep me", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "identity changed"):
            move_no_replace(source, destination, expected_identity=(0, 0))
        self.assertTrue(source.exists())
        self.assertEqual(source.read_text(encoding="utf-8"), "keep me")
        self.assertFalse(destination.exists())

    def test_unknown_files_are_not_moved(self):
        source = self.root / "opaque.bin"
        source.write_bytes(b"data")
        plan, _, _ = scan(self.root)
        self.assertEqual(plan, [])
        self.assertTrue(source.exists())

    def test_protected_folder_name_is_rejected(self):
        protected = self.root / "Windows"
        protected.mkdir()
        with self.assertRaises(ValueError):
            validate_root(protected)


if __name__ == "__main__":
    unittest.main()
