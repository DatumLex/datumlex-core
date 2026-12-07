"""Execute the workflow's actual required-gate code against failed job results."""

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/testes.yml"
REQUIRED = ("commit-backend", "commit-frontend", "secondary-postgres", "secondary-windows")


class RequiredGateTests(unittest.TestCase):
    def test_each_mandatory_stage_failure_skip_or_cancellation_fails_the_actual_gate(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        code = textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n          PY", workflow, re.S)[1])
        for stage in REQUIRED:
            for state in ("failure", "skipped", "cancelled"):
                results = {name: {"result": state if name == stage else "success"} for name in REQUIRED}
                with self.subTest(stage=stage, state=state), tempfile.TemporaryDirectory() as temporary:
                    env = {**os.environ, "RESULTS": json.dumps(results), "VALIDATED_SHA": "fixture-sha",
                           "GITHUB_STEP_SUMMARY": str(Path(temporary) / "summary.md")}
                    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(stage, result.stderr)

    def test_actual_gate_succeeds_only_when_all_stages_succeed(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        code = textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n          PY", workflow, re.S)[1])
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.md"
            env = {**os.environ, "RESULTS": json.dumps({name: {"result": "success"} for name in REQUIRED}),
                   "VALIDATED_SHA": "fixture-sha", "GITHUB_STEP_SUMMARY": str(summary)}
            result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("fixture-sha", summary.read_text())

    def test_workflow_always_runs_the_existing_required_contexts_after_all_stages(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        gate = workflow.split("  required-integrity:", 1)[1]
        self.assertIn("needs: [" + ", ".join(REQUIRED) + "]", gate)
        self.assertIn("if: ${{ always() }}", gate)
        self.assertIn("Test 1 - Reference idempotency", gate)
        self.assertIn("Test 3 - NLP evidence integrity", gate)
        for secondary in ("secondary-postgres", "secondary-windows"):
            job = re.search(rf"^  {secondary}:\n(.*?)(?=^  \S|\Z)", workflow, re.S | re.M)[1]
            self.assertIn("needs: [commit-backend, commit-frontend]", job)
        self.assertEqual(workflow.count("needs: [commit-backend, commit-frontend]"), 2)
