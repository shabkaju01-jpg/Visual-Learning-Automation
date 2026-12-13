"""
tests/phase1/test_pipeline_integration.py

Pipeline integration tests for Phase 1 image generation features.
Requires the builder running on port 8765.
Tests are skipped (not failed) when the builder is not reachable.
"""
from __future__ import annotations

import base64
import json
import struct
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

_WORKTREE = Path(__file__).resolve().parent.parent.parent
if str(_WORKTREE) not in sys.path:
    sys.path.insert(0, str(_WORKTREE))

BUILDER_URL = "http://127.0.0.1:8765"
_MIN_SIZE = 4096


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


def _make_png(size: int = _MIN_SIZE) -> bytes:
    magic = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 0)
    ihdr_len = struct.pack(">I", len(ihdr_data))
    ihdr_crc = b"\x00\x00\x00\x00"
    ihdr = ihdr_len + b"IHDR" + ihdr_data + ihdr_crc
    header = magic + ihdr
    if len(header) < size:
        header = header + b"\x00" * (size - len(header))
    return header


def _base64_png(size: int = _MIN_SIZE) -> str:
    return base64.b64encode(_make_png(size)).decode()


MINIMAL_CONTENT = {
    "title": "Integration Test",
    "subtitle": "Phase 1 pipeline test",
    "learning_objective": "Test the image generation pipeline.",
    "introduction": "This payload exercises the Phase 1 image pipeline.",
    "key_concepts": [
        {"title": "Concept A", "explanation": "Explanation A.", "example": "Example A."}
    ],
    "workflow_steps": [
        {"title": "Step 1", "description": "Execute step 1."}
    ],
    "real_world_example": "A pipeline integration test scenario.",
    "takeaways": ["The pipeline runs end to end."],
    "interview_questions": ["How does the pipeline work?"],
    "mermaid_diagram": "graph LR\n  A --> B",
    "illustration_prompts": ["A simple educational illustration."],
}


class TestPipelineIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not _is_builder_running():
            raise unittest.SkipTest(
                "Builder not running on port 8765 — start local_builder.py first"
            )

    # ------------------------------------------------------------------
    # image_provider: "none" — existing contract unchanged
    # ------------------------------------------------------------------

    def test_provider_none_no_metadata_file(self):
        """POST /build with image_provider 'none' → no image_generation_metadata.json."""
        payload = {
            "topic": "Provider None Test",
            "content": MINIMAL_CONTENT,
            "image_provider": "none",
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200, f"Expected 200, got {code}: {data}")
        folder = Path(data["folder"])
        meta = folder / "image_generation_metadata.json"
        self.assertFalse(meta.exists(), "image_generation_metadata.json must not exist for provider=none")

    def test_provider_none_existing_files_present(self):
        """provider=none build still produces all core artifacts."""
        payload = {
            "topic": "Provider None Core Files",
            "content": MINIMAL_CONTENT,
            "image_provider": "none",
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200)
        folder = Path(data["folder"])
        for name in ("learning_content.json", "explanations.md",
                     "architecture.mmd", "illustration_prompts.md",
                     "index.html", "build_manifest.json"):
            self.assertTrue((folder / name).exists(), f"{name} missing in provider=none build")

    # ------------------------------------------------------------------
    # image_provider: "manual" + valid base64 PNG
    # ------------------------------------------------------------------

    def test_manual_valid_png_produces_illustration_images(self):
        """POST /build with manual + valid base64 PNG → illustration_images in response."""
        payload = {
            "topic": "Manual Image Valid PNG",
            "content": MINIMAL_CONTENT,
            "image_provider": "manual",
            "manual_images": [_base64_png()],
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200, f"Expected 200, got {code}: {data}")
        # At least one image file should be reported
        self.assertTrue(
            any(f.startswith("illustration_") for f in data.get("files", [])),
            f"Expected illustration_* file in response files: {data.get('files')}",
        )

    def test_manual_valid_png_metadata_file_present(self):
        """Manual build → image_generation_metadata.json present in output folder."""
        payload = {
            "topic": "Manual Image Metadata",
            "content": MINIMAL_CONTENT,
            "image_provider": "manual",
            "manual_images": [_base64_png()],
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200)
        folder = Path(data["folder"])
        meta = folder / "image_generation_metadata.json"
        self.assertTrue(meta.exists(), "image_generation_metadata.json must exist after manual build")

    # ------------------------------------------------------------------
    # No image_provider + GEMINI_API_KEY unset
    # ------------------------------------------------------------------

    def test_no_provider_no_key_no_error(self):
        """POST /build with no image_provider and no GEMINI_API_KEY → no error."""
        payload = {
            "topic": "No Provider No Key",
            "content": MINIMAL_CONTENT,
            # no image_provider key
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200, f"Expected 200, got {code}: {data}")
        self.assertTrue(
            data.get("status", "").startswith("completed"),
            f"Expected status starting with 'completed', got: {data.get('status')}",
        )

    def test_no_provider_no_mode_or_none_mode(self):
        """When image_provider is absent, image_generation_mode is absent or 'none'."""
        payload = {
            "topic": "No Provider Mode Absent",
            "content": MINIMAL_CONTENT,
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200)
        # image_generation_mode either absent or skipped/none
        mode = data.get("image_generation_mode")
        self.assertIn(
            mode,
            (None, "none", "skipped"),
            f"Expected no image_generation_mode or 'none'/'skipped', got: {mode}",
        )

    def test_no_provider_existing_files_still_present(self):
        """No image_provider build must still produce all core files."""
        payload = {
            "topic": "No Provider Core Files",
            "content": MINIMAL_CONTENT,
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200)
        for name in ("learning_content.json", "explanations.md",
                     "architecture.mmd", "index.html", "build_manifest.json"):
            self.assertIn(name, data.get("files", []), f"{name} missing from files in response")

    # ------------------------------------------------------------------
    # image_provider: "manual" + invalid base64 → HTTP 400
    # ------------------------------------------------------------------

    def test_manual_invalid_base64_returns_400(self):
        """POST /build with manual + invalid base64 → HTTP 400 with structured error."""
        payload = {
            "topic": "Manual Invalid Base64",
            "content": MINIMAL_CONTENT,
            "image_provider": "manual",
            "manual_images": ["not-valid-base64!!!$$$"],
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for invalid base64, got {code}: {data}")
        self.assertEqual(data.get("status"), "error")

    def test_manual_empty_images_list_returns_400(self):
        """POST /build with manual + empty manual_images → HTTP 400."""
        payload = {
            "topic": "Manual Empty Images",
            "content": MINIMAL_CONTENT,
            "image_provider": "manual",
            "manual_images": [],
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 400, f"Expected HTTP 400 for empty manual_images, got {code}")
        self.assertEqual(data.get("status"), "error")

    # ------------------------------------------------------------------
    # image_generation_metadata.json schema after manual build
    # ------------------------------------------------------------------

    def test_metadata_json_schema(self):
        """image_generation_metadata.json has correct schema after manual build."""
        payload = {
            "topic": "Metadata Schema Test",
            "content": MINIMAL_CONTENT,
            "image_provider": "manual",
            "manual_images": [_base64_png()],
        }
        code, data = _post("/build", payload)
        self.assertEqual(code, 200)
        folder = Path(data["folder"])
        meta_path = folder / "image_generation_metadata.json"
        self.assertTrue(meta_path.exists())

        meta = json.loads(meta_path.read_text(encoding="utf-8"))

        # Required top-level keys
        for key in ("timestamp", "mode", "model", "images"):
            self.assertIn(key, meta, f"metadata missing key: {key}")

        self.assertIsInstance(meta["images"], list)
        self.assertGreater(len(meta["images"]), 0, "Expected at least one image entry")

        for img in meta["images"]:
            for key in ("index", "prompt", "filename", "status", "reason", "size_bytes"):
                self.assertIn(key, img, f"image entry missing key: {key}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
