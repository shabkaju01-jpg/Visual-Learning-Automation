#!/usr/bin/env python3
"""revalidation.py — Re-run review for a phase after corrections are complete.

Triggered after: python phase_complete.py --phase X --status corrections_complete
"""

import argparse
import json
import logging
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
PHASE_STATUS_DIR = AUTOMATION / ".phase_status"
ARTIFACTS_DIR = AUTOMATION / ".artifacts"
LOGS_DIR = AUTOMATION / ".logs"
SCRIPTS_DIR = AUTOMATION / "scripts"
WEBHOOK_URL = "http://localhost:5678/webhook/vlas-review-trigger"


def setup_logging(phase_id: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s [%(levelname)s] revalidation phase={phase_id} %(message)s",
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


def load_review_history(phase_id: str) -> list:
    history_path = PHASE_STATUS_DIR / f"{phase_id}_review_history.json"
    if history_path.exists():
        try:
            return json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def save_review_history(phase_id: str, history: list):
    PHASE_STATUS_DIR.mkdir(parents=True, exist_ok=True)
    history_path = PHASE_STATUS_DIR / f"{phase_id}_review_history.json"
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def run_script(script_name: str, extra_args: list[str]) -> tuple[int, str]:
    script_path = SCRIPTS_DIR / script_name
    cmd = [sys.executable, str(script_path)] + extra_args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=300)
        output = result.stdout + result.stderr
        return result.returncode, output
    except subprocess.TimeoutExpired:
        return 1, f"Script {script_name} timed out"
    except Exception as exc:
        return 1, str(exc)


def trigger_webhook(payload: dict, dry_run: bool) -> bool:
    if dry_run:
        logging.info("[DRY-RUN] Would POST webhook: %s", json.dumps(payload))
        return True
    import urllib.request
    import urllib.error
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(WEBHOOK_URL, data=body,
                                  headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            logging.info("Webhook response: %s", resp.status)
            return True
    except Exception as exc:
        logging.error("Webhook error: %s", exc)
        return False


def main():
    parser = argparse.ArgumentParser(description="Re-validate a phase after corrections.")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging(args.phase)

    history = load_review_history(args.phase)
    review_round = len(history) + 1
    execution_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    logging.info("Starting revalidation round=%d execution_id=%s", review_round, execution_id)

    # Collect artifacts
    collect_args = ["--phase", args.phase, "--execution-id", execution_id]
    if args.dry_run:
        collect_args.append("--dry-run")
    rc, output = run_script("collect_artifacts.py", collect_args)
    logging.info("collect_artifacts rc=%d", rc)
    if rc != 0:
        logging.error("Artifact collection failed:\n%s", output)

    # Run review client
    review_args = ["--execution-id", execution_id, "--phase", args.phase]
    if args.dry_run:
        review_args.append("--dry-run")
    rc, output = run_script("review_client.py", review_args)
    logging.info("review_client rc=%d", rc)
    if rc != 0:
        logging.error("Review client failed:\n%s", output)

    # Run review engine
    engine_args = ["--execution-id", execution_id, "--phase", args.phase]
    rc, decision_output = run_script("review_engine.py", engine_args)
    logging.info("review_engine rc=%d", rc)

    # Load decision
    decision_path = ARTIFACTS_DIR / execution_id / "decision.json"
    decision_data = {}
    if decision_path.exists():
        decision_data = json.loads(decision_path.read_text(encoding="utf-8"))

    # Append to history (never delete previous rounds)
    history_entry = {
        "round": review_round,
        "execution_id": execution_id,
        "timestamp": now,
        "decision": decision_data.get("decision", "UNKNOWN"),
        "blocker_count": decision_data.get("blocker_count", -1),
        "flags": decision_data.get("flags", []),
    }
    history.append(history_entry)
    save_review_history(args.phase, history)

    # Trigger webhook with updated status
    webhook_payload = {
        "phase_id": args.phase,
        "execution_id": execution_id,
        "status": "revalidation_complete",
        "review_round": review_round,
        "decision": decision_data.get("decision", "UNKNOWN"),
        "timestamp": now,
    }
    trigger_webhook(webhook_payload, dry_run=args.dry_run)

    append_audit({
        "event": "revalidation_complete",
        "phase_id": args.phase,
        "execution_id": execution_id,
        "review_round": review_round,
        "decision": decision_data.get("decision", "UNKNOWN"),
        "timestamp": now,
    })

    print(f"Revalidation round {review_round} complete.")
    print(f"execution_id: {execution_id}")
    print(f"Decision: {decision_data.get('decision', 'UNKNOWN')}")
    print(json.dumps(history_entry, indent=2))


if __name__ == "__main__":
    main()
