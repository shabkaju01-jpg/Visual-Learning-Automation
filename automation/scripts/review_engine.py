#!/usr/bin/env python3
"""review_engine.py — Apply decision rules to a parsed AI review and produce a final decision.

Usage:
    python review_engine.py --execution-id UUID --phase PHASE_ID
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
ARTIFACTS_DIR = AUTOMATION / ".artifacts"
PHASE_STATUS_DIR = AUTOMATION / ".phase_status"
LOGS_DIR = AUTOMATION / ".logs"


def setup_logging(execution_id: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s [%(levelname)s] review_engine exec={execution_id} %(message)s",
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


def count_severity(findings: list, severity: str) -> int:
    return sum(1 for f in findings if f.get("severity", "").upper() == severity.upper())


def apply_decision(review_data: dict, arch_touched: bool) -> dict:
    findings = review_data.get("findings", [])
    ai_decision = review_data.get("decision", "CHANGES_REQUIRED").upper()

    critical_count = count_severity(findings, "CRITICAL")
    high_count = count_severity(findings, "HIGH")
    medium_count = count_severity(findings, "MEDIUM")
    warning_count = count_severity(findings, "MEDIUM") + count_severity(findings, "LOW") + count_severity(findings, "INFO")

    flags = []

    # Rule: any CRITICAL → override to CHANGES_REQUIRED
    if critical_count > 0:
        final_decision = "CHANGES_REQUIRED"
        flags.append("CRITICAL_FINDINGS_OVERRIDE")
    # Rule: HIGH + AI approved → conservative override
    elif high_count > 0 and ai_decision == "APPROVED":
        final_decision = "CHANGES_REQUIRED"
        flags.append("HIGH_FINDINGS_CONSERVATIVE_OVERRIDE")
    # Rule: AI says CHANGES_REQUIRED
    elif ai_decision == "CHANGES_REQUIRED":
        final_decision = "CHANGES_REQUIRED"
    else:
        final_decision = "APPROVED"

    # Architecture flag regardless of decision
    if arch_touched:
        flags.append("ARCH_REVIEW_REQUIRED")

    blocker_count = critical_count + high_count
    return {
        "final_decision": final_decision,
        "ai_decision": ai_decision,
        "critical_count": critical_count,
        "high_count": high_count,
        "medium_count": medium_count,
        "warning_count": warning_count,
        "blocker_count": blocker_count,
        "flags": flags,
    }


def write_correction_task(phase_id: str, execution_id: str, findings: list, decision_meta: dict):
    PHASE_STATUS_DIR.mkdir(parents=True, exist_ok=True)
    task_path = PHASE_STATUS_DIR / f"{phase_id}_correction_task.md"

    lines = [
        f"# Correction Task: {phase_id}",
        f"",
        f"**Execution ID:** {execution_id}",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        f"**Decision:** CHANGES_REQUIRED",
        f"**Blockers:** {decision_meta['blocker_count']} (CRITICAL: {decision_meta['critical_count']}, HIGH: {decision_meta['high_count']})",
        f"",
        f"## Findings by Severity",
        f"",
    ]

    for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"):
        severity_findings = [f for f in findings if f.get("severity", "").upper() == severity]
        if not severity_findings:
            continue
        lines.append(f"### {severity}")
        for idx, finding in enumerate(severity_findings, 1):
            file_ref = finding.get("file") or "N/A"
            line_ref = finding.get("line") or "N/A"
            lines += [
                f"",
                f"**{idx}. {finding.get('category', 'General')}** — `{file_ref}:{line_ref}`",
                f"",
                f"**Problem:** {finding.get('description', '')}",
                f"",
                f"**Suggestion:** {finding.get('suggestion', '')}",
                f"",
            ]

    task_path.write_text("\n".join(lines), encoding="utf-8")
    return str(task_path)


def write_approved(phase_id: str, execution_id: str, decision_output: dict):
    PHASE_STATUS_DIR.mkdir(parents=True, exist_ok=True)
    approved_path = PHASE_STATUS_DIR / f"{phase_id}_approved.json"
    approved_path.write_text(
        json.dumps({
            "phase_id": phase_id,
            "execution_id": execution_id,
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "decision": decision_output,
        }, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    return str(approved_path)


def main():
    parser = argparse.ArgumentParser(description="Apply review decision rules for a phase execution.")
    parser.add_argument("--execution-id", required=True, dest="execution_id")
    parser.add_argument("--phase", required=True)
    args = parser.parse_args()

    setup_logging(args.execution_id)

    exec_dir = ARTIFACTS_DIR / args.execution_id

    # Load review result
    review_path = exec_dir / "review_result.json"
    if not review_path.exists():
        logging.error("review_result.json not found for execution_id=%s", args.execution_id)
        sys.exit(1)
    review_data = json.loads(review_path.read_text(encoding="utf-8"))

    # Load arch_changes
    arch_path = exec_dir / "arch_changes.json"
    arch_touched = False
    if arch_path.exists():
        arch_data = json.loads(arch_path.read_text(encoding="utf-8"))
        arch_touched = arch_data.get("touched", False)

    # Idempotency
    decision_path = exec_dir / "decision.json"
    if decision_path.exists():
        logging.info("Idempotency skip: decision already exists for execution_id=%s", args.execution_id)
        print(decision_path.read_text(encoding="utf-8"))
        return

    findings = review_data.get("findings", [])
    decision_meta = apply_decision(review_data, arch_touched)
    final_decision = decision_meta["final_decision"]

    now = datetime.now(timezone.utc).isoformat()
    output = {
        "execution_id": args.execution_id,
        "phase_id": args.phase,
        "decision": final_decision,
        "ai_decision": decision_meta["ai_decision"],
        "findings_summary": {
            "critical": decision_meta["critical_count"],
            "high": decision_meta["high_count"],
            "medium": decision_meta["medium_count"],
            "warning": decision_meta["warning_count"],
            "total": len(findings),
        },
        "blocker_count": decision_meta["blocker_count"],
        "flags": decision_meta["flags"],
        "timestamp": now,
    }

    decision_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

    extra_files = []
    if final_decision == "CHANGES_REQUIRED":
        task_path = write_correction_task(args.phase, args.execution_id, findings, decision_meta)
        extra_files.append(task_path)
        logging.info("Correction task written: %s", task_path)
    else:
        approved_path = write_approved(args.phase, args.execution_id, output)
        extra_files.append(approved_path)
        logging.info("Approved record written: %s", approved_path)

    append_audit({
        "event": "review_decision",
        "execution_id": args.execution_id,
        "phase_id": args.phase,
        "decision": final_decision,
        "blocker_count": decision_meta["blocker_count"],
        "flags": decision_meta["flags"],
        "timestamp": now,
    })

    logging.info("Decision: %s (blockers=%d flags=%s)", final_decision, decision_meta["blocker_count"], decision_meta["flags"])
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
