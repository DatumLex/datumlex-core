"""Exercise deployment barriers without GitHub, Render or database mutations."""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts/devops" / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


deploy = load("deploy_render")
with patch.dict(sys.modules, {"deploy_render": deploy}):
    monitor = load("monitor_api")
SHA = "a" * 40


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.run = {
            "repository": {"full_name": deploy.REPOSITORY},
            "head_repository": {"full_name": deploy.REPOSITORY},
            "event": "push",
            "head_branch": "main",
            "path": ".github/workflows/testes.yml",
            "status": "completed",
            "conclusion": "success",
            "head_sha": SHA,
        }
        self.jobs = [
            {"name": name, "conclusion": "success"} for name in deploy.REQUIRED_JOBS
        ]

    def test_exact_successful_main_commit_is_accepted(self):
        self.assertEqual(deploy.validate_ci(self.run, self.jobs, SHA), SHA)

    def test_api_traversal_and_unexpected_hosts_are_blocked_before_request(self):
        service = deploy.SERVICES["backend"]
        for base, path in [
            ("https://attacker.invalid", "/services/" + service),
            ("https://api.render.com/v1", f"/services/{service}/deploys/../../other"),
            (
                "https://api.render.com/v1",
                f"/services/{service}/deploys/dep-123?redirect=other",
            ),
            (
                "https://api.render.com/v1",
                f"/services/{service}/deploys/%2e%2e%2fother",
            ),
            ("https://api.render.com/v1", "/services/srv-unapproved/deploys"),
            ("https://api.github.com", "/repos/external/fork/git/ref/heads/main"),
            (
                "https://api.github.com",
                f"/repos/{deploy.REPOSITORY}/actions/runs/1/../../secrets",
            ),
        ]:
            with (
                self.subTest(path=path),
                patch.object(deploy.urllib.request, "urlopen") as request,
            ):
                with self.assertRaises(ValueError):
                    deploy.api(base, path, "fake-token")
                request.assert_not_called()

    def test_expected_api_routes_remain_available(self):
        service = deploy.SERVICES["backend"]
        routes = [
            (
                "https://api.github.com",
                f"/repos/{deploy.REPOSITORY}/actions/runs/1",
                None,
            ),
            (
                "https://api.github.com",
                f"/repos/{deploy.REPOSITORY}/actions/runs/1/attempts/2/jobs?per_page=100&page=1",
                None,
            ),
            (
                "https://api.github.com",
                f"/repos/{deploy.REPOSITORY}/git/ref/heads/main",
                None,
            ),
            ("https://api.render.com/v1", f"/services/{service}", None),
            (
                "https://api.render.com/v1",
                f"/services/{service}/deploys?limit=20",
                None,
            ),
            (
                "https://api.render.com/v1",
                f"/services/{service}/deploys/dep-123abc",
                None,
            ),
            (
                "https://api.render.com/v1",
                f"/services/{service}/deploys",
                {"commitId": SHA},
            ),
        ]
        for base, path, body in routes:
            with (
                self.subTest(path=path),
                patch.object(deploy.urllib.request, "urlopen") as request,
            ):
                request.return_value.__enter__.return_value = io.BytesIO(b"{}")
                self.assertEqual(deploy.api(base, path, "fake-token", body), {})
                self.assertEqual(request.call_args.args[0].full_url, base + path)

    def test_invalid_ci_provenance_is_blocked(self):
        for field, value in [
            ("event", "pull_request"),
            ("head_branch", "feature"),
            ("path", ".github/workflows/other.yml"),
            ("conclusion", "failure"),
            ("head_sha", "b" * 40),
            ("status", "in_progress"),
            ("head_repository", {"full_name": "external/fork"}),
        ]:
            with self.subTest(field=field):
                run = dict(self.run, **{field: value})
                with self.assertRaises(ValueError):
                    deploy.validate_ci(run, self.jobs, SHA)

    def test_missing_failed_skipped_and_duplicate_jobs_are_blocked(self):
        for jobs in [
            self.jobs[:-1],
            self.jobs + [self.jobs[0]],
            [dict(job, conclusion="skipped") for job in self.jobs],
            [dict(job, conclusion="failure") for job in self.jobs],
        ]:
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                deploy.validate_ci(self.run, jobs, SHA)

    def test_readiness_requires_sha_expiry_and_evidence(self):
        ready = {
            key: "Reviewed evidence reference"
            for key in (
                "restore_test_evidence",
                "migration_review_evidence",
                "external_trigger_control_evidence",
                "approved_by",
            )
        }
        ready.update(
            sha=SHA,
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        )
        deploy.validate_readiness(ready, SHA)
        for changes in [
            {"sha": "b" * 40},
            {"expires_at": "2000-01-01T00:00:00Z"},
            {"restore_test_evidence": ""},
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                deploy.validate_readiness(dict(ready, **changes), SHA)

    def test_different_render_sha_is_rejected(self):
        with self.assertRaises(ValueError):
            deploy.wait_for_live(
                "service",
                "deploy",
                SHA,
                lambda _: {"status": "live", "commit": {"id": "b" * 40}},
            )

    def test_provider_failure_is_rejected(self):
        with self.assertRaises(ValueError):
            deploy.wait_for_live(
                "service",
                "deploy",
                SHA,
                lambda _: {"status": "build_failed", "commit": {"id": SHA}},
            )

    def test_live_exact_version_is_accepted(self):
        result = {"status": "live", "commit": {"id": SHA}}
        self.assertEqual(
            deploy.wait_for_live("service", "deploy", SHA, lambda _: result), result
        )

    def test_polling_times_out(self):
        with self.assertRaises(TimeoutError):
            deploy.wait_for_live("service", "deploy", SHA, lambda _: {}, timeout=0)

    def test_service_auto_deploy_blocks_every_publication(self):
        calls = []

        def render(path, body=None):
            calls.append(body)
            return {"autoDeploy": "yes"}

        with self.assertRaises(ValueError):
            deploy.publish(SHA, render, {}, lambda: None)
        self.assertEqual(calls, [None])

    def test_successful_publication_pins_sha_and_runs_both_smokes(self):
        bodies = []

        def render(path, body=None):
            if body is not None:
                bodies.append(body)
                return {"id": "deployment"}
            if "/deploys/" in path:
                return {"status": "live", "commit": {"id": SHA}}
            if "?" in path:
                return [{"deploy": {"status": "live", "commit": {"id": "b" * 40}}}]
            name = next(
                name
                for name, service in deploy.SERVICES.items()
                if path.endswith(service)
            )
            return {
                "autoDeploy": "no",
                "branch": "main",
                "repo": f"https://github.com/{deploy.REPOSITORY}",
                "rootDir": name,
            }

        evidence = {}
        with patch.object(deploy, "smoke") as smoke:
            deploy.publish(SHA, render, evidence, lambda: None)
        self.assertEqual(smoke.call_count, 3)
        self.assertEqual([body["commitId"] for body in bodies], [SHA, SHA])
        self.assertEqual(evidence["backend"]["previous_sha"], "b" * 40)

    def test_health_failure_is_detected(self):
        with (
            patch.object(
                deploy.urllib.request, "urlopen", side_effect=OSError("unavailable")
            ),
            self.assertRaises(OSError),
        ):
            deploy.smoke("https://example.invalid", True)

    def test_missing_credentials_generates_sanitized_failure_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "evidence.json"
            with (
                patch.dict("os.environ", {}, clear=True),
                patch.object(
                    sys,
                    "argv",
                    ["deploy_render.py", "--run-id", "1"],
                ),
                patch.object(deploy, "REPORT_PATH", output),
            ):
                self.assertEqual(deploy.main(), 1)
            evidence = json.loads(output.read_text())
            self.assertEqual(evidence["status"], "BLOCKED")
            self.assertEqual(evidence["mode"], "dry-run")

    def test_ready_dry_run_never_calls_render(self):
        ready = {
            key: "Reviewed evidence reference"
            for key in (
                "restore_test_evidence",
                "migration_review_evidence",
                "external_trigger_control_evidence",
                "approved_by",
            )
        }
        ready.update(
            sha=SHA,
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        )
        calls = []

        def fake_api(base, path, token, body=None):
            calls.append((base, body))
            if "/jobs?" in path:
                return {"jobs": self.jobs}
            if "/git/ref/" in path:
                return {"object": {"sha": SHA}}
            return dict(self.run, run_attempt=1)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "evidence.json"
            with (
                patch.dict(
                    "os.environ",
                    {"GH_TOKEN": "fake", "CD_READINESS_JSON": json.dumps(ready)},
                ),
                patch.object(
                    sys,
                    "argv",
                    ["deploy_render.py", "--run-id", "1"],
                ),
                patch.object(deploy, "REPORT_PATH", output),
                patch.object(deploy, "api", side_effect=fake_api),
            ):
                self.assertEqual(deploy.main(), 0)
            self.assertEqual(json.loads(output.read_text())["status"], "READY_DRY_RUN")
        self.assertTrue(
            all(
                base == "https://api.github.com" and body is None
                for base, body in calls
            )
        )

    def test_main_advancing_stops_publication_before_post(self):
        calls = []

        def render(path, body=None):
            calls.append(body)
            name = next(
                name
                for name, service in deploy.SERVICES.items()
                if path.endswith(service)
            )
            return {
                "autoDeploy": "no",
                "branch": "main",
                "repo": f"https://github.com/{deploy.REPOSITORY}",
                "rootDir": name,
            }

        def changed():
            raise ValueError("Main advanced")

        with patch.object(deploy, "smoke"), self.assertRaises(ValueError):
            deploy.publish(SHA, render, {}, changed)
        self.assertTrue(all(body is None for body in calls))

    def test_unhealthy_existing_database_blocks_every_publication(self):
        calls = []

        def render(path, body=None):
            calls.append(body)
            name = next(
                name
                for name, service in deploy.SERVICES.items()
                if path.endswith(service)
            )
            return {
                "autoDeploy": "no",
                "branch": "main",
                "repo": f"https://github.com/{deploy.REPOSITORY}",
                "rootDir": name,
            }

        with (
            patch.object(
                deploy, "smoke", side_effect=ValueError("PostgreSQL unavailable")
            ),
            self.assertRaises(ValueError),
        ):
            deploy.publish(SHA, render, {}, lambda: None)
        self.assertTrue(all(body is None for body in calls))


class HealthTests(unittest.TestCase):
    def test_report_paths_are_fixed_and_cli_path_arguments_are_rejected(self):
        self.assertEqual(deploy.REPORT_PATH, ROOT / "output/cd/deployment.json")
        self.assertEqual(monitor.REPORT_PATH, ROOT / "output/cd/api-health.json")
        for module, argv in [
            (deploy, ["deploy_render.py", "--run-id", "1"]),
            (monitor, ["monitor_api.py"]),
        ]:
            for path in ("../../outside.json", "/outside.json", "C:/outside.json"):
                with (
                    self.subTest(module=module.__name__, path=path),
                    patch.object(sys, "argv", argv + ["--output", path]),
                    patch("sys.stderr"),
                    self.assertRaises(SystemExit) as stopped,
                ):
                    module.main()
                self.assertEqual(stopped.exception.code, 2)

    def test_healthy_api_needs_one_attempt(self):
        result = monitor.observe(check=lambda *args, **kwargs: None)
        self.assertEqual(result["status"], "HEALTHY")
        self.assertEqual(result["attempts"], 1)

    def test_temporary_failure_can_recover(self):
        from unittest.mock import Mock

        check = Mock(side_effect=[OSError("unavailable"), None])
        result = monitor.observe(check=check, sleep=lambda _: None)
        self.assertEqual(result["status"], "HEALTHY")
        self.assertEqual(result["attempts"], 2)

    def test_permanent_failure_is_bounded_and_sanitized(self):
        from unittest.mock import Mock

        result = monitor.observe(
            check=Mock(side_effect=OSError("sensitive-details")), sleep=lambda _: None
        )
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["attempts"], 3)
        self.assertNotIn("sensitive-details", json.dumps(result))

    def test_unbounded_attempt_count_is_rejected(self):
        with self.assertRaises(ValueError):
            monitor.observe(attempts=100)


if __name__ == "__main__":
    unittest.main()
