"""Build the release decision sheet from the two drill readbacks."""
from argparse import ArgumentParser
from html import escape
import json
from pathlib import Path

from render_report import case_detail, exception_text

ROOT = Path(__file__).resolve().parent
SITE = "https://jintkim12.github.io/backup-restore-verification-lab/"
REPO = "https://github.com/jintkim12/backup-restore-verification-lab"


def render():
    files = json.loads((ROOT / "evidence/readback.json").read_text(encoding="utf-8"))
    app = json.loads((ROOT / "evidence/application-readback.json").read_text(encoding="utf-8"))
    receipt = app["expected_handoff"]
    file_rows = []
    for case in files["cases"]:
        file_rows.append(f'<tr><th scope="row">{escape(case["title"])}</th><td>{case["files_copied"]}</td>'
                         f'<td>{exception_text(case)}</td><td class="{case["decision"]}">{case["decision"].title()}</td></tr>')
    app_rows, queries = [], []
    expected = dict(receipt["open_p1_assignments"])
    for case in app["cases"]:
        assignments = dict(case["open_p1_assignments"])
        discrepancies = [f"{key} absent" if key not in assignments else f"{key} assigned to {assignments[key]}"
                         for key in expected if assignments.get(key) != expected[key]]
        label = {"current": "Current", "prior": "Prior snapshot", "wrong-team": "Wrong team"}[case["case"]]
        observed = ", ".join(discrepancies) or "Both P1 owners match"
        clock = case["checkpoint"][1][11:16]
        app_rows.append(f'<tr><th scope="row">{label}</th><td>{escape(clock)}</td><td>{escape(observed)}</td>'
                        f'<td class="{case["decision"]}">{case["decision"].title()}</td></tr>')
        query_rows = "".join(f"<tr><td>{escape(key)}</td><td>{escape(team)}</td><td>{escape(assignments.get(key, 'Absent'))}</td></tr>"
                             for key, team in expected.items())
        queries.append(f'<details><summary>{label} / {clock} UTC</summary><p>SQLite integrity check: '
                       f'{escape(", ".join(case["integrity"]))}. {escape(receipt["known_closed_ticket"])}: '
                       f'{escape(case["known_ticket_status"])}.</p><table><thead><tr><th>Ticket</th><th>Receipt owner</th>'
                       f'<th>Observed owner</th></tr></thead><tbody>{query_rows}</tbody></table></details>')
    template = (ROOT / "sheet-template.html").read_text(encoding="utf-8")
    replacements = {"FILE_ROWS": "".join(file_rows), "APP_ROWS": "".join(app_rows),
                    "FILE_DETAILS": "".join(case_detail(case) for case in files["cases"]),
                    "QUERY_DETAILS": "".join(queries), "REPO": REPO, "SITE": SITE}
    for key, value in replacements.items():
        template = template.replace("@@" + key + "@@", value)
    return template


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = ROOT / "index.html"
    content = render()
    if args.check:
        if content != path.read_text(encoding="utf-8"):
            raise SystemExit("index.html needs rebuilding")
    else:
        path.write_bytes(content.encode("utf-8"))
