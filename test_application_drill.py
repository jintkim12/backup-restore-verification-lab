import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from application_drill import ROOT, inspect_restore, open_readonly, run_application_drill


class ApplicationReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_application_drill()
        cls.cases = {case["case"]: case for case in cls.result["cases"]}

    def test_current_snapshot_meets_checkpoint_and_known_query_results(self):
        row = self.cases["current"]
        self.assertEqual(row["integrity"], ["ok"])
        self.assertTrue(row["queries_succeeded"])
        self.assertTrue(row["fresh"])
        self.assertEqual(row["open_p1_assignments"], [["HD-101", "Network"], ["HD-103", "Identity"]])
        self.assertEqual((row["known_ticket_status"], row["decision"]), ("closed", "RELEASE"))

    def test_older_snapshot_opens_and_queries_but_fails_freshness(self):
        row = self.cases["prior"]
        self.assertEqual(row["integrity"], ["ok"])
        self.assertTrue(row["queries_succeeded"])
        self.assertEqual(row["checkpoint"], [1, "2026-11-24T09:15:00Z"])
        self.assertEqual((len(row["open_p1_assignments"]), row["fresh"], row["decision"]), (1, False, "HOLD"))

    def test_wrong_owner_at_expected_checkpoint_is_held(self):
        row = self.cases["wrong-team"]
        self.assertEqual(row["integrity"], ["ok"])
        self.assertTrue(row["fresh"])
        self.assertEqual(len(row["open_p1_assignments"]), 2)
        self.assertEqual(row["open_p1_assignments"][-1], ["HD-103", "Support"])
        self.assertEqual((row["handoff_matches"], row["decision"]), (False, "HOLD"))

    def test_invalid_missing_and_wrong_schema_database_fail_closed(self):
        receipt = self.result["expected_handoff"]
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "backup.sqlite"
            self.assertEqual(inspect_restore(database, receipt)["decision"], "HOLD")
            self.assertFalse(database.exists())
            database.write_bytes(b"not a database" * 60)
            self.assertEqual(inspect_restore(database, receipt)["decision"], "HOLD")
            database.unlink()
            with closing(sqlite3.connect(database)) as connection:
                connection.execute("CREATE TABLE other(id INTEGER)")
            row = inspect_restore(database, receipt)
            self.assertEqual(row["integrity"], ["ok"])
            self.assertEqual((row["queries_succeeded"], row["decision"]), (False, "HOLD"))

    def test_readonly_inspection_rejects_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "empty.sqlite"
            with closing(sqlite3.connect(path)) as writer:
                writer.execute("CREATE TABLE events (id INTEGER)")
            with closing(open_readonly(path)) as reader:
                with self.assertRaises(sqlite3.OperationalError):
                    reader.execute("INSERT INTO events VALUES (1)")

    def test_retained_evidence_matches_new_run(self):
        retained = json.loads((ROOT / "evidence" / "application-readback.json").read_text())
        self.assertEqual(retained, self.result)


if __name__ == "__main__":
    unittest.main()
