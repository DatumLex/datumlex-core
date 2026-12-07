"""Exercise failure propagation and credential/database isolation without real data."""

import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

CI = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, CI / f"{name}.py")
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


lint = module("lint")
check = module("check")


class GateTests(unittest.TestCase):
    def test_inherited_style_does_not_hide_new_diagnostics(self):
        new, critical = lint.evaluate([("old", False), ("new", False)], {"old": 1})
        self.assertEqual(dict(new), {"new": 1})
        self.assertFalse(critical)

    def test_repeating_an_existing_problem_is_a_regression(self):
        new, _ = lint.evaluate([("old", False), ("old", False)], {"old": 1})
        self.assertEqual(dict(new), {"old": 1})

    def test_critical_diagnostic_fails_even_if_in_baseline(self):
        _, critical = lint.evaluate([("undefined-name", True)], {"undefined-name": 1})
        self.assertEqual(critical, {"undefined-name"})

    def test_inventoried_diagnostics_still_fail_the_strict_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            inventory = Path(temporary) / "inventory.json"
            inventory.write_text('{"backend": {"old": 1}}')
            with patch.object(lint, "INVENTORY", inventory), patch.object(lint, "diagnostics", return_value=[("old", False)]):
                with patch.object(sys, "argv", ["lint.py", "backend"]), redirect_stdout(io.StringIO()):
                    self.assertEqual(lint.main(), 1)

    def test_unit_stage_cannot_inherit_database_or_provider_credentials(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://remote.invalid/production",
                                    "OPENAI_API_KEY": "fixture-secret", "DATAJUD_API_KEY": "fixture-secret"}):
            env = check.isolated_environment("unit")
        self.assertEqual(env["DATABASE_URL"], "")
        self.assertEqual(env["DATAJUD_API_KEY"], "")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env["PYTHON_DOTENV_DISABLED"], "1")

    def test_integration_does_not_fall_back_to_the_application_database(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://remote.invalid/production"}, clear=True):
            env = check.isolated_environment("integration")
        self.assertEqual(env["DATABASE_URL"], "")
        self.assertEqual(env["DJANGO_SETTINGS_MODULE"], "config.ci_settings")

    def test_each_integration_run_owns_a_different_disposable_test_database(self):
        first = check.isolated_environment("integration")["CI_TEST_DATABASE"]
        second = check.isolated_environment("integration")["CI_TEST_DATABASE"]
        self.assertNotEqual(first, second)
        self.assertRegex(first, r"^test_datumlex_ci_[a-z0-9]{12}$")

    def test_postgres_settings_reject_unsafe_test_database_names_before_connecting(self):
        env = check.isolated_environment("integration")
        env.update(CI_DATABASE_URL="postgresql://datumlex_ci:fixture@127.0.0.1/datumlex_ci",
                   CI_TEST_DATABASE="application_data")
        result = subprocess.run([sys.executable, "manage.py", "check", "--settings=config.ci_settings"],
                                cwd=check.BACKEND, env=env, capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unique disposable", result.stderr)

    def test_unit_and_integration_failures_propagate_to_the_runner_exit_code(self):
        for stage in ("unit", "integration"):
            calls = []

            def execute(command, **kwargs):
                calls.append(command)
                failure = "pytest" in command
                return SimpleNamespace(returncode=1 if failure else 0, stdout="fixture-sha\n" if "rev-parse" in command else "")

            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temporary:
                with patch.object(check, "OUTPUT", Path(temporary)), patch.object(check.subprocess, "run", side_effect=execute):
                    self.assertEqual(check.run(stage), 1)
                self.assertTrue(any("pytest" in command for command in calls))

    def test_postgres_settings_reject_non_disposable_targets_before_connecting(self):
        for url in ("postgresql://datumlex_ci:fixture@remote.invalid/datumlex_ci",
                    "postgresql://datumlex_ci:fixture@127.0.0.1/production",
                    "postgresql://application:fixture@127.0.0.1/datumlex_ci"):
            with self.subTest(url=url):
                env = check.isolated_environment("integration")
                env["CI_DATABASE_URL"] = url
                result = subprocess.run([sys.executable, "manage.py", "check", "--settings=config.ci_settings"],
                                        cwd=check.BACKEND, env=env, capture_output=True, text=True, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("disposable loopback datumlex_ci", result.stderr)

    def test_secondary_tool_suite_failures_cannot_be_reported_as_success(self):
        for failing in ("doctrine", "nlp_validation"):
            calls = []

            def execute(command, **kwargs):
                calls.append(command)
                failed = "unittest" in command and f"../tools/{failing}" in command
                return SimpleNamespace(returncode=1 if failed else 0,
                                       stdout="fixture-sha\n" if "rev-parse" in command else "")

            with self.subTest(suite=failing), tempfile.TemporaryDirectory() as temporary:
                with patch.object(check, "OUTPUT", Path(temporary)), patch.object(check.subprocess, "run", side_effect=execute):
                    self.assertEqual(check.run("integration"), 1)
                self.assertTrue(any("unittest" in command and f"../tools/{failing}" in command for command in calls))
