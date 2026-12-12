"""Build an offline HTML report from the two unit jobs and the application preview."""
import base64
import json
import os
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

OUTPUT = Path("output/ci")


def suite(title, filename, job):
    counts = Counter()
    rows = []
    try:
        root = ET.parse(OUTPUT / filename).getroot()
        for case in root.iter("testcase"):
            status = "Passed"
            detail = ""
            for tag, label in (("error", "Failed"), ("failure", "Failed"), ("skipped", "Skipped")):
                entry = case.find(tag)
                if entry is not None:
                    status = label
                    detail = entry.get("message") or entry.text or ""
                    break
            counts[status] += 1
            name = " / ".join(filter(None, [case.get("classname"), case.get("name")]))
            rows.append(f"<tr><td>{escape(name)}</td><td>{status}</td><td>{escape(detail)}</td></tr>")
        if not rows:
            raise ValueError("The XML report contains no test cases")
    except (OSError, ET.ParseError, ValueError) as exc:
        return f"<section><h2>{title}</h2><p>Results unavailable. {escape(str(exc))}</p></section>", "incomplete", False

    summary = f"{counts['Passed']} passed, {counts['Failed']} failed, {counts['Skipped']} skipped"
    section = f"""<section><h2>{title}</h2><p>{summary}. Job status: {escape(job)}.</p>
    <details><summary>View all {len(rows)} test cases</summary><table><thead><tr>
    <th>Test case</th><th>Result</th><th>Details</th></tr></thead><tbody>{''.join(rows)}</tbody></table></details></section>"""
    return section, summary, counts["Failed"] == 0 and counts["Passed"] > 0 and job == "success"


def application():
    try:
        health = json.loads((OUTPUT / "health.json").read_text(encoding="utf-8"))
        if health.get("status") != "ok":
            raise ValueError("The API did not report a healthy status")
        png = (OUTPUT / "application.png").read_bytes()
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Screenshot unavailable")
        image = base64.b64encode(png).decode("ascii")
        return (f'<p>GET /api/health/</p><pre>{escape(json.dumps(health, ensure_ascii=False, indent=2))}</pre>'
                f'<figure><img alt="DatumLex sign-in screen on the runner" src="data:image/png;base64,{image}">'
                '<figcaption>Sign-in screen captured during this run.</figcaption></figure>'), True
    except (OSError, ValueError, AttributeError) as exc:
        return f"<p>Application preview incomplete. {escape(str(exc))}</p>", False


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    backend, backend_result, backend_ok = suite("Backend", "unit.xml", os.environ["BACKEND_JOB"])
    frontend, frontend_result, frontend_ok = suite("Frontend", "frontend.xml", os.environ["FRONTEND_JOB"])
    preview, preview_ok = application()
    ok = backend_ok and frontend_ok and preview_ok
    status = "Completed" if ok else "Failed or incomplete"
    sha = escape(os.environ.get("GITHUB_SHA", "local run"))
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>DatumLex | Unit Tests</title>
<style>body{{font:17px/1.55 system-ui;color:#193448;background:#f3f7f6;max-width:1000px;margin:auto;padding:2rem 5%}}
section,header{{background:white;padding:1.4rem 2rem;margin:1rem 0;border-left:4px solid #087569}}
h1,h2{{line-height:1.2}} h1{{margin:.4em 0}} summary{{cursor:pointer;color:#06675c}}
td,th{{padding:.45rem;text-align:left;overflow-wrap:anywhere;border-bottom:1px solid #cddbd8}}table{{border-collapse:collapse;width:100%}}
img{{width:100%;height:auto}} figure{{margin:1rem 0}}code{{overflow-wrap:anywhere}}</style>
<header><small>DatumLex</small><h1>Unit Tests</h1><p>{status}</p>
<p>{timestamp}<br>Commit <code>{sha}</code></p></header>{backend}{frontend}
<section><h2>Running application</h2>{preview}</section></html>"""
    (OUTPUT / "index.html").write_text(page, encoding="utf-8")
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as out:
            out.write(f"## Unit Tests\n\nBackend: {backend_result}.\n\nFrontend: {frontend_result}.\n\n"
                      "Download the **unit-test-report** artifact and open **index.html**.\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
