"""Build isolated recovery candidates, restore each one, and verify the readback."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from render_report import render_report
from verify import files_in, load_baseline, verify


PROJECT = Path(__file__).resolve().parent
SCENARIOS = [
    ("reference", "Reference copy", "Accept this candidate for the file-level recovery drill."),
    ("same-size", "Same-size edit", "Retrieve an earlier copy of the site directory and repeat verification."),
    ("omission", "Missing handoff map", "Recover the escalation map before the next shift handoff."),
    ("additional", "Unexpected draft", "Determine why the draft was included and build a clean candidate."),
]


def prepare_candidate(scenario, candidate):
    if scenario == "same-size":
        source = candidate / "inventory/sites.json"
        original = source.read_bytes()
        if original.count(b"3100") != 1:
            raise ValueError("The extension fixture differs from the drill specification.")
        source.write_bytes(original.replace(b"3100", b"3199"))
    elif scenario == "omission":
        (candidate / "handoff/escalation.csv").unlink()
    elif scenario == "additional":
        (candidate / "handoff/shift-draft.txt").write_bytes(b"Draft handoff; review before release.\n")
    elif scenario != "reference":
        raise ValueError(f"Unknown drill scenario: {scenario}")


def restore(candidate, destination):
    copied = 0
    for source, regular in files_in(candidate):
        if not regular:
            raise ValueError(f"The synthetic candidate contains a nonregular entry: {source.name}")
        target = destination / source.relative_to(candidate)
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, target)
        copied += 1
    return copied


def run_drill():
    snapshot, baseline = load_baseline(PROJECT / "baseline.json")
    fixtures = PROJECT / "demo-snapshot"
    if any(row["status"] != "MATCH" for row in verify(fixtures, baseline)):
        raise ValueError("The starting fixtures differ from the retained baseline.")
    cases = []
    with tempfile.TemporaryDirectory(prefix="restore-verification-") as temp:
        for key, title, action in SCENARIOS:
            directory = Path(temp) / key
            candidate = directory / "candidate"
            recovered = directory / "recovered"
            shutil.copytree(fixtures, candidate)
            prepare_candidate(key, candidate)
            recovered.mkdir()
            count = restore(candidate, recovered)
            files = verify(recovered, baseline)
            issues = [file for file in files if file["status"] != "MATCH"]
            cases.append({
                "key": key, "title": title, "copy_completed": True,
                "files_copied": count, "files": files,
                "decision": "HOLD" if issues else "RELEASE",
                "exception_count": len(issues), "action": action,
            })
    return {
        "schema_version": 1, "source": "synthetic local recovery drill",
        "baseline": snapshot, "expected_files": len(baseline),
        "expected_bytes": sum(item["bytes"] for item in baseline.values()), "cases": cases,
    }


def write_evidence(report_dir):
    result = run_drill()
    report_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "report.html": render_report(result),
        "readback.json": json.dumps(result, indent=2, ensure_ascii=False) + "\n",
    }
    for name, content in outputs.items():
        with tempfile.NamedTemporaryFile(dir=report_dir, suffix=".tmp", delete=False) as staged:
            temporary = Path(staged.name)
        try:
            temporary.write_bytes(content.encode("utf-8"))
            temporary.replace(report_dir / name)
        finally:
            temporary.unlink(missing_ok=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir", type=Path, default=PROJECT / "evidence",
                        help="Directory for report.html and readback.json")
    args = parser.parse_args()
    evidence = write_evidence(args.report_dir)
    for case in evidence["cases"]:
        print(f'{case["decision"]:7}  {case["title"]} | copied: {case["files_copied"]} | exceptions: {case["exception_count"]}')
    print(f"Evidence: {args.report_dir.resolve()}")


if __name__ == "__main__":
    main()
