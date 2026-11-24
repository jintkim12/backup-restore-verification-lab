"""Restore synthetic SQLite backups and check the shift lead's handoff view."""

import argparse
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SCHEMA = """
CREATE TABLE tickets (
    ticket_id TEXT PRIMARY KEY,
    team TEXT NOT NULL,
    priority TEXT NOT NULL CHECK(priority IN ('P1', 'P2', 'P3')),
    status TEXT NOT NULL CHECK(status IN ('open', 'closed'))
);
CREATE TABLE handoffs (
    sequence INTEGER PRIMARY KEY,
    committed_at TEXT NOT NULL
);
"""


def backup_open_database(source, destination):
    """Create a new destination and copy a consistent SQLite image to it."""
    with destination.open("xb"):
        pass
    with closing(sqlite3.connect(destination)) as target:
        source.backup(target)


def open_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def inspect_restore(database, receipt):
    result = {"integrity": None, "queries_succeeded": False, "fresh": False,
              "handoff_matches": False, "decision": "HOLD"}
    try:
        with closing(open_readonly(database)) as connection:
            result["integrity"] = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            if result["integrity"] != ["ok"]:
                return result
            checkpoint = connection.execute(
                "SELECT sequence, committed_at FROM handoffs ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            assignments = connection.execute(
                "SELECT ticket_id, team FROM tickets "
                "WHERE status = 'open' AND priority = 'P1' ORDER BY ticket_id"
            ).fetchall()
            closed = connection.execute(
                "SELECT status FROM tickets WHERE ticket_id = ?", (receipt["known_closed_ticket"],)
            ).fetchone()
    except sqlite3.DatabaseError as exc:
        result["error"] = type(exc).__name__
        return result
    result["queries_succeeded"] = True
    result["checkpoint"] = list(checkpoint) if checkpoint is not None else None
    result["open_p1_assignments"] = [list(row) for row in assignments]
    result["known_ticket_status"] = closed[0] if closed else None
    result["fresh"] = checkpoint == (receipt["checkpoint"], receipt["committed_at"])
    result["handoff_matches"] = (
        result["open_p1_assignments"] == receipt["open_p1_assignments"] and closed == ("closed",)
    )
    if result["fresh"] and result["handoff_matches"]:
        result["decision"] = "RELEASE"
    return result


def run_application_drill():
    receipt = json.loads((ROOT / "handoff-receipt.json").read_text(encoding="utf-8"))
    cases = []
    with tempfile.TemporaryDirectory(prefix="sqlite-handoff-") as directory:
        work = Path(directory)
        backups = work / "backups"
        backups.mkdir()
        with closing(sqlite3.connect(work / "source.sqlite")) as source:
            source.executescript(SCHEMA)
            with source:
                source.executemany("INSERT INTO tickets VALUES (?, ?, ?, ?)", [
                    ("HD-101", "Network", "P1", "open"),
                    ("HD-102", "Support", "P3", "closed"),
                ])
                source.execute("INSERT INTO handoffs VALUES (1, '2026-11-24T09:15:00Z')")
            backup_open_database(source, backups / "prior.sqlite")
            with source:
                source.execute("INSERT INTO tickets VALUES ('HD-103', 'Identity', 'P1', 'open')")
                source.execute("INSERT INTO handoffs VALUES (2, '2026-11-24T09:30:00Z')")
            backup_open_database(source, backups / "current.sqlite")
            # A third candidate demonstrates a logical error at the expected checkpoint.
            with source:
                source.execute("UPDATE tickets SET team = 'Support' WHERE ticket_id = 'HD-103'")
            backup_open_database(source, backups / "wrong-team.sqlite")
        for case in ("current", "prior", "wrong-team"):
            target = work / "restored" / case / "desk.sqlite"
            target.parent.mkdir(parents=True)
            with closing(open_readonly(backups / (case + ".sqlite"))) as backup:
                backup_open_database(backup, target)
            cases.append({"case": case, **inspect_restore(target, receipt)})
    return {"scope": "Synthetic shift handoff, fixed recovery point",
            "expected_handoff": receipt, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "application-readback.json")
    args = parser.parse_args()
    evidence = run_application_drill()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=args.out.parent, suffix=".tmp", delete=False) as file:
        staged = Path(file.name)
    try:
        staged.write_bytes((json.dumps(evidence, indent=2) + "\n").encode("utf-8"))
        staged.replace(args.out)
    finally:
        staged.unlink(missing_ok=True)
    for row in evidence["cases"]:
        print(f"{row['case']:12} {row['decision']:8} fresh={row['fresh']} handoff_matches={row['handoff_matches']}")


if __name__ == "__main__":
    main()
