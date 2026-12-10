"""Stage placement, exact-SHA barriers and actual failing-test propagation."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "pipeline.py"
spec = importlib.util.spec_from_file_location("pipeline", SCRIPT)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class StageTests(unittest.TestCase):
    def test_build_and_dependency_checks_belong_to_the_requested_stages(self):
        commit = [args for args, _ in pipeline.stage_commands("commit", Path("unused"))]
        secondary = [args for args, _ in pipeline.stage_commands("secondary", Path("unused"))]
        self.assertTrue(any(args[-3:] == ["-m", "pip", "check"] for args in commit))
        self.assertFalse(any(args[-2:] == ["run", "build"] for args in commit))
        self.assertTrue(any(args[-2:] == ["run", "build"] for args in secondary))

    def test_real_unit_failure_blocks_all_secondary_calls(self):
        calls = []

        def execute(stage, base, probe=None):
            calls.append(stage)
            self.assertEqual(stage, "commit")
            self.assertTrue(probe.is_file())
            result = subprocess.run([sys.executable, "-m", "pytest", "-c", str(pipeline.ROOT / "backend/pyproject.toml"),
                                     "--ds=config.test_settings", "-q", str(probe)],
                                    cwd=pipeline.ROOT / "backend", capture_output=True, text=True, check=False, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("Controlled local CI fault injection", result.stdout)
            return {"stage": stage, "exit_code": result.returncode}

        pipeline.CI_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=pipeline.CI_ROOT) as directory, patch.object(pipeline, "revision", return_value="fixture-source"):
            base = Path(directory)
            self.assertEqual(pipeline.run_all(base, True, executor=execute), 1)
            report = json.loads((base / "pipeline.json").read_text(encoding="utf-8"))
            self.assertEqual(calls, ["commit"])
            self.assertTrue(all(not value["executed"] for value in report["stages"][1:]))
            self.assertFalse(any(base.glob("controlled-failure-*")))

    def test_successful_commit_allows_both_secondary_jobs(self):
        calls = []

        def execute(stage, base):
            calls.append(stage)
            return {"stage": stage, "exit_code": 0}

        with tempfile.TemporaryDirectory() as directory, patch.object(pipeline, "revision", return_value="fixture-source"):
            self.assertEqual(pipeline.run_all(Path(directory), executor=execute), 0)
        self.assertEqual(calls, ["commit", "secondary", "windows"])

    def test_secondary_rejects_failed_or_foreign_sha_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "commit").mkdir()
            path = base / "commit/commit.json"
            for evidence in ({"exit_code": 1, "sha": "same"}, {"exit_code": 0, "sha": "foreign"}):
                path.write_text(json.dumps(evidence), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "exact SHA"):
                    pipeline.require_commit(base, "same")

    def test_one_ci_workflow_and_sla_monitor_have_separate_triggers(self):
        directory = pipeline.ROOT / ".github/workflows"
        workflows = list(directory.glob("*.yml")) + list(directory.glob("*.yaml"))
        names = {path.name for path in workflows}
        self.assertLessEqual({"testes.yml", "sla-monitor.yml"}, names)
        self.assertLessEqual(names, {"testes.yml", "sla-monitor.yml", "cd.yml", "api-health.yml"})
        for path in workflows:
            if path.name != "testes.yml":
                operational = path.read_text(encoding="utf-8")
                self.assertNotIn("name: Commit Build", operational)
                self.assertNotIn("name: Secondary Build", operational)
        text = (directory / "testes.yml").read_text(encoding="utf-8")
        self.assertIn("process-evidence:", text)
        self.assertIn("github.event_name != 'schedule'", text)
        self.assertIn("ref: main", text)
        sla = (directory / "sla-monitor.yml").read_text(encoding="utf-8")
        self.assertIn("schedule:", sla)
        self.assertIn("workflow_dispatch:", sla)
        self.assertNotIn("pull_request:", sla)
        self.assertNotIn("push:", sla)
        self.assertNotIn("commit-build:", sla)
        self.assertNotIn("secondary-build:", sla)

    def test_workflow_inventory_rejects_unapproved_publishers(self):
        original = pipeline.ROOT / ".github/workflows"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflows = root / ".github/workflows"
            workflows.mkdir(parents=True)
            for name in ("testes.yml", "sla-monitor.yml"):
                (workflows / name).write_bytes((original / name).read_bytes())
            (workflows / "unapproved.yml").write_text("name: Unapproved publisher\n", encoding="utf-8")
            with patch.object(pipeline, "ROOT", root), self.assertRaises(AssertionError):
                self.test_one_ci_workflow_and_sla_monitor_have_separate_triggers()

    def test_workflow_inventory_allows_operations_without_duplicate_ci(self):
        original = pipeline.ROOT / ".github/workflows"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflows = root / ".github/workflows"
            workflows.mkdir(parents=True)
            for name in ("testes.yml", "sla-monitor.yml"):
                (workflows / name).write_bytes((original / name).read_bytes())
            for name in ("cd.yml", "api-health.yml"):
                (workflows / name).write_text("name: Operational workflow\n", encoding="utf-8")
            with patch.object(pipeline, "ROOT", root):
                self.test_one_ci_workflow_and_sla_monitor_have_separate_triggers()
            (workflows / "cd.yml").write_text("name: Commit Build\n", encoding="utf-8")
            with patch.object(pipeline, "ROOT", root), self.assertRaises(AssertionError):
                self.test_one_ci_workflow_and_sla_monitor_have_separate_triggers()
