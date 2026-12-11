#!/usr/bin/env python3
"""phase_complete.py — Signal that a development phase is ready for review.

Usage:
    python phase_complete.py --phase PHASE_ID --status ready_for_review [--notes "..."] [--dry-run]
"""

import argparse
import json
import sys
import uuid
import os
import logging
from datetime import datetime, timezone
from pathlib import Path

import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
PHASE_STATUS_DIR = AUTOMATION / ".phase_status"
LOGS_DIR = AUTOMATION / ".logs"
WEBHOOK_URL = "http://localhost:5678/webhook/vlas-review-trigger"

VALID_STATUSES = {
    "ready_for_review",
    "corrections_complete",
    "approved",
    "rejected",
}


def setup_logging():
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] phase_complete %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def append_audit(entry: dict):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    audit_path = LOGS_DIR / "audit.log"
    with open(audit_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def get_git_commit() -> str:
    import subprocess
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, cwd=str(ROOT), timeout=10
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return "unknown"


def load_existing_status(phase_id: str):
    PHASE_STATUS_DIR.mkdir(parents=True, exist_ok=True)
    status_file = PHASE_STATUS_DIR / f"{phase_id}.json"
    if status_file.exists():
        try:
            return json.loads(status_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return None


def write_status(data: dict):
    PHASE_STATUS_DIR.mkdir(parents=True, exist_ok=True)
    phase_id = data["phase_id"]
    status_file = PHASE_STATUS_DIR / f"{phase_id}.json"
    status_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def post_webhook(payload: dict, dry_run: bool) -> bool:
    if dry_run:
        logging.info("[DRY-RUN] Would POST to %s: %s", WEBHOOK_URL, json.dumps(payload))
        return True
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            logging.info("Webhook response: %s %s", resp.status, resp.read(200))
            return True
    except urllib.error.HTTPError as exc:
        logging.error("Webhook HTTP error: %s %s", exc.code, exc.reason)
    except urllib.error.URLError as exc:
        logging.error("Webhook URL error: %s", exc.reason)
    except Exception as exc:
        logging.error("Webhook error: %s", exc)
    return False


def main():
    parser = argparse.ArgumentParser(description="Signal phase completion for VLAS review automation.")
    parser.add_argument("--phase", required=True, help="Phase identifier, e.g. phase-01")
    parser.add_argument("--status", required=True, choices=list(VALID_STATUSES), help="Phase status")
    parser.add_argument("--notes", default="", help="Optional notes")
    parser.add_argument("--dry-run", action="store_true", help="Skip webhook POST, write files only")
    args = parser.parse_args()

    setup_logging()

    git_commit = get_git_commit()
    existing = load_existing_status(args.phase)

    # Idempotency: same phase + same commit + same status already pending → skip
    if existing and existing.get("git_commit") == git_commit and existing.get("status") == args.status:
        print(
            f"WARNING: Phase '{args.phase}' at commit {git_commit[:8]} is already "
            f"'{args.status}' (execution_id={existing.get('execution_id')}). "
            "No re-trigger needed."
        )
        logging.warning("Idempotency skip: phase=%s commit=%s status=%s", args.phase, git_commit[:8], args.status)
        return

    execution_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    status_data = {
        "phase_id": args.phase,
        "status": args.status,
        "timestamp": now,
        "notes": args.notes,
        "git_commit": git_commit,
        "execution_id": execution_id,
    }

    write_status(status_data)
    logging.info("Phase status written: phase=%s status=%s execution_id=%s", args.phase, args.status, execution_id)

    success = post_webhook(status_data, dry_run=args.dry_run)

    append_audit({
        "event": "phase_status_set",
        "phase_id": args.phase,
        "status": args.status,
        "execution_id": execution_id,
        "git_commit": git_commit,
        "timestamp": now,
        "webhook_sent": success,
        "dry_run": args.dry_run,
    })

    if success:
        print(f"Phase '{args.phase}' marked as '{args.status}'.")
        print(f"execution_id: {execution_id}")
    else:
        print(f"Phase status saved locally (execution_id={execution_id}) but webhook delivery failed.")
        print("Check automation/.logs/ for details. Re-trigger with the same command.")
        sys.exit(1)


if __name__ == "__main__":
    main()
