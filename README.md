# Backup Restore Verification Lab

At the simulated 09:30 handoff, HD-103 belongs to Identity. A restored database opens normally, passes SQLite’s integrity check, and shows the correct checkpoint time. Its ticket says Support. That copy stays on hold.

[Open the recovery acceptance sheet](https://jintkim12.github.io/backup-restore-verification-lab/) · [Download the one-page decisions](Restore-Drill.pdf) · [Read the original handoff receipt](handoff-receipt.json)

## Database handoff

| Snapshot | Checkpoint (UTC) | Open P1 readback | Decision |
| --- | --- | --- | --- |
| Current | 09:30 | HD-101 → Network; HD-103 → Identity | Release |
| Prior | 09:15 | HD-103 absent | Hold |
| Wrong team | 09:30 | HD-103 → Support | Hold |

The engine takes online backups, restores the candidates into separate folders, closes each one and reopens it read-only. All three passed SQLite integrity checks. The release test also reads the checkpoint, the two open P1 assignments and a previously closed ticket. [Database query results](evidence/application-readback.json)

## Handoff files

| Recovery candidate | Files copied | Finding | Decision |
| --- | ---: | --- | --- |
| Reference copy | 5 | All five expected files matched | Release |
| Same-size edit | 5 | A support extension changed inside a 153-byte JSON file | Hold |
| Missing handoff map | 4 | The escalation map was absent | Hold |
| Unexpected draft | 6 | An unlisted handoff draft was present | Hold |

A site directory was 153 bytes before and after one extension changed. The readback checks every restored path, byte count and SHA-256 against a separately retained manifest. All four transfers completed; one folder passed. [File-level results](evidence/readback.json) · [Expandable fingerprints](https://jintkim12.github.io/backup-restore-verification-lab/evidence/report.html)

## Run the drills

With Python 3.10 or later, run these commands from the repository root. Both exercises use the standard library and local temporary directories.

```sh
python -B run_drill.py
python -B application_drill.py
python -B build_sheet.py
python -B -m unittest -v
```

The sheet reads both JSON results. Use `python -B build_sheet.py --check` to verify the published copy. To generate the file evidence elsewhere, pass `--report-dir PATH` to `run_drill.py`. To produce the one-page PDF, print the locally generated sheet with its print stylesheet and browser headers and footers disabled.

The retained manifest and handoff receipt are trusted inputs for this synthetic workflow. A real recovery would also need a time-to-recover measurement, authorization checks and an application startup test. [File verifier](verify.py) · [SQLite restore and queries](application_drill.py)
