"""Exercise real SLA evaluation, recovery and fail-closed API behavior."""

import copy
import importlib.util
import io
import json
import os
import re
import tempfile
import unittest
import urllib.error
import zipfile
from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "sla_monitor.py"
SPEC = importlib.util.spec_from_file_location("sla_monitor", SCRIPT)
sla = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sla)
NOW = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)


def event(name, status, hours, previous=""):
    return {"id": name, "status": status, "previousStatus": previous,
            "createdAt": sla.iso(NOW - timedelta(hours=hours)), "project": {"id": sla.PROJECT}}


def snapshots(status="Backlog", hours=1, assignees=None):
    values = [{"number": n, "title": "Synthetic engineering fixture", "status": "Backlog",
               "item_id": "item-" + str(n), "status_version": "v1", "sprint": "Sprint 4",
               "assignees": [], "events": [event("event-" + str(n), "Backlog", 1)]} for n in sla.TASKS]
    values[0].update(status=status, assignees=["developer"] if assignees is None else assignees,
                     events=[event("entry", status, hours, "Backlog" if status != "Backlog" else "")])
    return values


class FakeAPI:
    def __init__(self, values=None):
        self.values = values or snapshots()
        self.posts = []
        self.saved_comments = {}
        self.now = NOW
        self.fail_read = False
        self.ambiguous_post = False
        self.change_before_post = False
        self.paginate = False
        self.calls = []

    def request(self, method, path, payload=None, **kwargs):
        self.calls.append((method, path))
        if method == "GET":
            if self.fail_read:
                raise sla.MonitorError("GitHub API HTTP 403; missing Issues read access")
            number = int(re.search(r"issues/(\d+)", path)[1])
            return self.saved_comments.get(number, [])
        number = int(re.search(r"issues/(\d+)", path)[1])
        result = {"id": len(self.posts) + 1, "created_at": sla.iso(self.now),
                  "body": payload["body"], "user": {"login": "github-actions[bot]"}}
        self.posts.append((number, result))
        self.saved_comments.setdefault(number, []).append(result)
        if self.ambiguous_post:
            self.ambiguous_post = False
            raise sla.MonitorError("Ambiguous timeout after posting")
        return result

    def graphql(self, query, variables=None):
        if self.fail_read:
            raise sla.MonitorError("GitHub API HTTP 403; missing Projects read access")
        if "organization(" in query:
            fields = [{"id": "assignee-field", "name": "Assignees"},
                      {"id": "status-field", "name": "Status", "options": [{"name": "In progress"}]},
                      {"id": "sprint-field", "name": "Sprint", "options": [{"name": "Sprint 4"}]}]
            return {"organization": {"projectV2": {"id": sla.PROJECT, "title": "Product Backlog",
                    "closed": False, "viewerCanUpdate": False,
                    "fields": {"nodes": fields + [{}], "pageInfo": {"hasNextPage": False}}}}}
        value = next(v for v in self.values if v["number"] == variables["number"])
        issue = {"number": value["number"], "title": value["title"],
                 "assignees": {"nodes": [{"login": u} for u in value["assignees"]],
                               "pageInfo": {"hasNextPage": False}},
                 "projectItems": {"nodes": [{"id": value["item_id"], "project": {"id": sla.PROJECT},
                    "status": {"name": value["status"], "updatedAt": value["status_version"]},
                    "sprint": {"name": value["sprint"]}}], "pageInfo": {"hasNextPage": False}}}
        if "timelineItems" in query:
            nodes = value["events"]
            next_page = self.paginate and len(nodes) > 1 and variables["cursor"] is None
            selected = nodes[:1] if next_page else nodes[1:] if self.paginate and variables["cursor"] else nodes
            issue["timelineItems"] = {"nodes": selected,
                                      "pageInfo": {"hasNextPage": next_page, "endCursor": "page-2"}}
        elif self.change_before_post:
            issue["projectItems"]["nodes"][0]["status"]["updatedAt"] = "new-version"
        return {"repository": {"issue": issue}}


class SLATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "state.json"

    def run_monitor(self, values, state=None, now=NOW, api=None, dry_run=True):
        return sla.monitor(api or FakeAPI(values), state or sla.empty_state(), values,
                           now, dry_run, self.path)

    def test_backlog_never_notifies(self):
        api = FakeAPI(snapshots("Backlog", 100))
        _, report = self.run_monitor(api.values, api=api, dry_run=False)
        self.assertEqual(report["notifications_posted"], [])
        self.assertEqual(api.posts, [])

    def test_under_24_elapsed_hours(self):
        _, report = self.run_monitor(snapshots("In progress", 23.99))
        self.assertFalse(report["tasks"][0]["overdue"])

    def test_overdue_mentions_responsible(self):
        api = FakeAPI(snapshots("In progress", 25))
        _, report = self.run_monitor(api.values, api=api, dry_run=False)
        self.assertEqual(report["notifications_posted"], [209])
        self.assertIn("@developer", api.posts[0][1]["body"])
        self.assertTrue(self.path.exists())

    def test_exactly_24_hours_is_not_more_than_the_sla(self):
        _, report = self.run_monitor(snapshots("In progress", 24))
        self.assertFalse(report["tasks"][0]["overdue"])
        self.assertEqual(report["notifications_planned"], [])

    def test_overdue_without_assignee_is_visible_but_not_posted(self):
        _, report = self.run_monitor(snapshots("In progress", 30, []))
        self.assertEqual(report["notifications_planned"], [])
        self.assertEqual(report["metrics"]["overdue_without_assignee"], 1)

    def test_repeat_only_after_24_hours_since_actual_notification(self):
        api = FakeAPI(snapshots("In progress", 25))
        state, _ = self.run_monitor(api.values, api=api, dry_run=False)
        state, report = self.run_monitor(api.values, state, NOW + timedelta(hours=23), api, False)
        self.assertEqual(report["notifications_posted"], [])
        api.now = NOW + timedelta(hours=24)
        _, report = self.run_monitor(api.values, state, api.now, api, False)
        self.assertEqual(report["notifications_posted"], [209])
        self.assertEqual(len(api.posts), 2)

    def test_status_change_stops_count_and_records_completed_breach(self):
        values = snapshots("In review", 2)
        values[0]["events"] = [event("old", "In progress", 30, "Backlog"),
                                event("review", "In review", 2, "In progress")]
        _, report = self.run_monitor(values)
        self.assertFalse(report["tasks"][0]["overdue"])
        self.assertEqual(report["metrics"]["completed_breached_sla"], 1)
        self.assertEqual(report["metrics"]["stage_time"]["In progress"]["seconds"], 28 * 3600)

    def test_intermediate_transitions_and_reentry_are_not_missed(self):
        values = snapshots("In progress", 2)
        values[0]["events"] = [event("old", "In progress", 30),
                                event("review", "In review", 3, "In progress"),
                                event("new", "In progress", 2, "In review")]
        api = FakeAPI(values)
        api.paginate = True
        _, collected = sla.collect(api)
        _, report = self.run_monitor(collected)
        self.assertEqual(len(report["tasks"][0]["intervals"]), 3)
        self.assertFalse(report["tasks"][0]["overdue"])

    def test_missing_history_starts_at_first_observation(self):
        values = snapshots("In progress", 100)
        values[0]["events"] = []
        values[0]["updated_at"] = "2000-01-01T00:00:00Z"
        state, report = self.run_monitor(values)
        self.assertEqual(report["tasks"][0]["active"]["seconds"], 0)
        self.assertIsNotNone(report["tasks"][0]["limitation"])
        _, later = self.run_monitor(values, state, NOW + timedelta(hours=25))
        self.assertTrue(later["tasks"][0]["overdue"])

    def test_dry_run_does_not_mutate_state_or_post(self):
        values = snapshots("In progress", 30)
        state = sla.empty_state()
        original = copy.deepcopy(state)
        api = FakeAPI(values)
        _, report = self.run_monitor(values, state, api=api)
        self.assertEqual(report["notifications_planned"], [209])
        self.assertEqual(state, original)
        self.assertEqual(api.posts, [])
        self.assertFalse(self.path.exists())

    def test_ambiguous_post_recovered_from_comment_marker(self):
        api = FakeAPI(snapshots("In progress", 30))
        api.ambiguous_post = True
        with self.assertRaises(sla.MonitorError):
            self.run_monitor(api.values, api=api, dry_run=False)
        state = json.loads(self.path.read_text())
        _, report = self.run_monitor(api.values, state, api=api, dry_run=False)
        self.assertEqual(report["notifications_posted"], [])
        self.assertEqual(len(api.posts), 1)

    def test_late_authoritative_event_retains_reminder_episode(self):
        values = snapshots("In progress", 30)
        values[0]["events"] = []
        api = FakeAPI(values)
        state, _ = self.run_monitor(values, api=api, dry_run=False)
        api.now = NOW + timedelta(hours=25)
        state, first = self.run_monitor(values, state, api.now, api, False)
        old_episode = first["tasks"][0]["episode"]
        values[0]["events"] = [event("late", "In progress", 1)]
        _, later = self.run_monitor(values, state, api.now + timedelta(hours=1), api, False)
        self.assertEqual(later["tasks"][0]["episode"], old_episode)
        self.assertEqual(later["notifications_posted"], [])

    def test_scope_and_sprint_are_enforced(self):
        values = snapshots("In progress", 30)
        values[0]["sprint"] = "Sprint 3"
        _, report = self.run_monitor(values)
        self.assertEqual(report["tasks"][0]["status"], "Out of scope")
        values[0]["number"] = 215
        with self.assertRaises(sla.MonitorError):
            self.run_monitor(values)

    def test_comment_read_failure_prevents_all_writes(self):
        values = snapshots("In progress", 30)
        api = FakeAPI(values)
        api.fail_read = True
        with self.assertRaises(sla.MonitorError):
            self.run_monitor(values, api=api, dry_run=False)
        self.assertEqual(api.posts, [])
        self.assertFalse(self.path.exists())

    def test_status_version_change_before_post_fails_closed(self):
        api = FakeAPI(snapshots("In progress", 30))
        api.change_before_post = True
        with self.assertRaises(sla.MonitorError):
            self.run_monitor(api.values, api=api, dry_run=False)
        self.assertEqual(api.posts, [])

    def test_api_permission_failure_is_sanitized(self):
        with patch.dict(os.environ, {"SLA_PROJECTS_TOKEN": "synthetic-secret-never-log"}):
            with patch("urllib.request.build_opener") as opener:
                opener.return_value.open.side_effect = urllib.error.HTTPError("https://api.github.com/graphql", 403, "Forbidden", {}, None)
                with self.assertRaisesRegex(sla.MonitorError, "HTTP 403") as caught:
                    sla.GitHub().graphql("query { viewer { login } }")
        self.assertNotIn("synthetic-secret", str(caught.exception))

    def test_local_transport_cannot_post(self):
        with self.assertRaises(sla.MonitorError):
            sla.GitHub(use_gh=True).request("POST", "repos/DatumLex/datumlex-core/issues/209/comments", {})

    def test_same_status_event_does_not_restart_clock(self):
        values = snapshots("In progress", 30)
        values[0]["events"].append(event("no-change", "In progress", 1, "In progress"))
        _, report = self.run_monitor(values)
        self.assertTrue(report["tasks"][0]["overdue"])

    def test_corrupt_or_foreign_state_rejected(self):
        state = sla.empty_state()
        state["repository"] = "someone/else"
        with self.assertRaises(sla.MonitorError):
            sla.validate_state(state)

    def test_archive_restoration_and_expiry_fail_closed(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("state.json", json.dumps(sla.empty_state()))
        class ArtifactAPI:
            expired = False

            def request(self, method, path, **kwargs):
                if "actions/artifacts?" in path:
                    return {"artifacts": [{"id": 1, "name": sla.ARTIFACT + "-2-1", "expired": self.expired,
                                           "workflow_run": {"id": 2}}]}
                if "actions/runs/" in path:
                    return {"head_branch": "main", "event": "schedule", "path": ".github/workflows/sla-monitor.yml",
                            "head_repository": {"full_name": sla.REPOSITORY}}
                return data.getvalue()
        api = ArtifactAPI()
        sla.restore_state(api, self.path)
        self.assertEqual(json.loads(self.path.read_text()), sla.empty_state())
        api.expired = True
        with self.assertRaisesRegex(sla.MonitorError, "expired"):
            sla.restore_state(api, self.path, initialize=True)

    def test_empty_state_requires_explicit_initialization(self):
        class EmptyAPI:
            def request(self, *args, **kwargs):
                return {"artifacts": []}
        with self.assertRaises(sla.MonitorError):
            sla.restore_state(EmptyAPI(), self.path)
        sla.restore_state(EmptyAPI(), self.path, allow_empty=True)
        self.assertFalse(self.path.exists())
        sla.restore_state(EmptyAPI(), self.path, initialize=True)
        self.assertTrue(self.path.exists())

    def test_workflow_limits_permissions_and_serializes_runs(self):
        workflow = (SCRIPT.parents[1] / ".github/workflows/sla-monitor.yml").read_text(encoding="utf-8")
        self.assertIn("'17 * * * *'", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertIn("issues: write", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertNotIn("push:", workflow)

    def test_project_mutations_are_rejected(self):
        with self.assertRaisesRegex(sla.MonitorError, "query-only"):
            sla.GitHub(use_gh=True).graphql("mutation { deleteSomething }")

    def test_unrelated_project_field_union_types_do_not_break_metadata(self):
        metadata = sla.project_metadata(FakeAPI())
        self.assertEqual(set(metadata["fields"]), {"Status", "Sprint", "Assignees"})

    def test_breach_history_is_persisted_without_an_assignee(self):
        state, _ = self.run_monitor(snapshots("In progress", 30, []), dry_run=False)
        breaches = list(state["tasks"]["209"]["breaches"].values())
        self.assertEqual(len(breaches), 1)
        self.assertEqual(breaches[0]["deadline_at"], sla.iso(NOW - timedelta(hours=6)))
        self.assertEqual(breaches[0]["assignees_at_observation"], [])

    def test_future_history_is_rejected(self):
        state, _ = self.run_monitor(snapshots())
        state["tasks"]["209"]["transitions"][0]["id"] = "unverifiable-future-observation"
        state["tasks"]["209"]["transitions"][0]["at"] = sla.iso(NOW + timedelta(hours=1))
        with self.assertRaisesRegex(sla.MonitorError, "future"):
            self.run_monitor(snapshots(), state)

    def test_notify_cli_is_blocked_outside_trusted_actions(self):
        report = Path(self.temp.name) / "failure.json"
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with patch("sys.argv", ["sla_monitor.py", "--notify", "--report", str(report)]):
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(sla.main(), 1)
        self.assertIn("trusted official main", json.loads(report.read_text())["error"])


if __name__ == "__main__":
    unittest.main()
