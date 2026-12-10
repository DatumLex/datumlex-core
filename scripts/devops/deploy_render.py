"""Validate CI provenance and optionally publish its exact SHA to Render."""

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY = "DatumLex/datumlex-core"
REQUIRED_JOBS = {
    "Commit Build",
    "Secondary Build (PostgreSQL and frontend)",
    "Secondary Build (Windows)",
    "Test 1 - Reference idempotency",
    "Test 3 - NLP evidence integrity",
}
SERVICES = {
    "backend": "srv-dbed9d0473hc73cuknh0",
    "frontend": "srv-dbed5jrrjlhs73fall7g",
}
REPORT_PATH = Path(__file__).resolve().parents[2] / "output" / "cd" / "deployment.json"


def api(base, path, token, body=None):
    url = None
    if base == "https://api.github.com":
        prefix = f"/repos/{REPOSITORY}"
        if body is None and path == prefix + "/git/ref/heads/main":
            url = (
                "https://api.github.com/repos/DatumLex/datumlex-core/git/ref/heads/main"
            )
        match = re.fullmatch(re.escape(prefix) + r"/actions/runs/([1-9][0-9]*)", path)
        if body is None and match:
            url = f"https://api.github.com/repos/DatumLex/datumlex-core/actions/runs/{int(match[1])}"
        match = re.fullmatch(
            re.escape(prefix)
            + r"/actions/runs/([1-9][0-9]*)/attempts/([1-9][0-9]*)/jobs\?per_page=100&page=([1-9][0-9]*)",
            path,
        )
        if body is None and match:
            url = (
                f"https://api.github.com/repos/DatumLex/datumlex-core/actions/runs/{int(match[1])}"
                f"/attempts/{int(match[2])}/jobs?per_page=100&page={int(match[3])}"
            )
    elif base == "https://api.render.com/v1":
        for service in SERVICES.values():
            prefix = "/services/" + service
            for suffix in ("", "/deploys", "/deploys?limit=20"):
                if path == prefix + suffix and (body is None or suffix == "/deploys"):
                    url = "https://api.render.com/v1/services/" + service + suffix
            match = re.fullmatch(re.escape(prefix) + r"/deploys/(dep-[a-z0-9]+)", path)
            if body is None and match:
                identifier = urllib.parse.quote(match[1], safe="")
                url = (
                    "https://api.render.com/v1/services/"
                    + service
                    + "/deploys/"
                    + identifier
                )
    if url is None:
        raise ValueError("API host or route does not match the deployment allowlist")
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        data=None if body is None else json.dumps(body).encode(),
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except (urllib.error.URLError, ValueError):
        raise RuntimeError(
            "Remote API request failed; inspect provider logs without exposing credentials"
        ) from None


def validate_ci(run, jobs, main_sha):
    if (
        run.get("repository", {}).get("full_name") != REPOSITORY
        or run.get("head_repository", {}).get("full_name") != REPOSITORY
        or run.get("event") != "push"
        or run.get("head_branch") != "main"
        or run.get("path") != ".github/workflows/testes.yml"
        or run.get("status") != "completed"
        or run.get("conclusion") != "success"
        or run.get("head_sha") != main_sha
        or not re.fullmatch(r"[0-9a-f]{40}", main_sha)
    ):
        raise ValueError(
            "Deployment requires successful official push-to-main CI for the current exact SHA"
        )
    for name in REQUIRED_JOBS:
        matching = [job for job in jobs if job.get("name") == name]
        if len(matching) != 1 or matching[0].get("conclusion") != "success":
            raise ValueError(
                "Every mandatory CI stage must succeed without skipped or duplicate jobs"
            )
    return main_sha


def validate_readiness(readiness, sha, now=None):
    now = now or datetime.now(timezone.utc)
    expires = datetime.fromisoformat(
        readiness.get("expires_at", "").replace("Z", "+00:00")
    )
    if readiness.get("sha") != sha or expires.tzinfo is None or expires <= now:
        raise ValueError(
            "Readiness approval must be unexpired and bound to the validated SHA"
        )
    for key in (
        "restore_test_evidence",
        "migration_review_evidence",
        "external_trigger_control_evidence",
        "approved_by",
    ):
        if not isinstance(readiness.get(key), str) or not readiness[key].strip():
            raise ValueError(
                "Reviewed recovery, migration and trigger-control evidence is required"
            )


def wait_for_live(service, deploy_id, sha, render, timeout=900, sleep=time.sleep):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        deployment = render(f"/services/{service}/deploys/{deploy_id}")
        if deployment.get("commit", {}).get("id") != sha:
            raise ValueError(
                "Render reported a different commit from the CI-approved SHA"
            )
        status = deployment.get("status")
        if status == "live":
            return deployment
        if status in {
            "build_failed",
            "update_failed",
            "pre_deploy_failed",
            "canceled",
            "deactivated",
        }:
            raise ValueError("Render deployment did not become live")
        sleep(10)
    raise TimeoutError("Render deployment exceeded the bounded wait period")


def smoke(url, expected_json=False):
    # Never forward API credentials to application endpoints or redirects.
    with urllib.request.urlopen(url, timeout=30) as response:
        if response.status != 200:
            raise ValueError("Smoke test returned a non-success status")
        body = response.read(1048576)
    if expected_json:
        data = json.loads(body)
        if data.get("status") != "ok" or data.get("database") != "postgresql":
            raise ValueError("API health must confirm PostgreSQL readiness")
    elif b"<html" not in body.lower() and b"<!doctype html" not in body.lower():
        raise ValueError("Frontend smoke test did not return an HTML document")


def publish(sha, render, evidence, check_current):
    for name, service in SERVICES.items():
        config = render(f"/services/{service}")
        if (
            config.get("autoDeploy") != "no"
            or config.get("branch") != "main"
            or config.get("repo") != f"https://github.com/{REPOSITORY}"
            or config.get("rootDir") != name
        ):
            raise ValueError(
                "Render service identity or automatic deployment policy is unexpected"
            )
    smoke("https://datumlex-demo-api.onrender.com/api/health/", expected_json=True)
    evidence["preflight"] = {"database": "postgresql", "existing_api_health": "passed"}
    for name, service in SERVICES.items():
        check_current()
        previous = render(f"/services/{service}/deploys?limit=20")
        live = [
            item["deploy"]
            for item in previous
            if item.get("deploy", {}).get("status") == "live"
        ]
        evidence[name] = {
            "previous_sha": live[0].get("commit", {}).get("id") if live else None
        }
        if evidence[name]["previous_sha"] == sha:
            evidence[name]["publication"] = "already_live"
            evidence[name]["verified_sha"] = sha
            smoke(
                "https://datumlex-demo-api.onrender.com/api/health/"
                if name == "backend"
                else "https://datumlex-demo-web.onrender.com",
                expected_json=name == "backend",
            )
            continue
        started = time.monotonic()
        deployment = render(
            f"/services/{service}/deploys",
            {"commitId": sha, "clearCache": "do_not_clear"},
        )
        evidence[name]["deploy_id"] = deployment["id"]
        try:
            wait_for_live(service, deployment["id"], sha, render)
        finally:
            evidence[name]["duration_seconds"] = round(time.monotonic() - started, 3)
        evidence[name]["verified_sha"] = sha
        smoke(
            "https://datumlex-demo-api.onrender.com/api/health/"
            if name == "backend"
            else "https://datumlex-demo-web.onrender.com",
            expected_json=name == "backend",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument(
        "--execute", action="store_true", help="Explicitly authorize provider mutation"
    )
    args = parser.parse_args()
    started = time.monotonic()
    evidence = {
        "ci_run_id": args.run_id,
        "mode": "execute" if args.execute else "dry-run",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "status": "BLOCKED",
    }
    try:
        token = os.environ["GH_TOKEN"]

        def github(path):
            return api("https://api.github.com", f"/repos/{REPOSITORY}" + path, token)

        run = github(f"/actions/runs/{args.run_id}")
        jobs, page = [], 1
        while True:
            batch = github(
                f"/actions/runs/{args.run_id}/attempts/{run['run_attempt']}/jobs?per_page=100&page={page}"
            )["jobs"]
            jobs.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        sha = validate_ci(run, jobs, github("/git/ref/heads/main")["object"]["sha"])
        evidence["sha"] = sha
        validate_readiness(json.loads(os.environ.get("CD_READINESS_JSON", "{}")), sha)
        if args.execute:
            if os.environ.get("CD_ENABLED") != "true":
                raise ValueError("CD_ENABLED must explicitly authorize execution")
            render_token = os.environ["RENDER_API_KEY"]

            def render(path, body=None):
                return api("https://api.render.com/v1", path, render_token, body)

            def check_current():
                if github("/git/ref/heads/main")["object"]["sha"] != sha:
                    raise ValueError(
                        "Main advanced after validation; refusing an obsolete deployment"
                    )

            publish(sha, render, evidence, check_current)
        evidence["status"] = "SUCCESS" if args.execute else "READY_DRY_RUN"
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as error:
        evidence["failure_type"] = type(error).__name__
        evidence["recovery"] = (
            "Stop publication. Review migration compatibility before any code rollback or database recovery."
        )
    finally:
        evidence["duration_seconds"] = round(time.monotonic() - started, 3)
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(evidence["status"])
    return 0 if evidence["status"] in {"SUCCESS", "READY_DRY_RUN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
