#!/usr/bin/env python3
"""
Regression tests for the VLAS local builder service.
Fix 7: Verifies /health and /build endpoint contracts with a live server on port 8765.

Run:
    python test_regression.py
Or:
    python -m unittest test_regression -v

The builder must be running on port 8765 before executing these tests.
Tests are skipped (not failed) if the builder is not reachable.
"""
import json
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

BUILDER_URL = "http://127.0.0.1:8765"
ROOT = Path(__file__).resolve().parent

MINIMAL_PAYLOAD = {
    "topic": "Regression Test Topic",
    "level": "Beginner",
    "content": {
        "title": "Regression Test",
        "subtitle": "Automated test payload",
        "learning_objective": "Verify the builder endpoint contract.",
        "introduction": "This payload is used by the regression test suite.",
        "key_concepts": [
            {"title": "Concept A", "explanation": "Explanation of A.", "example": "Example A."}
        ],
        "workflow_steps": [
            {"title": "Step 1", "description": "Do step 1."}
        ],
        "real_world_example": "A real-world scenario for the test.",
        "takeaways": ["Takeaway one"],
        "interview_questions": ["What is regression testing?"],
        "mermaid_diagram": "graph LR\n  A --> B",
        "illustration_prompts": ["A simple illustration prompt."],
    },
}


def _is_builder_running():
    """Return True if the builder is reachable at port 8765."""
    try:
        with urllib.request.urlopen(BUILDER_URL + "/health", timeout=3):
            return True
    except Exception:
        return False


def _post(path, payload=None, raw_body=None):
    """POST to the builder, return (status_code, response_dict)."""
    body = raw_body if raw_body is not None else json.dumps(payload).encode("utf-8")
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


class TestHealthEndpoint(unittest.TestCase):
    """Fix 7 — /health regression tests."""

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest("Builder not running on port 8765 — start local_builder.py first")

    def test_health_returns_200(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200, "/health must return HTTP 200")

    def test_health_response_fields(self):
        req = urllib.request.Request(BUILDER_URL + "/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data.get("status"), "ok", "health.status must be 'ok'")
        self.assertEqual(data.get("service"), "vlas-builder", "health.service must be 'vlas-builder'")
        self.assertIn("output", data, "health response must include 'output'")


class TestBuildEndpoint(unittest.TestCase):
    """Fix 7 — /build regression tests."""

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest("Builder not running on port 8765 — start local_builder.py first")

    # --- Happy path ---

    def test_valid_minimal_payload_returns_200(self):
        code, data = _post("/build", MINIMAL_PAYLOAD)
        self.assertEqual(code, 200, f"Expected HTTP 200, got {code}. Response: {data}")

    def test_valid_payload_status_starts_with_completed(self):
        code, data = _post("/build", MINIMAL_PAYLOAD)
        self.assertEqual(code, 200)
        status = data.get("status", "")
        self.assertTrue(
            status.startswith("completed"),
            f"status must start with 'completed', got '{status}'"
        )

    def test_valid_payload_response_has_required_keys(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        for key in ("status", "execution_id", "folder", "files", "rendered", "warnings",
                    "rendering_mode", "missing_artifacts", "dependency_hints"):
            self.assertIn(key, data, f"Response must include key '{key}'")

    def test_output_folder_exists_after_build(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        folder = Path(data.get("folder", ""))
        self.assertTrue(folder.is_dir(), f"Output folder must exist: {folder}")

    def test_build_manifest_exists_after_build(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        folder = Path(data.get("folder", ""))
        manifest = folder / "build_manifest.json"
        self.assertTrue(manifest.exists(), "build_manifest.json must exist in output folder")
        content = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertIn("execution_id", content)
        self.assertIn("rendering_mode", content)
        self.assertIn("artifacts", content)

    def test_execution_id_in_response(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        exec_id = data.get("execution_id", "")
        self.assertTrue(len(exec_id) > 0, "execution_id must be non-empty")

    # --- Unique output directories ---

    def test_output_folder_name_pattern(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        name = Path(data.get("folder", "")).name
        self.assertRegex(
            name,
            r"^[a-z0-9-]+-\d{8}-\d{6}-[0-9a-f]{6}$",
            f"Output folder name must be <slug>-<YYYYMMDD-HHMMSS>-<hex6>, got '{name}'",
        )

    def test_two_rapid_builds_produce_different_folders(self):
        _, data1 = _post("/build", MINIMAL_PAYLOAD)
        time.sleep(0.05)  # minimal gap to ensure different timestamps/hex suffixes
        _, data2 = _post("/build", MINIMAL_PAYLOAD)
        folder1 = data1.get("folder", "")
        folder2 = data2.get("folder", "")
        self.assertNotEqual(folder1, folder2, "Two builds must produce different output folder names")

    # --- Validation error cases (Fix 3) ---

    def test_missing_topic_returns_400(self):
        payload = {k: v for k, v in MINIMAL_PAYLOAD.items() if k != "topic"}
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_empty_topic_returns_400(self):
        payload = {**MINIMAL_PAYLOAD, "topic": ""}
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for empty topic, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_whitespace_topic_returns_400(self):
        payload = {**MINIMAL_PAYLOAD, "topic": "   "}
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for whitespace-only topic, got {code}")
        self.assertEqual(data.get("status"), "error")


    def test_key_concepts_as_string_returns_400(self):
        import copy
        payload = copy.deepcopy(MINIMAL_PAYLOAD)
        payload["content"]["key_concepts"] = "not a list"
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 when key_concepts is a string, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_empty_content_title_returns_400(self):
        import copy
        payload = copy.deepcopy(MINIMAL_PAYLOAD)
        payload["content"]["title"] = ""
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for empty content.title, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_whitespace_content_title_returns_400(self):
        import copy
        payload = copy.deepcopy(MINIMAL_PAYLOAD)
        payload["content"]["title"] = " \n\t "
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for whitespace-only content.title, got {code}")
        self.assertEqual(data.get("status"), "error")


    def test_validation_error_has_details_field(self):
        import copy
        payload = copy.deepcopy(MINIMAL_PAYLOAD)
        payload["content"]["title"] = ""
        _, data = _post("/build", payload)
        self.assertIn("details", data, "Validation error response must include 'details'")
        self.assertIsInstance(data["details"], list)
        self.assertGreater(len(data["details"]), 0)

    def test_missing_content_object_returns_400(self):
        payload = {"topic": "Test topic"}  # no content key
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for missing content, got {code}")
        self.assertEqual(data.get("status"), "error")

    # --- Rendering mode (Fix 2) ---

    def test_rendering_mode_present_in_response(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        mode = data.get("rendering_mode", "")
        self.assertIn(mode, ("full", "degraded", "source_only"),
                      f"rendering_mode must be full|degraded|source_only, got '{mode}'")

    def test_degraded_or_source_only_has_completed_with_warnings_status(self):
        _, data = _post("/build", MINIMAL_PAYLOAD)
        mode = data.get("rendering_mode", "full")
        status = data.get("status", "")
        if mode in ("degraded", "source_only"):
            self.assertEqual(
                status, "completed_with_warnings",
                f"status must be 'completed_with_warnings' when rendering_mode is '{mode}', got '{status}'"
            )


class TestBuildWithoutServer(unittest.TestCase):
    """Unit-level tests that call build() directly without a running server.
    These always run regardless of whether the server is up.
    """

    def _make_payload(self, overrides=None):
        import copy
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        if overrides:
            p.update(overrides)
        return p

    def test_validate_missing_topic(self):
        import sys
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        errors = validate_request({"content": MINIMAL_PAYLOAD["content"]})
        fields = [e["field"] for e in errors]
        self.assertIn("topic", fields)

    def test_validate_key_concepts_string(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["content"]["key_concepts"] = "not a list"
        errors = validate_request(p)
        fields = [e["field"] for e in errors]
        self.assertIn("content.key_concepts", fields)

    def test_validate_empty_title(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["content"]["title"] = ""
        errors = validate_request(p)
        fields = [e["field"] for e in errors]
        self.assertIn("content.title", fields)

    def test_validate_valid_payload_no_errors(self):
        import sys
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        errors = validate_request(MINIMAL_PAYLOAD)
        self.assertEqual(errors, [], f"Valid payload must produce no errors, got: {errors}")

    def test_validate_topic_too_long(self):
        import sys
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = {**MINIMAL_PAYLOAD, "topic": "x" * 201}
        errors = validate_request(p)
        self.assertTrue(any(e["field"] == "topic" for e in errors),
                        "Must reject topic > 200 chars")

    def test_validate_too_many_key_concepts(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["content"]["key_concepts"] = [
            {"title": f"C{i}", "explanation": "E", "example": "X"}
            for i in range(11)
        ]
        errors = validate_request(p)
        self.assertTrue(any(e["field"] == "content.key_concepts" for e in errors),
                        "Must reject key_concepts with > 10 items")

    def test_validate_whitespace_topic_rejected(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["topic"] = "   "
        errors = validate_request(p)
        self.assertTrue(any(e["field"] == "topic" for e in errors),
                        "Must reject a whitespace-only topic")

    def test_validate_whitespace_title_rejected(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["content"]["title"] = "  "
        errors = validate_request(p)
        self.assertTrue(any(e["field"] == "content.title" for e in errors),
                        "Must reject a whitespace-only content.title")

    def test_validate_whitespace_nested_member_rejected(self):
        import sys, copy
        sys.path.insert(0, str(ROOT))
        from local_builder import validate_request
        p = copy.deepcopy(MINIMAL_PAYLOAD)
        p["content"]["key_concepts"][0]["title"] = " "
        p["content"]["takeaways"][0] = "\t"
        errors = validate_request(p)
        fields = [e["field"] for e in errors]
        self.assertIn("content.key_concepts[0].title", fields,
                      "Must reject a whitespace-only nested concept title")
        self.assertIn("content.takeaways[0]", fields,
                      "Must reject a whitespace-only takeaway item")


class TestReviewEndpoints(unittest.TestCase):
    """Fix 7 — /review/collect and /review/analyze contract smoke tests (dry-run)."""

    PHASE_ID = "phase0-endpoint-smoke"

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest("Builder not running on port 8765 — start local_builder.py first")

    def test_review_collect_requires_phase_and_execution_ids(self):
        code, data = _post("/review/collect", {"phase_id": "", "execution_id": ""})
        self.assertEqual(code, 400, f"Expected HTTP 400 for missing ids, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_review_analyze_requires_phase_and_execution_ids(self):
        code, data = _post("/review/analyze", {"phase_id": "", "execution_id": ""})
        self.assertEqual(code, 400, f"Expected HTTP 400 for missing ids, got {code}")
        self.assertEqual(data.get("status"), "error")

    def test_review_collect_returns_manifest_json(self):
        """Pre-seed the artifacts manifest so collect hits its idempotent skip path."""
        import uuid
        exec_id = str(uuid.uuid4())
        exec_dir = ROOT / "automation" / ".artifacts" / exec_id
        exec_dir.mkdir(parents=True, exist_ok=True)
        (exec_dir / "manifest.json").write_text(json.dumps({
            "execution_id": exec_id,
            "phase_id": self.PHASE_ID,
            "collected_at": "2026-12-12T00:00:00+00:00",
            "artifacts": {},
        }), encoding="utf-8")
        code, data = _post("/review/collect", {"phase_id": self.PHASE_ID, "execution_id": exec_id})
        self.assertEqual(code, 200, f"Expected HTTP 200 from /review/collect, got {code}. Response: {data}")
        self.assertEqual(data.get("execution_id"), exec_id,
                         "collect must return the collected manifest JSON with execution_id")
        self.assertIn("artifacts", data, "collect response must carry the manifest artifacts map")

    def test_review_analyze_returns_decision_json(self):
        import uuid
        exec_id = str(uuid.uuid4())
        code, data = _post("/review/analyze", {"phase_id": self.PHASE_ID, "execution_id": exec_id})
        self.assertEqual(code, 200, f"Expected HTTP 200 from /review/analyze, got {code}. Response: {data}")
        self.assertIn("decision", data, "analyze must return the review decision object")
        self.assertIn(data.get("decision"), ("APPROVED", "CHANGES_REQUIRED"),
                      f"decision must be APPROVED or CHANGES_REQUIRED, got {data.get('decision')}")
        self.assertIn("execution_id", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
