import tempfile
import threading
import unittest
from pathlib import Path

from metadata_intelligence import collect_metadata, search_metadata, detect_relationships, recommend_folders
from tandao_file_agent import ScanCancelled


class MetadataIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_collect_metadata_does_not_read_file_contents(self):
        (self.root / "Project Plan.txt").write_text("private body", encoding="utf-8")
        records = collect_metadata(self.root)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].name, "Project Plan.txt")
        self.assertFalse(hasattr(records[0], "content"))

    def test_search_filters_by_name_extension_and_size(self):
        (self.root / "Budget.xlsx").write_bytes(b"x" * 20)
        (self.root / "Budget.csv").write_bytes(b"x" * 5)
        (self.root / "Notes.txt").write_text("notes", encoding="utf-8")
        records = collect_metadata(self.root)
        found = search_metadata(records, "budget", suffix="xlsx", min_size=10)
        self.assertEqual([item.name for item in found], ["Budget.xlsx"])
        self.assertEqual(search_metadata(records, "BUDGET"), search_metadata(records, "budget"))

    def test_detects_same_stem_across_extensions(self):
        (self.root / "proposal.docx").write_text("a")
        (self.root / "proposal.pdf").write_text("b")
        records = collect_metadata(self.root)
        relations = detect_relationships(records)
        self.assertTrue(any(r.kind == "shared-name" and len(r.paths) == 2 for r in relations))

    def test_detects_temporal_clusters_as_low_confidence_hints(self):
        for name in ("a.txt", "b.txt", "c.txt"):
            (self.root / name).write_text(name)
        records = collect_metadata(self.root)
        relations = detect_relationships(records, time_window_seconds=3600)
        temporal = [r for r in relations if r.kind == "time-cluster"]
        self.assertTrue(temporal)
        self.assertLess(temporal[0].confidence, 0.7)

    def test_recommendations_require_minimum_evidence(self):
        for name in ("a.pdf", "b.docx", "c.txt"):
            (self.root / name).write_text(name)
        recommendations = recommend_folders(collect_metadata(self.root))
        self.assertTrue(any(r.category == "Documents" and r.file_count == 3 for r in recommendations))

    def test_collection_honours_cancellation(self):
        (self.root / "one.txt").write_text("one")
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(ScanCancelled):
            collect_metadata(self.root, cancel_event=cancel)


if __name__ == "__main__":
    unittest.main()
