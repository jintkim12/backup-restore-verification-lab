import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from run_drill import run_drill, write_evidence
from verify import fingerprint, load_baseline, verify


class DrillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {case["key"]: case for case in run_drill()["cases"]}

    def test_reference_releases_all_expected_files(self):
        reference = self.cases["reference"]
        self.assertEqual(reference["decision"], "RELEASE")
        self.assertEqual(reference["files_copied"], 5)
        self.assertTrue(all(row["status"] == "MATCH" for row in reference["files"]))

    def test_equal_size_change_has_different_digest(self):
        case = self.cases["same-size"]
        changed, = [row for row in case["files"] if row["status"] != "MATCH"]
        self.assertEqual((case["decision"], changed["status"]), ("HOLD", "CHANGED"))
        self.assertEqual(changed["expected"]["bytes"], changed["observed"]["bytes"])
        self.assertNotEqual(changed["expected"]["sha256"], changed["observed"]["sha256"])

    def test_completed_transfer_can_omit_a_file(self):
        case = self.cases["omission"]
        missing, = [row for row in case["files"] if row["status"] == "MISSING"]
        self.assertEqual((missing["path"], missing["observed"]), ("handoff/escalation.csv", None))
        self.assertEqual((case["files_copied"], case["copy_completed"], case["decision"]), (4, True, "HOLD"))

    def test_extra_file_blocks_an_otherwise_intact_restore(self):
        case = self.cases["additional"]
        self.assertEqual((case["files_copied"], case["decision"]), (6, "HOLD"))
        self.assertEqual(sum(row["status"] == "MATCH" for row in case["files"]), 5)
        extra, = [row for row in case["files"] if row["status"] == "UNEXPECTED"]
        self.assertIsNone(extra["expected"])

    def test_binary_readback_across_blocks_and_empty_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = bytes(range(256)) * 300
            for name, data in [("binary", raw), ("empty", b"")]:
                path = root / name
                path.write_bytes(data)
                self.assertEqual(fingerprint(path), {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    def test_manifest_rejects_duplicate_and_escaping_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "baseline.json"
            for names in [["a", "a"], ["../a"], ["/a"], ["C:/a"], ["a/../b"], []]:
                with self.subTest(names=names):
                    entries = [{"path": n, "bytes": 0, "sha256": "0" * 64} for n in names]
                    path.write_text(json.dumps({"snapshot": "test", "files": entries}))
                    with self.assertRaises(ValueError):
                        load_baseline(path)

    def test_same_name_in_different_directories_is_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("one", "two"):
                (root / name).mkdir()
                (root / name / "file").write_bytes(b"value")
            rows = verify(root, {"one/file": fingerprint(root / "one/file")})
            self.assertEqual([(r["path"], r["status"]) for r in rows],
                             [("one/file", "MATCH"), ("two/file", "UNEXPECTED")])

    def test_reports_are_repeatable_and_machine_readable(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            result = write_evidence(directory)
            first = {p.name: p.read_bytes() for p in directory.iterdir()}
            write_evidence(directory)
            self.assertEqual(first, {p.name: p.read_bytes() for p in directory.iterdir()})
            self.assertEqual(json.loads(first["readback.json"]), result)
            for case in result["cases"]:
                self.assertIn(case["title"].encode(), first["report.html"])


if __name__ == "__main__":
    unittest.main()
