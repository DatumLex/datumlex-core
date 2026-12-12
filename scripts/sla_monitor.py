"""Observe six Sprint 4 ProjectV2 tasks without modifying project fields."""

import argparse
import copy
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPOSITORY = "DatumLex/datumlex-core"
PROJECT = "PVT_kwDOEzCF4s4BiZg5"
TASKS = tuple(range(209, 215))
ARTIFACT = "sprint4-sla-state-v1"
DAY = 86400
MAX_PAGES = 200


class MonitorError(Exception):
    """Fail closed rather than infer a status, permission or notification result."""


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise MonitorError("Timestamps must include a timezone")
    return parsed.astimezone(timezone.utc)


def iso(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def empty_state():
    return {"version": 1, "repository": REPOSITORY, "project": PROJECT, "tasks": {}}


def validate_state(state):
    if (state.get("version"), state.get("repository"), state.get("project")) != (1, REPOSITORY, PROJECT):
        raise MonitorError("State schema or scope mismatch")
    if not isinstance(state.get("tasks"), dict) or set(state["tasks"]) - {str(n) for n in TASKS}:
        raise MonitorError("Invalid task state scope")
    for task in state["tasks"].values():
        ids = set()
        for transition in task["transitions"]:
            if transition["id"] in ids or not isinstance(transition["status"], str):
                raise MonitorError("Invalid transition history")
            ids.add(transition["id"])
            timestamp(transition["at"])
    return state


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected.host != req.host:
            redirected.remove_header("Authorization")
        return redirected


class GitHub:
    def __init__(self, use_gh=False):
        self.use_gh = use_gh

    def request(self, method, path, payload=None, project=False, binary=False):
        if project and (not payload or not payload.get("query", "").lstrip().startswith("query")):
            raise MonitorError("Project access is query-only; mutations are forbidden")
        if self.use_gh:
            if method != "GET" and not (project and path == "graphql"):
                raise MonitorError("Local gh transport is read-only")
            args = ["gh", "api", path]
            if payload is not None:
                args += ["--input", "-"]
            result = subprocess.run(args, input=json.dumps(payload).encode() if payload is not None else None,
                                    capture_output=True, check=False)
            if result.returncode:
                raise MonitorError("GitHub CLI API request failed; check project/repository access")
            raw = result.stdout
        else:
            token = os.environ.get("SLA_PROJECTS_TOKEN" if project else "GITHUB_TOKEN")
            if not token:
                raise MonitorError("Missing SLA_PROJECTS_TOKEN (Projects read) or GITHUB_TOKEN (repository)")
            req = urllib.request.Request("https://api.github.com/" + path, method=method,
                                         data=json.dumps(payload).encode() if payload is not None else None,
                                         headers={"Authorization": "Bearer " + token,
                                                  "Accept": "application/vnd.github+json",
                                                  "Content-Type": "application/json",
                                                  "X-GitHub-Api-Version": "2022-11-28"})
            try:
                with urllib.request.build_opener(SafeRedirect()).open(req, timeout=40) as response:
                    raw = response.read(5_000_001)
            except urllib.error.HTTPError as error:
                raise MonitorError(f"GitHub API HTTP {error.code}; verify permissions/rate limits") from None
            except (urllib.error.URLError, TimeoutError):
                raise MonitorError("GitHub API unavailable; writes are not retried") from None
        if len(raw) > 5_000_000:
            raise MonitorError("API response exceeds the safety bound")
        if binary:
            return raw
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("errors"):
            raise MonitorError("GraphQL access/schema error; no partial data accepted")
        return data

    def graphql(self, query, variables=None):
        return self.request("POST", "graphql", {"query": query, "variables": variables or {}}, project=True)["data"]


def project_metadata(api):
    query = """query { organization(login:"DatumLex") { projectV2(number:1) {
      id title closed viewerCanUpdate fields(first:100) { pageInfo { hasNextPage }
      nodes { ... on ProjectV2Field { id name }
              ... on ProjectV2SingleSelectField { id name options { id name } } } } } } }"""
    project = api.graphql(query)["organization"]["projectV2"]
    if not project or project["id"] != PROJECT or project["closed"] or project["fields"]["pageInfo"]["hasNextPage"]:
        raise MonitorError("Expected open Product Backlog project/complete fields unavailable")
    fields = {f["name"]: f for f in project["fields"]["nodes"] if f and "name" in f}
    if not {"Status", "Sprint", "Assignees"} <= fields.keys():
        raise MonitorError("Required Status, Sprint and Assignees fields unavailable")
    for name, option in [("Status", "In progress"), ("Sprint", "Sprint 4")]:
        if option not in [v["name"] for v in fields[name].get("options", [])]:
            raise MonitorError("Expected Status/Sprint option unavailable")
    return {"id": project["id"], "title": project["title"], "fields": fields,
            "viewer_can_update": project["viewerCanUpdate"]}


def collect(api):
    metadata = project_metadata(api)
    snapshots = []
    query = """query($number:Int!, $cursor:String) {
      repository(owner:"DatumLex",name:"datumlex-core") { issue(number:$number) {
        number title assignees(first:100) { nodes { login } pageInfo { hasNextPage } }
        projectItems(first:100) { pageInfo { hasNextPage } nodes { id project { id }
          status:fieldValueByName(name:"Status") { ... on ProjectV2ItemFieldSingleSelectValue { name updatedAt } }
          sprint:fieldValueByName(name:"Sprint") { ... on ProjectV2ItemFieldSingleSelectValue { name } } } }
        timelineItems(first:100,after:$cursor,itemTypes:[PROJECT_V2_ITEM_STATUS_CHANGED_EVENT]) {
          pageInfo { hasNextPage endCursor } nodes { ... on ProjectV2ItemStatusChangedEvent {
            id createdAt previousStatus status project { id } } } }
      } } }"""
    for number in TASKS:
        events, cursor, seen = [], None, set()
        first = None
        for _ in range(MAX_PAGES):
            issue = api.graphql(query, {"number": number, "cursor": cursor})["repository"]["issue"]
            if not issue or issue["number"] != number:
                raise MonitorError("An allowlisted issue is inaccessible")
            if issue["assignees"]["pageInfo"]["hasNextPage"] or issue["projectItems"]["pageInfo"]["hasNextPage"]:
                raise MonitorError("Assignees/project membership exceeds supported bound")
            if first is not None and (issue["assignees"] != first["assignees"] or issue["projectItems"] != first["projectItems"]):
                raise MonitorError("Issue changed during pagination; retry next run")
            first = issue
            timeline = issue["timelineItems"]
            events += [v for v in timeline["nodes"] if v.get("project", {}).get("id") == PROJECT]
            page = timeline["pageInfo"]
            if not page["hasNextPage"]:
                break
            cursor = page["endCursor"]
            if not cursor or cursor in seen:
                raise MonitorError("Timeline pagination cursor did not advance")
            seen.add(cursor)
        else:
            raise MonitorError("Timeline pagination bound exceeded")
        items = [v for v in issue["projectItems"]["nodes"] if v["project"]["id"] == PROJECT]
        if len(items) > 1:
            raise MonitorError("Ambiguous project membership")
        item = items[0] if items else {}
        snapshots.append({"number": number, "title": issue["title"], "item_id": item.get("id"),
                          "status": (item.get("status") or {}).get("name"),
                          "status_version": (item.get("status") or {}).get("updatedAt"),
                          "sprint": (item.get("sprint") or {}).get("name"),
                          "assignees": [v["login"] for v in issue["assignees"]["nodes"]], "events": events})
    return metadata, snapshots


def observe(state, snapshot, now):
    key = str(snapshot["number"])
    task = state["tasks"].setdefault(key, {"first_observed_at": iso(now), "transitions": [], "notifications": []})
    transitions = {t["id"]: t for t in task["transitions"]}
    for event in snapshot["events"]:
        if timestamp(event["createdAt"]) > now:
            raise MonitorError("Future status event; check the clock before notifying")
        if event["status"] == event["previousStatus"]:
            continue
        old = transitions.get(event["id"], {})
        transitions[event["id"]] = {**old, "id": event["id"], "at": event["createdAt"],
                                     "status": event["status"], "previous_status": event["previousStatus"],
                                     "source": "project_status_event"}
    ordered = sorted(transitions.values(), key=lambda t: (timestamp(t["at"]), t["id"]))
    if any(timestamp(t["at"]) > now for t in ordered):
        raise MonitorError("Persisted status history is in the future")
    # Replace an observation with later-arriving reliable evidence for the same interval.
    authoritative = [t for t in ordered if t["source"] == "project_status_event"]
    for t in list(ordered):
        preceding = [a for a in authoritative if timestamp(a["at"]) <= timestamp(t["at"])]
        blocked = preceding and any(o["source"] == "first_observation" and o["status"] != t["status"]
                                    and timestamp(preceding[-1]["at"]) < timestamp(o["at"]) < timestamp(t["at"])
                                    for o in ordered)
        if t["source"] == "first_observation" and preceding and preceding[-1]["status"] == t["status"] and not blocked:
            preceding[-1]["episode_anchor"] = t.get("episode_anchor", t["id"])
            ordered.remove(t)
    status = snapshot["status"] if snapshot["sprint"] == "Sprint 4" and snapshot["item_id"] else "Out of scope"
    status = status or "Missing status"
    if not ordered or ordered[-1]["status"] != status:
        ordered.append({"id": "observation:" + iso(now), "at": iso(now), "status": status,
                        "previous_status": ordered[-1]["status"] if ordered else None,
                        "source": "first_observation"})
    intervals = []
    for i, transition in enumerate(ordered):
        end = timestamp(ordered[i + 1]["at"]) if i + 1 < len(ordered) else now
        intervals.append({**transition, "ended_at": iso(end) if i + 1 < len(ordered) else None,
                          "seconds": max(0, (end - timestamp(transition["at"])).total_seconds())})
    task.update(transitions=ordered, status=status, assignees=snapshot["assignees"],
                item_id=snapshot["item_id"], observed_at=iso(now))
    active = intervals[-1]
    anchor = active.get("episode_anchor", active["id"])
    episode = hashlib.sha256(f"{REPOSITORY}:{PROJECT}:{key}:{anchor}".encode()).hexdigest()
    breaches = task.setdefault("breaches", {})
    for period in intervals:
        if period["status"].casefold() == "in progress" and period["seconds"] > SLA_SECONDS:
            period_anchor = period.get("episode_anchor", period["id"])
            breach_id = hashlib.sha256(f"{REPOSITORY}:{PROJECT}:{key}:{period_anchor}".encode()).hexdigest()
            breach = breaches.setdefault(breach_id, {"first_detected_at": iso(now)})
            breach.update(deadline_at=iso(timestamp(period["at"]) + timedelta(seconds=SLA_SECONDS)),
                          source=period["source"], backfilled=period["ended_at"] is not None,
                          assignees_at_observation=snapshot["assignees"])
    return {"number": snapshot["number"], "status": status, "assignees": snapshot["assignees"],
            "active": active, "intervals": intervals, "episode": episode,
            "overdue": status.casefold() == "in progress" active["seconds"] > SLA_SECONDS,
            "time_provenance": active["source"],
            "status_version": snapshot.get("status_version"), "item_id": snapshot["item_id"],
            "limitation": "Entry time is a first observation, not a proven transition" if active["source"] != "project_status_event" else None}


def marker(episode):
    return f"<!-- datumlex-sla-v1:{episode} -->"


def comments(api, number):
    result = []
    for page in range(1, MAX_PAGES + 1):
        batch = api.request("GET", f"repos/{REPOSITORY}/issues/{number}/comments?per_page=100&page={page}")
        result += batch
        if len(batch) < 100:
            return result
    raise MonitorError("Comment pagination bound exceeded; cannot safely deduplicate")


def notification_due(row, history, existing, now):
    if not row["overdue"] or not row["assignees"]:
        return False
    sent = [timestamp(n["at"]) for n in history if n["episode"] == row["episode"]]
    sent += [timestamp(c["created_at"]) for c in existing
             if c.get("user", {}).get("login") == "github-actions[bot]" and marker(row["episode"]) in c.get("body", "")]
    if sent and max(sent) > now:
        raise MonitorError("Future notification timestamp")
    return not sent or (now - max(sent)).total_seconds() >= DAY


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)


def verify_before_post(api, row):
    query = """query($number:Int!) { repository(owner:"DatumLex",name:"datumlex-core") {
      issue(number:$number) { assignees(first:100) { nodes { login } pageInfo { hasNextPage } }
      projectItems(first:100) { pageInfo { hasNextPage } nodes { id project { id }
      status:fieldValueByName(name:"Status") { ... on ProjectV2ItemFieldSingleSelectValue { name updatedAt } }
      sprint:fieldValueByName(name:"Sprint") { ... on ProjectV2ItemFieldSingleSelectValue { name } } } } } } }"""
    issue = api.graphql(query, {"number": row["number"]})["repository"]["issue"]
    if not issue or issue["assignees"]["pageInfo"]["hasNextPage"] or issue["projectItems"]["pageInfo"]["hasNextPage"]:
        raise MonitorError("Cannot revalidate the notification target")
    items = [v for v in issue["projectItems"]["nodes"] if v["project"]["id"] == PROJECT]
    if (len(items) != 1 or items[0]["id"] != row["item_id"]
            or (items[0].get("sprint") or {}).get("name") != "Sprint 4"
            or (items[0].get("status") or {}).get("name") != row["status"]
            or (items[0].get("status") or {}).get("updatedAt") != row["status_version"]
            or sorted(v["login"] for v in issue["assignees"]["nodes"]) != sorted(row["assignees"])):
        raise MonitorError("Status, Sprint or assignee changed before notification; retry next run")


def summarize(rows):
    stages = {}
    completed = []
    for row in rows:
        for period in row["intervals"]:
            stage = stages.setdefault(period["status"], {"seconds": 0, "completed_intervals": 0})
            stage["seconds"] += period["seconds"]
            stage["completed_intervals"] += period["ended_at"] is not None
            if period["status"].casefold() == "in progress" and period["ended_at"]:
                completed.append(period)
    met = sum(p["seconds"] <= SLA_SECONDS for p in completed)
    return {"stage_time": stages, "completed_in_progress_intervals": len(completed),
            "completed_within_sla": met, "completed_breached_sla": len(completed) - met,
            "completed_compliance_rate": met / len(completed) if completed else None,
            "active_overdue": sum(r["overdue"] for r in rows),
            "overdue_without_assignee": sum(r["overdue"] and not r["assignees"] for r in rows)}


def monitor(api, state, snapshots, now, dry_run=True, state_path=None):
    if {s["number"] for s in snapshots} != set(TASKS) or len(snapshots) != len(TASKS):
        raise MonitorError("Exactly the six allowlisted tasks are required")
    updated = copy.deepcopy(validate_state(state))
    rows = [observe(updated, s, now) for s in snapshots]
    # Read and validate every notification candidate before any write.
    plans = []
    for row in rows:
        if row["overdue"] and row["assignees"]:
            if any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", u) for u in row["assignees"]):
                raise MonitorError("Invalid assignee login")
            existing = comments(api, row["number"])
            history = updated["tasks"][str(row["number"])]["notifications"]
            if notification_due(row, history, existing, now):
                plans.append(row)
    if not dry_run:
        atomic_json(state_path, updated)
        for row in plans:
            verify_before_post(api, row)
            mentions = " ".join("@" + u for u in row["assignees"])
            body = (f"{marker(row['episode'])}\n{mentions} — Sprint 4 SLA exceeded.\n\n"
                    f"Task #{row['number']} has remained In progress for {row['active']['seconds'] / 3600:.2f} hours "
                    f"(SLA: 10 elapsed minutes). Entry: {row['active']['at']}; source: {row['time_provenance']}.\n\n"
                    "Please update the task or record its blocker. This reminder repeats no sooner than 24 hours "
                    "after the previous reminder and stops when the status changes.\n")
            result = api.request("POST", f"repos/{REPOSITORY}/issues/{row['number']}/comments", {"body": body})
            updated["tasks"][str(row["number"])]["notifications"].append(
                {"episode": row["episode"], "at": result["created_at"], "comment_id": result["id"]})
            atomic_json(state_path, updated)
    report = {"observed_at": iso(now), "repository": REPOSITORY, "project": PROJECT,
              "dry_run": dry_run, "tasks": rows, "metrics": summarize(rows),
              "notifications_planned": [r["number"] for r in plans],
              "notifications_posted": [] if dry_run else [r["number"] for r in plans],
              "limitations": ["First observations are lower bounds; unobserved transitions without API events cannot be reconstructed.",
                              "Stage totals cover known intervals only; initial prior-stage time is unknown.",
                              "Artifact retention and scheduler delays limit persistence and detection latency."]}
    return updated, report


def restore_state(api, path, initialize=False, allow_empty=False):
    candidates = []
    for page in range(1, MAX_PAGES + 1):
        batch = api.request("GET", f"repos/{REPOSITORY}/actions/artifacts?per_page=100&page={page}")
        candidates += [a for a in batch["artifacts"] if re.fullmatch(ARTIFACT + r"-\d+-\d+", a["name"])]
        if len(batch["artifacts"]) < 100:
            break
    else:
        raise MonitorError("Artifact pagination bound exceeded")
    for artifact in sorted(candidates, key=lambda a: a["id"], reverse=True):
        run = api.request("GET", f"repos/{REPOSITORY}/actions/runs/{artifact['workflow_run']['id']}")
        if (run["head_branch"] != "main" or run["event"] not in {"schedule", "workflow_dispatch"}
                or run["path"].split("@")[0] != ".github/workflows/sla-monitor.yml"
                or run["head_repository"]["full_name"] != REPOSITORY):
            continue
        if artifact["expired"]:
            raise MonitorError("Latest trusted state expired; manual recovery is required")
        raw = api.request("GET", f"repos/{REPOSITORY}/actions/artifacts/{artifact['id']}/zip", binary=True)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            info = archive.getinfo("state.json")
            if info.file_size > 2_000_000:
                raise MonitorError("State archive exceeds size bound")
            state = validate_state(json.loads(archive.read(info)))
        atomic_json(path, state)
        return {"restored_from_artifact": artifact["id"], "initialization": False}
    if not initialize:
        if allow_empty:
            return {"restored_from_artifact": None, "initialization": False, "state_unavailable": True}
        raise MonitorError("No trusted state: explicit manual initialization is required")
    atomic_json(path, empty_state())
    return {"restored_from_artifact": None, "initialization": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--notify", action="store_true")
    parser.add_argument("--use-gh", action="store_true", help="Read-only local GitHub CLI transport")
    parser.add_argument("--state", type=Path, default=Path("output/sla/state/state.json"))
    parser.add_argument("--report", type=Path, default=Path("output/sla/report/report.json"))
    parser.add_argument("--restore-state", action="store_true")
    parser.add_argument("--initialize", action="store_true")
    parser.add_argument("--allow-empty-state", action="store_true", help="Read-only first dry-run restore")
    args = parser.parse_args()
    try:
        if (args.notify or args.restore_state) and (os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
                                                   or os.environ.get("GITHUB_REF") != "refs/heads/main"
                                                   or os.environ.get("GITHUB_ACTIONS") != "true"):
            raise MonitorError("Notifications/state restore require trusted official main Actions execution")
        api = GitHub(args.use_gh)
        if args.restore_state:
            print(json.dumps(restore_state(api, args.state, args.initialize, args.allow_empty_state)))
            return 0
        state = validate_state(json.loads(args.state.read_text(encoding="utf-8"))) if args.state.exists() else empty_state()
        if args.notify and not args.state.exists():
            raise MonitorError("Notification mode requires a restored/explicitly initialized state")
        metadata, snapshots = collect(api)
        _, report = monitor(api, state, snapshots, datetime.now(timezone.utc), not args.notify, args.state)
        report["project_metadata"] = metadata
        report["prior_state_available"] = args.state.exists()
        atomic_json(args.report, report)
        markdown = ["# Sprint 4 task SLA", "", f"Observed: {report['observed_at']}",
                    f"Dry run: {report['dry_run']}", "", "| Task | Status | Hours in stage | Overdue | Timing source |",
                    "|---|---|---:|---|---|"]
        markdown += [f"| #{r['number']} | {r['status']} | {r['active']['seconds'] / 3600:.2f} | {r['overdue']} | {r['time_provenance']} |"
                     for r in report["tasks"]]
        markdown += ["", "```json", json.dumps(report["metrics"], indent=2), "```", ""]
        args.report.with_suffix(".md").write_text("\n".join(markdown), encoding="utf-8", newline="\n")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
                handle.write("\n".join(markdown))
        print(json.dumps({k: report[k] for k in ["observed_at", "dry_run", "notifications_planned", "notifications_posted"]}))
        return 0
    except (MonitorError, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        atomic_json(args.report, {"success": False, "error_type": type(error).__name__,
                                  "error": str(error) if isinstance(error, MonitorError) else "Invalid input/state or local I/O failure",
                                  "notifications_may_be_partial": bool(args.notify)})
        print("SLA monitor failed; inspect the sanitized report and preserve any state checkpoint", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
