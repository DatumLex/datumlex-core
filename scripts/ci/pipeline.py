"""Shared Actions/local stage commands, strict dependency barrier and real fault demo."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "output" / "ci"
NPM = "npm.cmd" if os.name == "nt" else "npm"
WINDOWS_TESTS = ["tests/test_extraction_automation.py", "tests/test_elt_runtime.py",
                 "tests/test_local_scheduler.py", "tests/test_stj_documents.py"]


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def stage_commands(stage, output, probe=None):
    python = sys.executable
    install = ([python, "-m", "pip", "install", "-r", "backend/requirements-dev.txt"], ROOT)
    if stage == "commit":
        unit = [python, "scripts/ci/check.py", "unit"]
        if probe:
            unit += ["--extra-unit-test", str(probe)]
        return [install,
                ([python, "-m", "pip", "check"], ROOT),
                ([NPM, "ci"], ROOT / "frontend"),
                ([NPM, "ls", "--depth=0"], ROOT / "frontend"),
                ([python, "scripts/ci/lint.py", "backend"], ROOT),
                ([python, "scripts/ci/lint.py", "frontend"], ROOT),
                ([python, "-m", "unittest", "discover", "-s", "scripts/ci/tests", "-v"], ROOT),
                ([python, "-m", "unittest", "discover", "-s", "scripts/tests", "-p", "test_sla_monitor.py", "-v"], ROOT),
                (["node", "--test", "scripts/ci/tests/process-monitor.test.mjs"], ROOT),
                (unit, ROOT),
                (["node", "--experimental-test-coverage", "--test-coverage-include=src/**/*.js",
                  "--test-reporter=spec", "--test-reporter=lcov", "--test-reporter-destination=stdout",
                  "--test-reporter-destination=" + str(output / "frontend.lcov"),
                  "--test", "tests/unit/*.test.mjs"], ROOT / "frontend")]
    if stage == "secondary":
        return [install, ([python, "-m", "pip", "check"], ROOT),
                ([python, "scripts/ci/check.py", "integration"], ROOT),
                ([NPM, "ci"], ROOT / "frontend"),
                ([NPM, "run", "build"], ROOT / "frontend")]
    return [install, ([python, "-m", "pip", "check"], ROOT),
            ([python, "-m", "pytest", "--ds=config.test_settings", "-q", *WINDOWS_TESTS,
              "--junitxml=" + str(output / "windows.xml")], ROOT / "backend")]


def require_commit(base, sha):
    evidence = json.loads((base / "commit" / "commit.json").read_text(encoding="utf-8"))
    if evidence["exit_code"] != 0 or evidence["sha"] != sha:
        raise ValueError("Secondary Build requires a successful Commit Build for this exact SHA")


def coverage_report(base, sha):
    backend = ET.parse(base / "secondary" / "coverage.xml").getroot()
    lcov = (base / "commit" / "frontend.lcov").read_text(encoding="utf-8")
    totals = {key: 0 for key in ("LF", "LH", "BRF", "BRH")}
    for line in lcov.splitlines():
        key, _, value = line.partition(":")
        if key in totals:
            totals[key] += int(value)
    report = {"sha": sha,
              "backend": {key: backend.get(key) for key in ("lines-covered", "lines-valid", "branches-covered", "branches-valid")},
              "frontend_node_utilities": totals,
              "limitations": ["Frontend coverage measures exercised Node utility modules, not React/browser flows.",
                              "Synthetic engineering fixtures do not establish real-corpus legal quality."]}
    target = base / "secondary"
    (target / "coverage-summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    text = (f"# Coverage evidence\n\nSource: `{sha}`\n\n"
            f"Backend: {backend.get('lines-covered')}/{backend.get('lines-valid')} lines; "
            f"{backend.get('branches-covered')}/{backend.get('branches-valid')} branches.\n\n"
            f"Frontend Node utilities: {totals['LH']}/{totals['LF']} lines; "
            f"{totals['BRH']}/{totals['BRF']} branches.\n\n"
            + "\n".join("- " + value for value in report["limitations"]) + "\n")
    (target / "coverage-summary.md").write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(text)


def run_stage(stage, base, probe=None):
    sha = revision()
    if stage != "commit":
        require_commit(base, sha)
    output = base / stage
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in list(env):
        if any(word in key for word in ("API_KEY", "SUPPORT_PASSWORD", "OPENAI_", "GEMINI_", "AWS_", "GH_TOKEN", "GITHUB_TOKEN")):
            env.pop(key)
    env.update(PYTHON_DOTENV_DISABLED="1", PYTHONUTF8="1", DATABASE_URL="",
               DJANGO_SETTINGS_MODULE="config.test_settings", DJANGO_SECRET_KEY="disposable-ci-key-not-for-deployment",
               DJANGO_DEBUG="false", RESEARCH_OPENAI_ENABLED="false", CI_OUTPUT_DIR=str(output))
    started = time.monotonic()
    records = []
    code = 0
    with (output / "commands.log").open("w", encoding="utf-8") as log:
        for args, cwd in stage_commands(stage, output, probe):
            log.write("+ " + " ".join(args) + "\n")
            log.flush()
            begin = time.monotonic()
            result = subprocess.run(args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
            records.append({"command": args, "exit_code": result.returncode,
                            "duration_seconds": round(time.monotonic() - begin, 3)})
            if result.returncode:
                code = result.returncode
                break
    if stage == "secondary" and code == 0:
        try:
            coverage_report(base, sha)
        except (OSError, ET.ParseError, ValueError) as error:
            code = 1
            records.append({"command": ["consolidate-coverage"], "exit_code": 1, "error": str(error)})
    evidence = {"stage": stage, "sha": sha, "candidate_sha": os.environ.get("GITHUB_SHA"),
                "exit_code": code, "duration_seconds": round(time.monotonic() - started, 3),
                "commands": records, "controlled_fault": bool(probe)}
    (output / f"{stage}.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: evidence[key] for key in ("stage", "sha", "exit_code", "duration_seconds")}), flush=True)
    return evidence


def run_all(base, simulate_failure=False, executor=run_stage):
    stages = []
    fault = None
    if simulate_failure:
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="controlled-failure-", dir=base) as directory:
            probe = Path(directory) / "test_controlled_failure.py"
            content = "def test_controlled_ci_fault():\n    assert False, 'Controlled local CI fault injection'\n"
            probe.write_text(content, encoding="utf-8")
            fault = {"type": "real_failing_unit_assertion", "sha256": hashlib.sha256(content.encode()).hexdigest()}
            stages.append(executor("commit", base, probe))
    else:
        stages.append(executor("commit", base))
    if stages[0]["exit_code"] == 0:
        stages.append(executor("secondary", base))
        stages.append(executor("windows", base))
    else:
        stages.extend({"stage": name, "status": "blocked", "reason": "Commit Build failed", "executed": False}
                      for name in ("secondary", "windows"))
    report = {"sha": revision(), "local_execution_only": True, "controlled_fault": fault, "stages": stages,
              "success": all(stage.get("exit_code") == 0 for stage in stages)}
    (base / "pipeline.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["success"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("commit", "secondary", "windows", "all"))
    parser.add_argument("--output", default="output/ci/pipeline")
    parser.add_argument("--simulate-unit-failure", action="store_true")
    args = parser.parse_args()
    base = (ROOT / args.output).resolve()
    if not base.is_relative_to(CI_ROOT.resolve()):
        parser.error("CI output must stay under output/ci")
    if args.simulate_unit_failure and args.stage != "all":
        parser.error("Controlled fault injection is a local all-stage demonstration only")
    if args.stage == "all":
        return run_all(base, args.simulate_unit_failure)
    return run_stage(args.stage, base)["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
