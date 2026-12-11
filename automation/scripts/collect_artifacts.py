#!/usr/bin/env python3
"""collect_artifacts.py — Gather review artifacts for a given phase and execution.

Usage:
    python collect_artifacts.py --phase PHASE_ID --execution-id UUID [--dry-run]
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
ARTIFACTS_DIR = AUTOMATION / ".artifacts"
LOGS_DIR = AUTOMATION / ".logs"
PHASE_STATUS_DIR = AUTOMATION / ".phase_status"
ZIP_DIR = ROOT / "zip"
SCRIPTS_DIR = AUTOMATION / "scripts"


def setup_logging(execution_id: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s [%(levelname)s] collect_artifacts exec={execution_id} %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )


def append_audit(entry: dict):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOGS_DIR / "audit.log", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def _safe_read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None


def collect_phase_spec(phase_id: str) -> dict:
    candidates = [
        ROOT / "docs" / "specs" / f"{phase_id}.md",
        ROOT / ".kiro" / "specs" / phase_id / "spec.md",
        ROOT / ".kiro" / "specs" / f"{phase_id}.md",
    ]
    for c in candidates:
        if c.exists():
            logging.info("Phase spec found: %s", c)
            return {"status": "found", "path": str(c), "content": _safe_read(c)}
    logging.warning("Phase spec not found for phase_id=%s", phase_id)
    return {"status": "not_found", "searched": [str(c) for c in candidates]}


def collect_git_diff() -> dict:
    def run(*cmd):
        try:
            r = subprocess.run(list(cmd), capture_output=True, text=True, cwd=str(ROOT), timeout=30)
            if r.returncode == 0:
                return r.stdout
        except Exception:
            pass
        return None

    diff = run("git", "diff", "main...HEAD")
    method = "main...HEAD"
    if not diff:
        diff = run("git", "diff", "HEAD~1", "HEAD")
        method = "HEAD~1..HEAD"
    if diff is None:
        diff = ""
        method = "none"
        logging.warning("Could not obtain git diff")
    return {"status": "found" if diff else "empty", "method": method, "diff": diff}


def collect_changed_files(diff_text: str) -> list[str]:
    files = []
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split(" b/", 1)
            if len(parts) == 2:
                files.append(parts[1])
    return files


def collect_test_report() -> dict:
    run_tests = SCRIPTS_DIR / "run_tests.py"
    if not run_tests.exists():
        logging.warning("run_tests.py not found at %s", run_tests)
        return {"status": "not_found", "output": ""}
    try:
        r = subprocess.run(
            [sys.executable, str(run_tests)],
            capture_output=True, text=True, cwd=str(ROOT), timeout=120
        )
        return {
            "status": "completed",
            "returncode": r.returncode,
            "output": r.stdout + r.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "output": "Test run timed out after 120 seconds"}
    except Exception as exc:
        logging.error("Test run failed: %s", exc)
        return {"status": "error", "output": str(exc)}


def collect_arch_changes(diff_text: str) -> dict:
    arch_file = "docs/02_SYSTEM_ARCHITECTURE.md"
    touched = arch_file in diff_text
    return {"status": "found" if touched else "not_touched", "file": arch_file, "touched": touched}


def collect_known_issues(phase_id: str) -> dict:
    issues_file = PHASE_STATUS_DIR / f"{phase_id}_issues.md"
    if issues_file.exists():
        return {"status": "found", "path": str(issues_file), "content": _safe_read(issues_file)}
    return {"status": "not_found", "path": str(issues_file)}


def collect_chatgpt_package(phase_id: str) -> dict:
    if not ZIP_DIR.exists():
        return {"status": "not_found", "reason": "zip/ directory does not exist"}
    zips = sorted(ZIP_DIR.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    phase_zips = [z for z in zips if phase_id.lower() in z.name.lower()]
    target = phase_zips[0] if phase_zips else (zips[0] if zips else None)
    if target:
        return {"status": "found", "path": str(target), "filename": target.name}
    return {"status": "not_found", "reason": "No zip files found"}


def main():
    parser = argparse.ArgumentParser(description="Collect review artifacts for a phase.")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--execution-id", required=True, dest="execution_id")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging(args.execution_id)

    # Idempotency: if manifest already exists, skip
    exec_dir = ARTIFACTS_DIR / args.execution_id
    manifest_path = exec_dir / "manifest.json"
    if manifest_path.exists():
        logging.info("Idempotency skip: artifacts already collected for execution_id=%s", args.execution_id)
        print(f"SKIP: Artifacts already collected for execution_id={args.execution_id}")
        print(manifest_path.read_text(encoding="utf-8"))
        return

    exec_dir.mkdir(parents=True, exist_ok=True)

    spec = collect_phase_spec(args.phase)
    diff_result = collect_git_diff()
    diff_text = diff_result.get("diff", "")
    changed_files = collect_changed_files(diff_text)
    test_report = collect_test_report()
    arch_changes = collect_arch_changes(diff_text)
    known_issues = collect_known_issues(args.phase)
    chatgpt_pkg = collect_chatgpt_package(args.phase)

    # Write individual artifact files
    if spec.get("content"):
        (exec_dir / "phase_spec.md").write_text(spec["content"], encoding="utf-8")
    if diff_text:
        (exec_dir / "git_diff.patch").write_text(diff_text, encoding="utf-8")
    (exec_dir / "changed_files.json").write_text(json.dumps(changed_files, indent=2), encoding="utf-8")
    (exec_dir / "test_report.json").write_text(json.dumps(test_report, indent=2), encoding="utf-8")
    (exec_dir / "arch_changes.json").write_text(json.dumps(arch_changes, indent=2), encoding="utf-8")
    if known_issues.get("content"):
        (exec_dir / "known_issues.md").write_text(known_issues["content"], encoding="utf-8")

    manifest = {
        "execution_id": args.execution_id,
        "phase_id": args.phase,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "artifacts": {
            "phase_spec": spec,
            "git_diff": {k: v for k, v in diff_result.items() if k != "diff"},
            "changed_files": {"status": "found", "count": len(changed_files), "files": changed_files},
            "test_report": test_report,
            "arch_changes": arch_changes,
            "known_issues": known_issues,
            "chatgpt_package": chatgpt_pkg,
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    append_audit({
        "event": "artifacts_collected",
        "execution_id": args.execution_id,
        "phase_id": args.phase,
        "timestamp": manifest["collected_at"],
        "artifact_statuses": {k: v.get("status") for k, v in manifest["artifacts"].items()},
    })

    logging.info("Artifact collection complete for execution_id=%s", args.execution_id)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
