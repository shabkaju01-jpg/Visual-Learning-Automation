#!/usr/bin/env python3
"""run_tests.py — Run the VLAS automation test suite and produce a JSON report.

Output: JSON to stdout (and automation/.artifacts/EXECUTION_ID/test_report.json when execution_id is known).
"""

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TESTS_DIR = ROOT / "automation" / "tests"


def discover_tests() -> list[Path]:
    if not TESTS_DIR.exists():
        return []
    return sorted(TESTS_DIR.glob("test_*.py"))


def run_test_file(test_path: Path) -> dict:
    start = datetime.now(timezone.utc)
    try:
        result = subprocess.run(
            [sys.executable, str(test_path)],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            timeout=120,
        )
        end = datetime.now(timezone.utc)
        passed = result.returncode == 0
        return {
            "file": test_path.name,
            "passed": passed,
            "returncode": result.returncode,
            "stdout": result.stdout[-3000:],
            "stderr": result.stderr[-1000:],
            "duration_s": (end - start).total_seconds(),
        }
    except subprocess.TimeoutExpired:
        return {"file": test_path.name, "passed": False, "returncode": -1, "stdout": "", "stderr": "TIMEOUT", "duration_s": 120.0}
    except Exception as exc:
        return {"file": test_path.name, "passed": False, "returncode": -1, "stdout": "", "stderr": str(exc), "duration_s": 0.0}


def main():
    test_files = discover_tests()
    if not test_files:
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "results": [],
            "summary": "No test files found",
        }
        print(json.dumps(report, indent=2))
        return

    results = []
    for tf in test_files:
        # Skip test_full_cycle to avoid recursion during artifact collection
        if "full_cycle" in tf.name:
            results.append({"file": tf.name, "passed": None, "returncode": 0, "stdout": "", "stderr": "", "duration_s": 0.0, "skipped": True})
            continue
        results.append(run_test_file(tf))

    total = len(results)
    skipped = sum(1 for r in results if r.get("skipped"))
    passed = sum(1 for r in results if r.get("passed") is True)
    failed = sum(1 for r in results if r.get("passed") is False and not r.get("skipped"))

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "results": results,
        "summary": f"{passed} passed, {failed} failed, {skipped} skipped out of {total} test files",
    }

    print(json.dumps(report, indent=2))

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
