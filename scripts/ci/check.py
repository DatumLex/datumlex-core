"""Run the same isolated CI commands locally and in GitHub Actions."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
OUTPUT = Path(os.environ.get("CI_OUTPUT_DIR", ROOT / "output" / "ci"))
UNIT_TESTS = [
    "tests/test_analytical_context.py",
    "tests/test_annotation_contract.py",
    "tests/test_period.py",
    "tests/test_pipeline.py::TransformTests",
    "tests/test_pipeline.py::ClientTests",
    "tests/test_cross_source_matching.py::CitationNormalizationTests",
    "tests/test_corpus_catalog.py::CorpusLexicalTests",
    "tests/test_court_coverage.py",
    "tests/test_datajud_timeout.py",
    "tests/test_deterministic_mapping.py",
    "tests/test_nlp_computation_cache.py",
    "tests/test_nlp_pipeline.py",
    "tests/test_elt_runtime.py",
    "tests/test_legal_chat.py::ChatProviderTests",
]


def isolated_environment(stage):
    env = os.environ.copy()
    # Never inherit application/provider credentials or load a developer's .env.
    for key in list(env):
        if any(word in key for word in ("API_KEY", "SUPPORT_PASSWORD", "AWS_", "GEMINI_", "OPENAI_")):
            env.pop(key)
    env.update(
        PYTHONUTF8="1", PYTHON_DOTENV_DISABLED="1", DATAJUD_API_KEY="",
        DJANGO_SECRET_KEY="disposable-ci-key-not-for-deployment", DJANGO_DEBUG="false",
        RESEARCH_OPENAI_ENABLED="false",
        DJANGO_SETTINGS_MODULE="config.ci_settings" if stage == "integration" else "config.test_settings",
    )
    env["DATABASE_URL"] = env.get("CI_DATABASE_URL", "") if stage == "integration" else ""
    env["COVERAGE_FILE"] = str(OUTPUT / ".coverage")
    if stage == "integration":
        env["CI_TEST_DATABASE"] = f"test_datumlex_ci_{uuid4().hex[:12]}"
    return env


def run(stage, extra_unit_tests=()):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    env = isolated_environment(stage)
    started = time.monotonic()
    records = []

    def command(*args):
        print("+ python " + " ".join(args), flush=True)
        command_started = time.monotonic()
        result = subprocess.run([sys.executable, *args], cwd=BACKEND, env=env, check=False)
        records.append({"command": ["python", *args], "exit_code": result.returncode,
                        "duration_seconds": round(time.monotonic() - command_started, 3)})
        return result.returncode

    status = command("manage.py", "check", "--settings=" + env["DJANGO_SETTINGS_MODULE"])
    if not status and stage == "unit":
        status = command("-m", "pytest", "-c", str(BACKEND / "pyproject.toml"),
                         "--ds=config.test_settings", "-q", *UNIT_TESTS, *extra_unit_tests,
                         "--junitxml=" + str(OUTPUT / "unit.xml"))
    elif not status:
        status = command("manage.py", "makemigrations", "--check", "--dry-run", "--settings=config.ci_settings")
        if not status:
            status = command("manage.py", "migrate", "--noinput", "--settings=config.ci_settings")
        if not status:
            status = command("-m", "coverage", "run", "--branch", "--source=src", "--omit=*/migrations/*",
                             "-m", "pytest", "--ds=config.ci_settings", "-q", "-rs",
                             "--junitxml=" + str(OUTPUT / "integration.xml"))
            if not status:
                for suite in ("doctrine", "nlp_validation"):
                    status = command("-m", "unittest", "discover", "-s", f"../tools/{suite}",
                                     "-p", "test_*.py", "-v")
                    if status:
                        break
            if (OUTPUT / ".coverage").exists():
                for report in [("xml", "-o", str(OUTPUT / "coverage.xml")),
                               ("html", "-d", str(OUTPUT / "coverage")), ("report",)]:
                    status = command("-m", "coverage", *report) or status
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True)
    evidence = {"stage": stage, "sha": sha.stdout.strip(), "candidate_sha": os.environ.get("GITHUB_SHA"),
                "working_tree_dirty": bool(dirty.stdout.strip()),
                "test_database": env.get("CI_TEST_DATABASE"),
                "duration_seconds": round(time.monotonic() - started, 3), "exit_code": status,
                "commands": records, "synthetic_fixtures_only": True}
    (OUTPUT / f"{stage}.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["unit", "integration"])
    parser.add_argument("--extra-unit-test", action="append", default=[],
                        help="External local fault fixture; never supplied by the Actions workflow")
    args = parser.parse_args()
    if args.extra_unit_test and args.stage != "unit":
        parser.error("Extra unit fixtures apply only to the unit stage")
    sys.exit(run(args.stage, args.extra_unit_test))
