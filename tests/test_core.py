import tempfile
import unittest
from unittest.mock import patch
import io
import os
import json
import sqlite3
import threading
from pathlib import Path

from tandao_file_agent import CATEGORIES, REMOVED_FOLDER, Journal, OperationCancelled, ScanCancelled, app_data_directory, classify_with_local_ollama, duplicate_removals, execute, move_no_replace, open_folder_in_file_manager, scan, sha256_file, undo_batch, undo_last, validate_root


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

    def test_macos_app_data_uses_application_support(self):
        home = Path("/Users/example")
        self.assertEqual(
            app_data_directory("darwin", home, {}),
            home / "Library" / "Application Support" / "TandaoFileIntelligence",
        )

    def test_linux_app_data_respects_xdg_data_home(self):
        home = Path("/home/example")
        xdg_data_home = home / "data"
        self.assertEqual(
            app_data_directory("linux", home, {"XDG_DATA_HOME": str(xdg_data_home)}),
            xdg_data_home / "TandaoFileIntelligence",
        )

    def test_macos_opens_selected_folder_in_finder(self):
        folder = Path("/Users/example/Downloads")
        with patch("tandao_file_agent.subprocess.Popen") as popen:
            open_folder_in_file_manager(folder, "darwin")
        popen.assert_called_once_with(["open", str(folder)])

    def test_linux_opens_selected_folder_with_xdg_open(self):
        folder = Path("/home/example/Downloads")
        with patch("tandao_file_agent.subprocess.Popen") as popen:
            open_folder_in_file_manager(folder, "linux")
        popen.assert_called_once_with(["xdg-open", str(folder)])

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

    def test_exact_duplicates_are_flagged_and_all_copies_move(self):
        (self.root / "a.pdf").write_bytes(b"same")
        (self.root / "b.pdf").write_bytes(b"same")
        plan, _, _ = scan(self.root)
        self.assertEqual(len(plan), 2)
        self.assertTrue(all(item.duplicate for item in plan))
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual(moved, 2)
        self.assertEqual(errors, [])
        for name in ("a.pdf", "b.pdf"):
            self.assertEqual((self.root / "Documents" / name).read_bytes(), b"same")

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

    def test_local_ai_uses_loopback_and_accepts_confident_allowed_category(self):
        source = self.root / "notes.txt"
        source.write_text("Quarterly revenue forecast and expense table", encoding="utf-8")
        body = json.dumps({"response": json.dumps({"category": "Spreadsheets", "confidence": 0.92})}).encode()
        class FakeResponse(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *args): self.close()
        with patch("tandao_file_agent.urllib.request.urlopen", return_value=FakeResponse(body)) as open_url:
            result = classify_with_local_ollama(source, "qwen2.5:3b")
        self.assertEqual(result, ("Spreadsheets", 0.92))
        self.assertEqual(open_url.call_args.args[0].full_url, "http://127.0.0.1:11434/api/generate")

    def test_local_ai_rejects_low_confidence_and_invalid_categories(self):
        source = self.root / "notes.txt"
        source.write_text("some text", encoding="utf-8")
        for response in [
            {"category": "Code", "confidence": 0.4},
            {"category": "DeleteEverything", "confidence": 0.99},
        ]:
            body = json.dumps({"response": json.dumps(response)}).encode()
            class FakeResponse(io.BytesIO):
                def __enter__(self): return self
                def __exit__(self, *args): self.close()
            with patch("tandao_file_agent.urllib.request.urlopen", return_value=FakeResponse(body)):
                self.assertIsNone(classify_with_local_ollama(source, "local-model"))

    def test_local_ai_skips_oversized_text(self):
        source = self.root / "large.txt"
        source.write_bytes(b"x" * (48 * 1024 + 1))
        with patch("tandao_file_agent.urllib.request.urlopen") as open_url:
            self.assertIsNone(classify_with_local_ollama(source, "local-model"))
        open_url.assert_not_called()

    def test_scan_uses_confident_local_ai_category_in_preview(self):
        source = self.root / "notes.txt"
        source.write_text("Revenue,Cost,Margin\n100,60,40", encoding="utf-8")
        with patch("tandao_file_agent.classify_with_local_ollama", return_value=("Spreadsheets", 0.91)):
            plan, totals, _ = scan(self.root, local_ai_model="local-model")
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0].destination, self.canonical_root / "Spreadsheets" / "notes.txt")
        self.assertEqual(plan[0].classification_source, "local AI")
        self.assertEqual(plan[0].confidence, 0.91)
        self.assertEqual(totals["Spreadsheets"], 1)

    def test_scan_falls_back_to_extension_when_local_ai_unavailable(self):
        source = self.root / "notes.txt"
        source.write_text("some text", encoding="utf-8")
        with patch("tandao_file_agent.classify_with_local_ollama", return_value=None):
            plan, _, _ = scan(self.root, local_ai_model="local-model")
        self.assertEqual(plan[0].destination, self.canonical_root / "Documents" / "notes.txt")
        self.assertEqual(plan[0].classification_source, "extension")

    def test_incremental_index_reuses_digest_for_unchanged_file(self):
        source = self.root / "notes.txt"
        source.write_text("stable content", encoding="utf-8")
        index_path = Path(self.tmp.name) / "scan-index.sqlite3"
        first, _, _ = scan(self.root, index_path=index_path)
        self.assertEqual(len(first), 1)
        with patch("tandao_file_agent.sha256_file") as hash_file:
            second, _, _ = scan(self.root, index_path=index_path)
        hash_file.assert_not_called()
        self.assertEqual(first[0].fingerprint, second[0].fingerprint)
        db = sqlite3.connect(index_path)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(scan_index)")}
        finally:
            db.close()
        self.assertNotIn("content", columns)
        self.assertIn("sha256", columns)

    def test_incremental_index_invalidates_changed_metadata(self):
        source = self.root / "notes.txt"
        source.write_text("before", encoding="utf-8")
        index_path = Path(self.tmp.name) / "scan-index.sqlite3"
        scan(self.root, index_path=index_path)
        source.write_text("after!", encoding="utf-8")
        with patch("tandao_file_agent.sha256_file", wraps=__import__("tandao_file_agent").sha256_file) as hash_file:
            scan(self.root, index_path=index_path)
        hash_file.assert_called_once()
        self.assertEqual(Path(hash_file.call_args.args[0]).resolve(), source.resolve())

    def test_cached_fingerprint_does_not_bypass_move_time_revalidation(self):
        source = self.root / "notes.txt"
        source.write_text("before", encoding="utf-8")
        index_path = Path(self.tmp.name) / "scan-index.sqlite3"
        plan, _, _ = scan(self.root, index_path=index_path)
        original_stat = source.stat()
        source.write_text("after!", encoding="utf-8")
        import os
        os.utime(source, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        cached_plan, _, _ = scan(self.root, index_path=index_path)
        self.assertEqual(plan[0].fingerprint, cached_plan[0].fingerprint)
        moved, errors = execute(cached_plan, self.root, self.journal)
        self.assertEqual(moved, 0)
        self.assertIn("content changed since preview", errors[0])
        self.assertTrue(source.exists())

    def test_move_operation_cancels_between_atomic_file_moves(self):
        first = self.root / "first.txt"
        second = self.root / "second.txt"
        first.write_text("first content", encoding="utf-8")
        second.write_text("different second content", encoding="utf-8")
        plan, _, _ = scan(self.root)
        cancel = threading.Event()
        progress = []

        def report(completed, total, name):
            progress.append((completed, total, name))
            if completed == 1:
                cancel.set()

        with self.assertRaises(OperationCancelled) as caught:
            execute(plan, self.root, self.journal, progress=report, cancel_event=cancel)

        self.assertEqual(caught.exception.succeeded, 1)
        self.assertEqual(caught.exception.processed, 1)
        self.assertEqual(len(progress), 2)
        self.assertEqual(sum(path.exists() for path in (first, second)), 1)
        self.assertEqual(sum(path.exists() for path in (
            self.canonical_root / "Documents" / "first.txt",
            self.canonical_root / "Documents" / "second.txt",
        )), 1)

    def test_undo_operation_cancels_between_atomic_restores(self):
        (self.root / "first.txt").write_text("first content", encoding="utf-8")
        (self.root / "second.txt").write_text("different second content", encoding="utf-8")
        plan, _, _ = scan(self.root)
        moved, errors = execute(plan, self.root, self.journal)
        self.assertEqual((moved, errors), (2, []))
        cancel = threading.Event()

        def report(completed, total, name):
            if completed == 1:
                cancel.set()

        with self.assertRaises(OperationCancelled) as caught:
            undo_last(self.journal, self.root, progress=report, cancel_event=cancel)

        self.assertEqual(caught.exception.succeeded, 1)
        self.assertEqual(caught.exception.processed, 1)
        self.assertEqual(sum(path.exists() for path in (
            self.root / "first.txt", self.root / "second.txt",
        )), 1)
        self.assertEqual(sum(path.exists() for path in (
            self.canonical_root / "Documents" / "first.txt",
            self.canonical_root / "Documents" / "second.txt",
        )), 1)

    def test_hashing_can_be_cancelled_between_chunks(self):
        source = self.root / "large.txt"
        source.write_bytes(b"x" * 32)
        cancel = threading.Event()

        class CancellingStream(io.BytesIO):
            def read(self, size=-1):
                chunk = super().read(size)
                if chunk:
                    cancel.set()
                return chunk

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        with patch("pathlib.Path.open", return_value=CancellingStream(b"abcdefgh")):
            with self.assertRaises(ScanCancelled):
                sha256_file(source, chunk_size=4, cancel_event=cancel)

    def test_scan_reports_progress_and_stops_when_cancelled(self):
        (self.root / "one.txt").write_text("one", encoding="utf-8")
        (self.root / "two.txt").write_text("two", encoding="utf-8")
        cancel = threading.Event()
        progress = []
        def report(count, path):
            progress.append((count, path))
            cancel.set()
        with self.assertRaises(ScanCancelled):
            scan(self.root, progress=report, cancel_event=cancel)
        self.assertEqual(progress[0][0], 1)
        self.assertTrue(progress[0][1].endswith("one.txt") or progress[0][1].endswith("two.txt"))

    def test_any_batch_can_be_undone_and_history_tracks_it(self):
        for name in ("first.txt", "second.txt"):
            (self.root / name).write_text(name, encoding="utf-8")
            plan, _, _ = scan(self.root, recursive=False)
            self.assertEqual(execute(plan, self.root, self.journal), (1, []))
        newest, oldest = self.journal.history()
        self.assertEqual((oldest.root, oldest.total, oldest.remaining), (self.canonical_root, 1, 1))
        self.assertEqual(undo_batch(self.journal, self.root, oldest.batch), (1, []))
        self.assertTrue((self.root / "first.txt").exists())
        self.assertTrue((self.root / "Documents" / "second.txt").exists())
        self.assertEqual([e.remaining for e in self.journal.history()], [1, 0])
        self.assertEqual(undo_batch(self.journal, self.root, oldest.batch), (0, []))

    def test_undo_batch_never_overwrites_and_stays_retryable(self):
        source = self.root / "a.txt"
        source.write_text("old", encoding="utf-8")
        plan, _, _ = scan(self.root)
        execute(plan, self.root, self.journal)
        source.write_text("new", encoding="utf-8")
        entry = self.journal.history()[0]
        restored, errors = undo_batch(self.journal, self.root, entry.batch)
        self.assertEqual((restored, len(errors)), (0, 1))
        self.assertEqual(source.read_text(encoding="utf-8"), "new")
        self.assertEqual(self.journal.history()[0].remaining, 1)

    def test_3d_models_are_organized(self):
        for name in ("car.glb", "ROBOT.STEP", "scene.gltf"):
            (self.root / name).write_text(name, encoding="utf-8")
        plan, _, _ = scan(self.root)
        self.assertEqual({c.source.name for c in plan}, {"car.glb", "ROBOT.STEP"})
        self.assertEqual({c.destination.parent.name for c in plan}, {"3D models"})

    def test_name_conflicts_are_flagged_in_preview(self):
        for name, content in [("Documents/a.txt", "kept"), ("a.txt", "new"),
                              ("x/b.txt", "one"), ("y/B.txt", "two")]:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8")
        plan, _, _ = scan(self.root)
        self.assertTrue(next(c for c in plan if c.source.name == "a.txt").conflict)
        self.assertEqual(sum(c.conflict for c in plan if c.source.name.lower() == "b.txt"), 1)
        moved, errors = execute([c for c in plan if c.movable], self.root, self.journal)
        self.assertEqual((moved, errors), (1, []))

    def test_non_recursive_scan_ignores_subfolders(self):
        (self.root / "project").mkdir()
        (self.root / "project" / "main.py").write_text("x", encoding="utf-8")
        (self.root / "loose.py").write_text("y", encoding="utf-8")
        plan, _, _ = scan(self.root, recursive=False)
        self.assertEqual([c.source.name for c in plan], ["loose.py"])

    def plan_names(self, **options):
        return {c.source.name: c.destination.parent.name for c in scan(self.root, **options)[0]}

    def test_every_type_gets_a_folder_and_unknown_ones_go_to_other(self):
        for name in ("opaque.bin", "setup.exe", "no extension", "photo.HEIC", "book.epub", "disk.iso"):
            (self.root / name).write_bytes(name.encode())
        self.assertEqual(self.plan_names(), {
            "opaque.bin": "Other", "setup.exe": "Other", "no extension": "Other",
            "photo.HEIC": "Images", "book.epub": "Documents", "disk.iso": "Archives",
        })

    def test_no_extension_belongs_to_two_categories(self):
        every = [ext for group in CATEGORIES.values() for ext in group]
        self.assertEqual(len(every), len(set(every)))

    def test_fragile_files_stay_put(self):
        for name in ("movie.mp4.crdownload", "App.lnk", ".env", "~$deck.pptx", "scene.gltf", "scene.bin", "tool.exe", "tool.dll"):
            (self.root / name).write_bytes(name.encode())
        hidden = self.root / "desktop.ini"
        hidden.write_bytes(b"x")
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(hidden), 2)
        else:
            hidden.unlink()
        self.assertEqual(self.plan_names(), {})

    def test_unknown_files_in_subfolders_are_left_even_when_included(self):
        (self.root / "app").mkdir()
        (self.root / "app" / "data.pak").write_bytes(b"1")
        (self.root / "app" / "manual.pdf").write_bytes(b"2")
        self.assertEqual(self.plan_names(recursive=True), {"manual.pdf": "Documents"})

    def remove_duplicates(self, **options):
        return execute(duplicate_removals(scan(self.root, **options)[0], self.root), self.root, self.journal)

    def test_removing_duplicates_keeps_one_copy_and_undo_restores_the_rest(self):
        names = ("report (1).pdf", "report - Copy.pdf", "report.pdf")
        for name in names:
            (self.root / name).write_bytes(b"same")
        (self.root / "other.pdf").write_bytes(b"different")
        self.assertEqual(self.remove_duplicates(), (2, []))
        aside = self.root / REMOVED_FOLDER
        self.assertTrue((self.root / "report.pdf").exists())
        self.assertTrue((self.root / "other.pdf").exists())
        self.assertEqual(sorted(p.name for p in aside.iterdir()), ["report (1).pdf", "report - Copy.pdf"])
        entry, = self.journal.history()
        self.assertTrue(entry.duplicates)
        self.assertEqual(entry.root, self.canonical_root)
        self.assertEqual(undo_batch(self.journal, self.root, entry.batch), (2, []))
        for name in names:
            self.assertEqual((self.root / name).read_bytes(), b"same")

    def test_copy_already_in_its_folder_is_the_one_kept(self):
        (self.root / "Documents").mkdir()
        (self.root / "Documents" / "bill.pdf").write_bytes(b"same")
        (self.root / "bill.pdf").write_bytes(b"same")
        plan, _, _ = scan(self.root, recursive=False)
        self.assertTrue(plan[0].conflict)
        self.assertEqual(plan[0].duplicate_of, self.canonical_root / "Documents" / "bill.pdf")
        self.assertEqual(self.remove_duplicates(recursive=False), (1, []))
        self.assertTrue((self.root / "Documents" / "bill.pdf").exists())
        self.assertTrue((self.root / REMOVED_FOLDER / "bill.pdf").exists())

    def test_last_copy_is_never_removed_if_the_kept_one_changes_or_goes(self):
        for change in (lambda p: p.unlink(), lambda p: p.write_bytes(b"edit")):
            with self.subTest():
                keep, extra = self.root / "a.pdf", self.root / "a (1).pdf"
                keep.write_bytes(b"same")
                extra.write_bytes(b"same")
                moves = duplicate_removals(scan(self.root)[0], self.root)
                change(keep)
                moved, errors = execute(moves, self.root, self.journal)
                self.assertEqual(moved, 0)
                self.assertIn("so this one was kept", errors[0])
                self.assertEqual(extra.read_bytes(), b"same")

    def test_removed_copies_get_free_names_and_are_not_scanned_again(self):
        for folder in ("x", "y", "z"):
            (self.root / folder).mkdir()
            (self.root / folder / "same.pdf").write_bytes(b"same")
        self.assertEqual(self.remove_duplicates(recursive=True), (2, []))
        self.assertEqual(sorted(p.name for p in (self.root / REMOVED_FOLDER).iterdir()), ["same (2).pdf", "same.pdf"])
        plan, _, _ = scan(self.root, recursive=True)
        self.assertEqual([c.duplicate_of for c in plan], [None])

    def test_empty_files_are_not_duplicates(self):
        (self.root / "a.txt").touch()
        (self.root / "b.txt").touch()
        self.assertEqual(duplicate_removals(scan(self.root)[0], self.root), [])

    def test_protected_folder_name_is_rejected(self):
        protected = self.root / "Windows"
        protected.mkdir()
        if os.name == "nt":
            with self.assertRaises(ValueError):
                validate_root(protected)
        else:
            self.assertEqual(validate_root(protected), protected.resolve())


if __name__ == "__main__":
    unittest.main()
