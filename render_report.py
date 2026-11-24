"""Render a self-contained HTML view of the recorded destination readback."""

from html import escape


CSS = """
:root{font:16px/1.55 'Segoe UI',Arial,sans-serif;color:#172d3e;background:#ecf1f3}
*{box-sizing:border-box}body{margin:0}main{max-width:1100px;margin:32px auto 48px;background:#fff;border:1px solid #ccdade}
header{background:#16313e;color:white;padding:38px 44px 32px;border-bottom:7px solid #6ed7c3}
.meta,.label,th,.status{font-size:.73rem;font-weight:700;letter-spacing:.075em;text-transform:uppercase}
.meta{color:#b2e7dc}h1,h2,p{margin:0}h1{font:600 clamp(2.2rem,5vw,3.65rem)/1.12 Georgia,serif;margin:10px 0 12px}
header p{color:#d6e6e9;max-width:70ch}section{padding:26px 44px 10px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);border-bottom:1px solid #ced9dd;padding-bottom:24px;gap:20px}
.stats div{border-left:3px solid #bdcfce;padding-left:15px}.stats div:first-child{border-color:#23715b}
strong.metric{display:block;font-size:2rem;letter-spacing:-.05em}.label{color:#445e6b}
h2{font:600 1.65rem/1.2 Georgia,serif;margin-bottom:10px}.intro{color:#415968;max-width:85ch}
table{width:100%;border-collapse:collapse;text-align:left;margin:14px 0 0}th{color:#526772;background:#edf3f4}
th,td{padding:10px 9px;border-bottom:1px solid #d3dfe2;vertical-align:top}td{font-size:.9rem}.case{font-weight:700}
.status{display:inline-block;font-size:.67rem;border-radius:3px;padding:3px 7px;white-space:nowrap}
.pass{background:#def1e8;color:#18533c}.hold{background:#ffeadc;color:#813800}
.decision{background:#eff7f5;border-left:3px solid #36957d;padding:12px 15px;margin-top:16px}
.detailgroup{margin-top:16px}details{border-top:1px solid #c8d7dc}details:last-child{border-bottom:1px solid #c8d7dc}
summary{padding:12px 0;font-weight:650;cursor:pointer}summary:focus-visible{outline:3px solid #08785d}
.detail{padding:0 0 16px}code{font:.78rem/1.45 Consolas,'Courier New',monospace;overflow-wrap:anywhere}
.hash{max-width:23ch}.tiny{color:#49626c;font-size:.8rem}.wrap{overflow-x:auto}
footer{margin-top:26px;padding:16px 44px;background:#edf3f4;color:#3e5662;font-size:.81rem}
@media(max-width:700px){main{margin:0}header,section,footer{padding-left:20px;padding-right:20px}
.stats{gap:8px}.stats div{padding-left:8px}.label{font-size:.63rem}td,th{padding:8px 5px}.stats strong.metric{font-size:1.6rem}}
@media print{@page{size:landscape;margin:10mm}:root{font-size:11px;background:white}main{max-width:none;border:none;margin:0}
header,section,footer{padding:10px 14px}.stats{padding-bottom:9px}header{background:white;color:#16313e;border-bottom-width:2px}
header p,.meta{color:#244650}h1{font-size:2.4rem;margin:3px 0}th,td{padding:5px}
section.audit{display:none}.decision{margin-top:7px}footer{margin-top:8px}.status{border:1px solid currentColor}}
"""


def digest_cell(item):
    if item is None:
        return "—"
    return f'{item["bytes"]} B<br><code>{escape(item["sha256"])}</code>'


def case_detail(case):
    rows = []
    for entry in case["files"]:
        rows.append(
            f'<tr><td><code>{escape(entry["path"])}</code></td><td>{entry["status"]}</td>'
            f'<td class="hash">{digest_cell(entry["expected"])}</td>'
            f'<td class="hash">{digest_cell(entry["observed"])}</td></tr>'
        )
    return (
        f'<details><summary>{escape(case["title"])} · {case["decision"].title()}</summary>'
        f'<div class="detail"><p>{escape(case["action"])}</p><div class="wrap"><table>'
        '<thead><tr><th>Relative path</th><th>Result</th><th>Baseline size and SHA-256</th>'
        '<th>Readback size and SHA-256</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div></div></details>'
    )


def exception_text(case):
    issues = [entry for entry in case["files"] if entry["status"] != "MATCH"]
    if not issues:
        return "All expected files match"
    labels = {"CHANGED": "Digest mismatch", "MISSING": "Missing file",
              "UNEXPECTED": "Unexpected file", "UNSUPPORTED": "Unsupported entry"}
    return "<br>".join(
        f'{labels[item["status"]]}<br><code>{escape(item["path"])}</code>' for item in issues
    )


def render_report(result):
    cases = result["cases"]
    total = len(cases)
    released = sum(case["decision"] == "RELEASE" for case in cases)
    copied = sum(case["copy_completed"] for case in cases)
    rows = []
    for case in cases:
        badge = "pass" if case["decision"] == "RELEASE" else "hold"
        rows.append(
            f'<tr><td class="case">{escape(case["title"])}</td><td>{case["files_copied"]} files</td>'
            f'<td>{exception_text(case)}</td><td><span class="status {badge}">'
            f'{case["decision"]}</span></td></tr>'
        )
    same_size = next(case for case in cases if case["key"] == "same-size")
    changed = next(item for item in same_size["files"] if item["status"] == "CHANGED")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Backup Restore Verification Lab | Evidence report</title><style>{CSS}</style></head>
<body><main><header><div class="meta">IT operations &nbsp; / &nbsp; Recovery evidence</div>
<h1>Backup restore verification</h1><p>Four candidate copies of a service desk handoff folder went through a local restore drill. Each destination was read back against the same retained file manifest.</p></header>
<section class="stats" aria-label="Drill summary">
<div><strong class="metric">{released} / {total}</strong><span class="label">Candidates released</span></div>
<div><strong class="metric">{copied} / {total}</strong><span class="label">Transfers completed</span></div>
<div><strong class="metric">{total-released}</strong><span class="label">Candidates held</span></div></section>
<section><h2>Recovery decisions</h2>
<p class="intro">Release requires every expected file to match its SHA-256 digest and byte count. Extra files also put a candidate on hold.</p>
<div class="wrap"><table><thead><tr><th>Candidate</th><th>Transfer</th><th>Destination readback</th><th>Decision</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="decision"><strong>Why hash the readback?</strong> Changing one support extension left the site directory at exactly {changed['observed']['bytes']} bytes. The restored file count and size both matched the baseline. Its digest caught the edit.</p></section>
<section class="audit"><h2>Inspect the file evidence</h2>
<p class="intro">Expand a candidate to compare expected and observed fingerprints and review the next action.</p>
<div class="detailgroup">{''.join(case_detail(case) for case in cases)}</div></section>
<footer>Controlled lab with synthetic files. Baseline <code>{escape(result['baseline'])}</code> contains {result['expected_files']} files ({result['expected_bytes']} bytes). Scope covers file content and inventory. Application recovery, permissions and recovery-time objectives require separate checks.</footer>
</main></body></html>"""
