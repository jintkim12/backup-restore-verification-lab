# Backup Restore Verification Lab

Two recovery drills exercise a synthetic service desk handoff. The file drill checks four copies against a retained manifest. The [SQLite drill](#sqlite-application-recovery) opens three restored databases and tests whether the next shift would see the correct urgent-ticket assignments.

**[Read the one-page restore drill (PDF)](Restore-Drill.pdf)** or inspect the [verification evidence (JSON)](evidence/readback.json). Download [the evidence report](evidence/report.html) and open it in a browser to expand each case and see the complete fingerprints and recommended action.

| Recovery candidate | Files copied | Finding | Decision |
| --- | ---: | --- | --- |
| Reference copy | 5 | All five expected files matched | Release |
| Same-size edit | 5 | A support extension changed inside a 153-byte JSON file | Hold |
| Missing handoff map | 4 | The escalation map was absent | Hold |
| Unexpected draft | 6 | An unlisted handoff draft was present | Hold |

## Reproduce the drill

With Python 3.10 or later, run these commands from this folder. The project uses the standard library.

```sh
python -B run_drill.py
python -B -m unittest -v
```

The first command recreates `evidence/report.html` and `evidence/readback.json`. Use `--report-dir PATH` to place both files elsewhere. Independent runs produce identical evidence for the supplied inputs.

## How the release decision works

1. The drill checks the unmodified [demo fixtures](demo-snapshot/) against [baseline.json](baseline.json). The baseline was captured from the original five files and stays outside each backup candidate. Keep a trusted copy of it when reproducing the exercise.
2. Each case gets its own candidate directory. The drill leaves the reference copy intact. For the other three cases it changes an extension, omits a required file or adds a draft.
3. The copy routine transfers the files present in each candidate to an empty destination. A completed transfer means its filesystem copy calls succeeded.
4. The verifier reads the destination independently. It checks every expected path, measures actual bytes and computes each digest. An unexpected file or unsupported entry also puts the candidate on hold. An I/O failure aborts evidence generation.

The file drill covers content and inventory. Its fixtures contain fictional data, and all scenario changes occur inside temporary directories.

## SQLite application recovery

A shift lead has a 09:30 handoff receipt identifying two open P1 tickets and their assigned teams, plus a closed ticket to spot-check. The second drill takes snapshots of a running SQLite database through its online backup API, restores each snapshot into a fresh directory, closes it, then reopens the restored database read-only. It runs SQLite's integrity check and independently compares the application's query results and latest committed checkpoint with the [handoff receipt](handoff-receipt.json).

| Restored snapshot | Integrity | Latest checkpoint (UTC) | Result of the handoff query | Decision |
| --- | --- | --- | --- | --- |
| Current | OK | 09:30 | HD-101 belongs to Network and HD-103 belongs to Identity. | Release |
| Prior | OK | 09:15 | HD-103 is absent. The copy predates the required handoff by 15 minutes. | Hold |
| Wrong team | OK | 09:30 | Both tickets exist, but HD-103 is assigned to Support. | Hold |

Run `python -B application_drill.py` to reproduce the [observed application readback](evidence/application-readback.json). All three restores opened and answered queries. Only the current copy met both the fixed recovery point and the business checks. This checks one handoff workflow. Application startup in a deployed service, user permissions and elapsed recovery time require separate exercises.

## Implementation

- [run_drill.py](run_drill.py) prepares the candidates, performs the restores and writes evidence.
- [verify.py](verify.py) validates the manifest and compares it with a readback of the restored tree.
- [render_report.py](render_report.py) builds the standalone HTML report with expandable evidence.
- [test_drill.py](test_drill.py) exercises the release decision, file-level edge cases and reproducibility.
- [application_drill.py](application_drill.py) creates and verifies the database recoveries. [test_application_drill.py](test_application_drill.py) covers the freshness and query checks, damaged or missing databases, read-only enforcement and reproducible evidence.
