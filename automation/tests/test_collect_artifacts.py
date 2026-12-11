#!/usr/bin/env python3
"""test_collect_artifacts.py — Unit tests for collect_artifacts.py"""

import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "automation" / "scripts"))


def _import_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "collect_artifacts", ROOT / "automation" / "scripts" / "collect_artifacts.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_phase_spec_found():
    ca = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        # Patch ROOT
        ca.ROOT = tmp_path
        specs_dir = tmp_path / "docs" / "specs"
        specs_dir.mkdir(parents=True)
        spec_file = specs_dir / "phase-01.md"
        spec_file.write_text("# Phase 1 Spec", encoding="utf-8")

        result = ca.collect_phase_spec("phase-01")
        assert result["status"] == "found", f"Expected found, got {result['status']}"
        assert "Phase 1 Spec" in result["content"]
        print("PASS: test_phase_spec_found")


def test_phase_spec_missing():
    ca = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        ca.ROOT = Path(tmp)
        # Redirect logging to avoid console noise
        import logging
        logging.disable(logging.CRITICAL)
        result = ca.collect_phase_spec("nonexistent-phase-99")
        logging.disable(logging.NOTSET)
        assert result["status"] == "not_found", f"Expected not_found, got {result['status']}"
        assert "searched" in result
        print("PASS: test_phase_spec_missing")


def test_missing_artifacts_not_raised():
    """Missing artifacts should return status=not_found, never raise."""
    ca = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        ca.ROOT = Path(tmp)
        ca.PHASE_STATUS_DIR = Path(tmp) / ".phase_status"
        ca.ZIP_DIR = Path(tmp) / "zip"
        import logging
        logging.disable(logging.CRITICAL)
        try:
            spec = ca.collect_phase_spec("missing-99")
            issues = ca.collect_known_issues("missing-99")
            pkg = ca.collect_chatgpt_package("missing-99")
            assert spec["status"] == "not_found"
            assert issues["status"] == "not_found"
            assert pkg["status"] == "not_found"
            print("PASS: test_missing_artifacts_not_raised")
        except Exception as exc:
            print(f"FAIL: test_missing_artifacts_not_raised — raised {exc}")
            sys.exit(1)
        finally:
            logging.disable(logging.NOTSET)


def test_changed_files_from_diff():
    ca = _import_module()
    diff = (
        "diff --git a/file1.py b/file1.py\n"
        "index 1..2 100644\n"
        "--- a/file1.py\n"
        "+++ b/file1.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n"
        "diff --git a/docs/arch.md b/docs/arch.md\n"
        "index 3..4 100644\n"
    )
    files = ca.collect_changed_files(diff)
    assert "file1.py" in files
    assert "docs/arch.md" in files
    print("PASS: test_changed_files_from_diff")


def test_arch_changes_detection():
    ca = _import_module()
    diff_with_arch = "diff --git a/docs/02_SYSTEM_ARCHITECTURE.md b/docs/02_SYSTEM_ARCHITECTURE.md\n+some change\n"
    result = ca.collect_arch_changes(diff_with_arch)
    assert result["touched"] is True
    result_no_arch = ca.collect_arch_changes("diff --git a/readme.md b/readme.md\n")
    assert result_no_arch["touched"] is False
    print("PASS: test_arch_changes_detection")


def test_known_issues_found():
    ca = _import_module()
    with tempfile.TemporaryDirectory() as tmp:
        ca.PHASE_STATUS_DIR = Path(tmp)
        issues_file = Path(tmp) / "phase-01_issues.md"
        issues_file.write_text("## Known Issue\nSomething is broken.", encoding="utf-8")
        result = ca.collect_known_issues("phase-01")
        assert result["status"] == "found"
        assert "broken" in result["content"]
        print("PASS: test_known_issues_found")


def main():
    failures = 0
    tests = [
        test_phase_spec_found,
        test_phase_spec_missing,
        test_missing_artifacts_not_raised,
        test_changed_files_from_diff,
        test_arch_changes_detection,
        test_known_issues_found,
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
