#!/usr/bin/env python3
"""test_github_client.py — Unit tests for github_client.py dry-run mode."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "automation" / "scripts"))


def _import_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "github_client", ROOT / "automation" / "scripts" / "github_client.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dry_run_no_token():
    """When GITHUB_TOKEN is unset, all operations return dry_run=True with a clear message."""
    env_backup = os.environ.pop("GITHUB_TOKEN", None)
    try:
        gc = _import_module()
        result = gc.create_pr("phase-01", "feature/test", "Test PR", "Test body")
        assert result.get("dry_run") is True, f"Expected dry_run=True, got {result}"
        assert "GITHUB_TOKEN" in result.get("message", ""), "Message should mention GITHUB_TOKEN"
        print("PASS: test_dry_run_no_token")
    finally:
        if env_backup is not None:
            os.environ["GITHUB_TOKEN"] = env_backup


def test_create_pr_dry_run():
    env_backup = os.environ.pop("GITHUB_TOKEN", None)
    try:
        gc = _import_module()
        result = gc.create_pr("phase-02", "feature/phase-02", "Phase 2 PR", "## Changes\n...")
        assert result.get("dry_run") is True
        assert result.get("operation") == "create_pr"
        assert result.get("phase_id") == "phase-02"
        print("PASS: test_create_pr_dry_run")
    finally:
        if env_backup is not None:
            os.environ["GITHUB_TOKEN"] = env_backup


def test_add_comment_dry_run():
    env_backup = os.environ.pop("GITHUB_TOKEN", None)
    try:
        gc = _import_module()
        result = gc.add_review_comment(42, "Review finding: missing tests.")
        assert result.get("dry_run") is True
        assert result.get("operation") == "add_review_comment"
        assert result.get("pr_number") == 42
        print("PASS: test_add_comment_dry_run")
    finally:
        if env_backup is not None:
            os.environ["GITHUB_TOKEN"] = env_backup


def test_get_pr_status_dry_run():
    env_backup = os.environ.pop("GITHUB_TOKEN", None)
    try:
        gc = _import_module()
        result = gc.get_pr_status(99)
        assert result.get("dry_run") is True
        assert result.get("pr_number") == 99
        print("PASS: test_get_pr_status_dry_run")
    finally:
        if env_backup is not None:
            os.environ["GITHUB_TOKEN"] = env_backup


def main():
    failures = 0
    tests = [
        test_dry_run_no_token,
        test_create_pr_dry_run,
        test_add_comment_dry_run,
        test_get_pr_status_dry_run,
    ]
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
