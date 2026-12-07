"""Fail on every lint diagnostic; classify inherited debt without waiving it."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = Path(__file__).with_name("lint-inventory.json")


def fingerprint(path, rule, message, line):
    source = path.read_text(encoding="utf-8").splitlines()
    snippet = source[line - 1].strip() if 0 < line <= len(source) else ""
    digest = hashlib.sha256((message + "\n" + snippet).encode()).hexdigest()[:20]
    return f"{path.relative_to(ROOT).as_posix()}|{rule}|{digest}"


def diagnostics(scope):
    if scope == "backend":
        command = [sys.executable, "-m", "ruff", "check", "backend", "etl", "tools", "scripts",
                   "--config", "backend/pyproject.toml", "--output-format=json"]
        cwd = ROOT
    else:
        command = ["node", "node_modules/eslint/bin/eslint.js", ".", "--format=json"]
        cwd = ROOT / "frontend"
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr or result.stdout or "Linter did not execute")
    values = json.loads(result.stdout)
    findings = []
    if scope == "backend":
        for item in values:
            rule = item["code"]
            critical = rule.startswith(("E9", "F63", "F7", "F82"))
            findings.append((fingerprint(Path(item["filename"]), rule, item["message"], item["location"]["row"]), critical))
    else:
        for file in values:
            for item in file["messages"]:
                rule = item["ruleId"] or "parse-error"
                critical = bool(item.get("fatal")) or rule in {"no-undef", "react-hooks/rules-of-hooks"}
                findings.append((fingerprint(Path(file["filePath"]), rule, item["message"], item.get("line", 0)), critical))
    return findings


def evaluate(findings, inventory):
    current = Counter(key for key, _ in findings)
    new = current - Counter(inventory)
    critical = {key for key, fatal in findings if fatal}
    return new, critical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=["backend", "frontend"])
    parser.add_argument("--write-inventory", action="store_true", help="Refresh diagnostic inventory only; does not approve lint")
    args = parser.parse_args()
    findings = diagnostics(args.scope)
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8")) if INVENTORY.exists() else {}
    if args.write_inventory:
        if any(fatal for _, fatal in findings):
            raise SystemExit("Critical diagnostics must be resolved, not inventoried as style debt")
        inventory[args.scope] = dict(sorted(Counter(key for key, _ in findings).items()))
        INVENTORY.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    new, critical = evaluate(findings, inventory.get(args.scope, {}))
    for key in sorted(set(new) | critical):
        print(key)
    debt = len(findings) - sum(new.values())
    print(f"{args.scope}: {len(findings)} diagnostics; inherited debt: {debt}; new: {sum(new.values())}; critical: {len(critical)}")
    if debt:
        print(f"::warning title=Inherited lint debt::{args.scope}: {debt} existing diagnostics remain; see scripts/ci/lint-inventory.json")
    if findings:
        print(f"::error title=Strict lint gate failed::{args.scope}: all {len(findings)} diagnostics must be resolved, including inherited debt")
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
