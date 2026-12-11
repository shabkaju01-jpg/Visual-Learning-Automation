#!/usr/bin/env python3
"""test_review_engine.py — Unit tests for review_engine.py decision logic."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "automation" / "scripts"))


def _import_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "review_engine", ROOT / "automation" / "scripts" / "review_engine.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_approved():
    re_mod = _import_module()
    review = {
        "decision": "APPROVED",
        "findings": [
            {"severity": "LOW", "category": "Style"},
            {"severity": "INFO", "category": "Documentation"},
        ],
    }
    result = re_mod.apply_decision(review, arch_touched=False)
    assert result["final_decision"] == "APPROVED", f"Expected APPROVED, got {result['final_decision']}"
    assert result["blocker_count"] == 0
    assert "ARCH_REVIEW_REQUIRED" not in result["flags"]
    print("PASS: test_approved")


def test_changes_required_critical():
    re_mod = _import_module()
    review = {
        "decision": "APPROVED",  # AI says approved but there's a CRITICAL — engine must override
        "findings": [
            {"severity": "CRITICAL", "category": "Security"},
            {"severity": "LOW", "category": "Style"},
        ],
    }
    result = re_mod.apply_decision(review, arch_touched=False)
    assert result["final_decision"] == "CHANGES_REQUIRED", f"CRITICAL should force CHANGES_REQUIRED"
    assert "CRITICAL_FINDINGS_OVERRIDE" in result["flags"]
    assert result["blocker_count"] == 1
    print("PASS: test_changes_required_critical")


def test_changes_required_high_conservative():
    re_mod = _import_module()
    review = {
        "decision": "APPROVED",  # AI says approved but there's HIGH — conservative override
        "findings": [
            {"severity": "HIGH", "category": "Logic"},
        ],
    }
    result = re_mod.apply_decision(review, arch_touched=False)
    assert result["final_decision"] == "CHANGES_REQUIRED", "HIGH + AI APPROVED should → CHANGES_REQUIRED"
    assert "HIGH_FINDINGS_CONSERVATIVE_OVERRIDE" in result["flags"]
    assert result["blocker_count"] == 1
    print("PASS: test_changes_required_high_conservative")


def test_changes_required_ai_says_so():
    re_mod = _import_module()
    review = {
        "decision": "CHANGES_REQUIRED",
        "findings": [
            {"severity": "MEDIUM", "category": "Testing"},
        ],
    }
    result = re_mod.apply_decision(review, arch_touched=False)
    assert result["final_decision"] == "CHANGES_REQUIRED"
    assert result["blocker_count"] == 0  # MEDIUM is not a blocker
    print("PASS: test_changes_required_ai_says_so")


def test_arch_review_required_flag():
    re_mod = _import_module()
    review = {
        "decision": "APPROVED",
        "findings": [],
    }
    result = re_mod.apply_decision(review, arch_touched=True)
    assert result["final_decision"] == "APPROVED"  # arch flag doesn't change decision
    assert "ARCH_REVIEW_REQUIRED" in result["flags"]
    print("PASS: test_arch_review_required_flag")


def test_arch_flag_on_changes_required():
    re_mod = _import_module()
    review = {
        "decision": "CHANGES_REQUIRED",
        "findings": [{"severity": "HIGH", "category": "Logic"}],
    }
    result = re_mod.apply_decision(review, arch_touched=True)
    assert result["final_decision"] == "CHANGES_REQUIRED"
    assert "ARCH_REVIEW_REQUIRED" in result["flags"]
    print("PASS: test_arch_flag_on_changes_required")


def test_no_findings_approved():
    re_mod = _import_module()
    review = {"decision": "APPROVED", "findings": []}
    result = re_mod.apply_decision(review, arch_touched=False)
    assert result["final_decision"] == "APPROVED"
    assert result["blocker_count"] == 0
    print("PASS: test_no_findings_approved")


def main():
    failures = 0
    tests = [
        test_approved,
        test_changes_required_critical,
        test_changes_required_high_conservative,
        test_changes_required_ai_says_so,
        test_arch_review_required_flag,
        test_arch_flag_on_changes_required,
        test_no_findings_approved,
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
