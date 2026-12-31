import os
import tempfile
import threading
import unittest
from pathlib import Path

from metadata_intelligence import (
    collect_metadata, search_metadata, detect_relationships, recommend_folders,
    parse_size_mib,
)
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

    def test_search_size_bounds_are_inclusive(self):
        (self.root / "Budget-small.csv").write_bytes(b"x" * 5)
        (self.root / "Budget-large.csv").write_bytes(b"x" * 20)
        (self.root / "Budget-mid.csv").write_bytes(b"x" * 12)
        records = collect_metadata(self.root)
        found = search_metadata(records, "budget", min_size=5, max_size=12)
        self.assertEqual(
            {item.name for item in found},
            {"Budget-small.csv", "Budget-mid.csv"},
        )

    def test_search_rejects_negative_or_reversed_size_bounds(self):
        records = []
        with self.assertRaises(ValueError):
            search_metadata(records, "", min_size=-1)
        with self.assertRaises(ValueError):
            search_metadata(records, "", max_size=-1)
        with self.assertRaises(ValueError):
            search_metadata(records, "", min_size=20, max_size=10)

    def test_parse_size_mib_supports_blank_decimal_and_validation(self):
        self.assertIsNone(parse_size_mib(""))
        self.assertIsNone(parse_size_mib("   "))
        self.assertEqual(parse_size_mib("0.5"), 512 * 1024)
        self.assertEqual(parse_size_mib("2"), 2 * 1024 * 1024)
        for invalid in ("-1", "NaN", "Infinity", "abc"):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    parse_size_mib(invalid)

    def test_time_cluster_explains_adjacent_gap_semantics(self):
        timestamps = (1_700_000_000, 1_700_000_200, 1_700_000_400)
        for name, timestamp in zip(("alpha.txt", "beta.txt", "gamma.txt"), timestamps):
            path = self.root / name
            path.write_text(name, encoding="utf-8")
            os.utime(path, ns=(timestamp * 1_000_000_000, timestamp * 1_000_000_000))
        relationships = detect_relationships(collect_metadata(self.root), time_window_seconds=300)
        temporal = [item for item in relationships if item.kind == "time-cluster"]
        self.assertTrue(temporal)
        self.assertIn("total span may be longer", temporal[0].explanation)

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
