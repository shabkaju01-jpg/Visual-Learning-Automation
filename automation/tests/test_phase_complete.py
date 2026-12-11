#!/usr/bin/env python3
"""test_phase_complete.py — Unit tests for phase_complete.py"""

import json
import os
import shutil
import sys
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "automation" / "scripts"))


def _import_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "phase_complete", ROOT / "automation" / "scripts" / "phase_complete.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_file_writing():
    pc = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        pc.PHASE_STATUS_DIR = Path(tmp) / ".phase_status"
        pc.LOGS_DIR = Path(tmp) / ".logs"
        data = {
            "phase_id": "test-phase-01",
            "status": "ready_for_review",
            "timestamp": "2025-01-01T00:00:00Z",
            "notes": "test",
            "git_commit": "abc123",
            "execution_id": str(uuid.uuid4()),
        }
        pc.write_status(data)
        result_file = pc.PHASE_STATUS_DIR / "test-phase-01.json"
        assert result_file.exists(), "Status file not created"
        loaded = json.loads(result_file.read_text(encoding="utf-8"))
        assert loaded["phase_id"] == "test-phase-01"
        assert loaded["status"] == "ready_for_review"
        print("PASS: test_file_writing")


def test_idempotency():
    pc = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        pc.PHASE_STATUS_DIR = Path(tmp) / ".phase_status"
        pc.LOGS_DIR = Path(tmp) / ".logs"
        commit = "deadbeef"
        data = {
            "phase_id": "test-phase-idempotent",
            "status": "ready_for_review",
            "timestamp": "2025-01-01T00:00:00Z",
            "notes": "",
            "git_commit": commit,
            "execution_id": str(uuid.uuid4()),
        }
        pc.write_status(data)
        existing = pc.load_existing_status("test-phase-idempotent")
        assert existing is not None
        # Simulate same commit + same status → should trigger idempotency
        should_skip = (
            existing.get("git_commit") == commit
            and existing.get("status") == "ready_for_review"
        )
        assert should_skip, "Idempotency check failed — should skip re-trigger"
        print("PASS: test_idempotency")


def test_dry_run_webhook():
    pc = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        pc.PHASE_STATUS_DIR = Path(tmp) / ".phase_status"
        pc.LOGS_DIR = Path(tmp) / ".logs"
        import logging
        logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()], force=True)
        # Dry-run should return True without making HTTP call
        result = pc.post_webhook({"phase_id": "x", "status": "ready_for_review"}, dry_run=True)
        assert result is True, "Dry-run webhook should return True"
        print("PASS: test_dry_run_webhook")


def test_get_git_commit_fallback():
    pc = _import_module()
    # Should not raise even in edge environments
    commit = pc.get_git_commit()
    assert isinstance(commit, str), "get_git_commit should return a string"
    print("PASS: test_get_git_commit_fallback")


def main():
    failures = 0
    tests = [test_file_writing, test_idempotency, test_dry_run_webhook, test_get_git_commit_fallback]
    for t in tests:
        try:
            t()
        except Exception as exc:
            print(f"FAIL: {t.__name__} — {exc}")
            failures += 1
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
