"""
tests/phase1/test_regression_phase1.py

Phase 1 regression tests — verifies that all existing endpoint contracts still
hold after the Phase 1 image generation integration.

Requires the builder running on port 8765.
Tests are skipped (not failed) when the builder is not reachable.
"""
from __future__ import annotations

import json
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

BUILDER_URL = "http://127.0.0.1:8765"

MINIMAL_PAYLOAD = {
    "topic": "Phase 1 Regression Test",
    "level": "Intermediate",
    "content": {
        "title": "Phase 1 Regression",
        "subtitle": "Automated regression for Phase 1",
        "learning_objective": "Verify existing contracts after Phase 1 integration.",
        "introduction": "This payload is used by the Phase 1 regression suite.",
        "key_concepts": [
            {"title": "Concept A", "explanation": "Explanation A.", "example": "Example A."}
        ],
        "workflow_steps": [
            {"title": "Step 1", "description": "Execute step 1."}
        ],
        "real_world_example": "An automated regression scenario.",
        "takeaways": ["All existing contracts remain intact."],
        "interview_questions": ["What is regression testing?"],
        "mermaid_diagram": "graph LR\n  A --> B",
        "illustration_prompts": ["A simple regression illustration."],
    },
}


def _is_builder_running() -> bool:
    try:
        with urllib.request.urlopen(BUILDER_URL + "/health", timeout=3):
            return True
    except Exception:
        return False


def _post(path: str, payload: dict) -> tuple[int, dict]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BUILDER_URL + path,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        return ex.code, json.loads(ex.read().decode("utf-8"))


class TestHealthContractRegression(unittest.TestCase):
    """All existing /health contract assertions still pass."""

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest("Builder not running on port 8765 — start local_builder.py first")

    def test_health_returns_200(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)

    def test_health_response_status_ok(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data.get("status"), "ok")

    def test_health_response_service_field(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data.get("service"), "vlas-builder")

    def test_health_response_output_field_present(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertIn("output", data)


class TestBuildContractRegression(unittest.TestCase):
    """POST /build valid payload → all existing response fields present."""

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest("Builder not running on port 8765 — start local_builder.py first")

    def test_valid_payload_returns_200(self):
        code, data = _post("/build", MINIMAL_PAYLOAD)
        self.assertEqual(code, 200, f"Expected HTTP 200, got {code}: {data}")

    def test_valid_payload_all_existing_fields_present(self):
        """All pre-Phase-1 response keys are still present after Phase 1 integration."""
        _, data = _post("/build", MINIMAL_PAYLOAD)
        for key in (
            "status", "execution_id", "folder", "files",
            "rendered", "warnings", "rendering_mode",
            "missing_artifacts", "dependency_hints",
        ):
            self.assertIn(key, data, f"Response must still include key '{key}'")

    def test_rendering_mode_present_and_valid(self):
        """rendering_mode is present and one of the allowed values."""
        _, data = _post("/build", MINIMAL_PAYLOAD)
        mode = data.get("rendering_mode", "")
        self.assertIn(
            mode,
            ("full", "degraded", "source_only"),
            f"rendering_mode must be full|degraded|source_only, got '{mode}'",
        )

    def test_build_manifest_present_in_output_folder(self):
        """build_manifest.json is present in output folder after build."""
        _, data = _post("/build", MINIMAL_PAYLOAD)
        folder = Path(data["folder"])
        manifest_path = folder / "build_manifest.json"
        self.assertTrue(manifest_path.exists(), "build_manifest.json must exist")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertIn("execution_id", manifest)
        self.assertIn("rendering_mode", manifest)
        self.assertIn("artifacts", manifest)

    def test_execution_id_in_response(self):
        """execution_id is present and non-empty in the build response."""
        _, data = _post("/build", MINIMAL_PAYLOAD)
        exec_id = data.get("execution_id", "")
        self.assertTrue(len(exec_id) > 0, "execution_id must be non-empty")

    def test_two_rapid_builds_produce_different_folders(self):
        """Two rapid builds produce different output folders."""
        _, data1 = _post("/build", MINIMAL_PAYLOAD)
        time.sleep(0.05)
        _, data2 = _post("/build", MINIMAL_PAYLOAD)
        self.assertNotEqual(
            data1.get("folder"), data2.get("folder"),
            "Two builds must produce different output folders",
        )

    def test_source_artifacts_in_files(self):
        """Core source artifacts are reported in the files list."""
        _, data = _post("/build", MINIMAL_PAYLOAD)
        files = data.get("files", [])
        for name in (
            "learning_content.json", "explanations.md",
            "architecture.mmd", "illustration_prompts.md",
            "index.html", "build_manifest.json",
        ):
            self.assertIn(name, files, f"'{name}' must be in response files")

    def test_status_starts_with_completed(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        status = data.get("status", "")
        self.assertTrue(
            status.startswith("completed"),
            f"status must start with 'completed', got '{status}'",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
