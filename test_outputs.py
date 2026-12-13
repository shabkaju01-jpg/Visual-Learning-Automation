#!/usr/bin/env python3
"""Automated validation tests for Visual Learning Automation Studio MVP outputs."""
import os
import sys
import json
import struct
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SYS_PATH_ADDED = False

EXPECTED_FILES = [
    "learning_content.json",
    "architecture.mmd",
    "explanations.md",
    "illustration_prompts.md",
    "index.html",
    "architecture.svg",
    "infographic.png",
    "infographic.pdf",
]

MERMAID_KEYWORDS = [
    "graph", "flowchart", "sequenceDiagram", "classDiagram",
    "stateDiagram", "erDiagram", "gantt", "pie", "gitGraph",
]

SOURCE_ARTIFACTS = [
    "learning_content.json",
    "architecture.mmd",
    "explanations.md",
    "illustration_prompts.md",
    "index.html",
    "build_manifest.json",
]

FRESH_BUILD_PAYLOAD = {
    "topic": "Fresh Build Artifact Coverage",
    "level": "Intermediate",
    "content": {
        "title": "Fresh Build Coverage",
        "subtitle": "Six artifact types end-to-end",
        "learning_objective": "Verify every artifact type produced by a single build.",
        "introduction": "This payload exercises the full builder path for test evidence.",
        "key_concepts": [
            {"title": "Concept A", "explanation": "Explanation of A.", "example": "Example A."},
            {"title": "Concept B", "explanation": "Explanation of B.", "example": "Example B."},
        ],
        "workflow_steps": [
            {"title": "Step 1", "description": "Collect content."},
            {"title": "Step 2", "description": "Render artifacts."},
        ],
        "real_world_example": "A studio generating learning infographics on a laptop.",
        "takeaways": ["Validation precedes generation.", "Manifests track every artifact."],
        "interview_questions": ["What does a build manifest record?"],
        "mermaid_diagram": "flowchart LR\n  A[Content] --> B{Mermaid}\n  B --> C[SVG]\n  B --> D[HTML]\n  D --> E[PNG/PDF]",
        "illustration_prompts": ["A clean diagram of the build pipeline.", "An infographic cover image."],
    },
}

FRESH_BUILD_RESULT = None


def _find_output_folder():
    out = ROOT / "output"
    if not out.is_dir():
        return None
    # Prefer the most recent folder containing all 8 expected files; fall back
    # to the most recent folder containing at least the 5 baseline files.
    full_set = set(EXPECTED_FILES)
    baseline = {"learning_content.json", "architecture.mmd", "explanations.md",
                "illustration_prompts.md", "index.html"}

    full_entries = []
    baseline_entries = []
    for e in os.scandir(out):
        if not e.is_dir():
            continue
        present = {f.name for f in os.scandir(e.path) if f.is_file()}
        if full_set.issubset(present):
            full_entries.append(e)
        elif baseline.issubset(present):
            baseline_entries.append(e)

    candidates = full_entries if full_entries else baseline_entries
    if not candidates:
        return None
    return Path(max(candidates, key=lambda e: e.stat().st_mtime).path)


OUTPUT_FOLDER = _find_output_folder()


def _add_root_to_path():
    global SYS_PATH_ADDED
    if not SYS_PATH_ADDED:
        sys.path.insert(0, str(ROOT))
        SYS_PATH_ADDED = True


class TestBuildArtifactsAndManifest(unittest.TestCase):
    """Perform a fresh build in-process and validate every artifact type plus the manifest.

    Class name sorts before TestOutputFiles, so the folder produced here is also the
    most recent output folder when TestOutputFiles scans the output directory.
    """

    @classmethod
    def setUpClass(cls):
        global FRESH_BUILD_RESULT
        _add_root_to_path()
        import local_builder as lb
        FRESH_BUILD_RESULT = lb.build(FRESH_BUILD_PAYLOAD)

    def _folder(self):
        return Path(FRESH_BUILD_RESULT["folder"])

    def _manifest(self):
        return json.loads((self._folder() / "build_manifest.json").read_text(encoding="utf-8"))

    def test_source_artifacts_exist_nonempty(self):
        folder = self._folder()
        for name in SOURCE_ARTIFACTS:
            p = folder / name
            self.assertTrue(p.exists(), f"{name} missing from {folder}")
            self.assertGreater(p.stat().st_size, 0, f"{name} is empty")

    def test_json_artifact_is_valid_json(self):
        data = json.loads((self._folder() / "learning_content.json").read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        self.assertEqual(data["topic"], FRESH_BUILD_PAYLOAD["topic"])

    def test_mermaid_source_artifact(self):
        content = (self._folder() / "architecture.mmd").read_text(encoding="utf-8")
        found = any(kw in content for kw in MERMAID_KEYWORDS)
        self.assertTrue(found, f"architecture.mmd lacks a Mermaid diagram type: {content[:120]}")

    def test_html_artifact(self):
        content = (self._folder() / "index.html").read_text(encoding="utf-8")
        self.assertIn("<!doctype html", content.lower())
        self.assertIn(FRESH_BUILD_PAYLOAD["content"]["title"], content)

    def test_build_manifest_fields(self):
        manifest = self._manifest()
        self.assertEqual(manifest["execution_id"], FRESH_BUILD_RESULT["execution_id"])
        self.assertEqual(manifest["topic"], FRESH_BUILD_PAYLOAD["topic"])
        datetime.fromisoformat(manifest["timestamp"])  # must be ISO 8601
        self.assertIn(manifest["rendering_mode"], ("full", "degraded", "source_only"))
        self.assertEqual(manifest["rendering_mode"], FRESH_BUILD_RESULT["rendering_mode"])
        self.assertIn("artifacts", manifest)
        self.assertIn("warnings", manifest)
        self.assertIn("errors", manifest)
        for name in SOURCE_ARTIFACTS:
            self.assertIn(name, manifest["artifacts"], f"manifest lacks entry for {name}")
        for name, entry in manifest["artifacts"].items():
            self.assertIn("status", entry, f"manifest entry {name} lacks status")
            self.assertIn("size_bytes", entry, f"manifest entry {name} lacks size_bytes")
            self.assertIn("error", entry, f"manifest entry {name} lacks error")
        for name in SOURCE_ARTIFACTS:
            self.assertEqual(manifest["artifacts"][name]["status"], "ok",
                             f"manifest status for {name} must be ok")

    def test_manifest_listed_in_response_files(self):
        self.assertIn("build_manifest.json", FRESH_BUILD_RESULT["files"])
        self.assertEqual(self._manifest()["artifacts"]["build_manifest.json"]["status"], "ok")

    def test_rendered_artifacts_match_rendering_mode(self):
        result = FRESH_BUILD_RESULT
        folder = self._folder()
        rendered = ["architecture.svg", "infographic.png", "infographic.pdf"]
        if result["rendering_mode"] == "full":
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["missing_artifacts"], [])
            manifest = self._manifest()
            for name in rendered:
                p = folder / name
                self.assertTrue(p.exists(), f"{name} missing in full mode")
                self.assertGreater(p.stat().st_size, 0, f"{name} empty in full mode")
                self.assertEqual(manifest["artifacts"][name]["status"], "ok")
            self.assertEqual(manifest["errors"], [],
                             "full-mode manifest must record no errors")
        else:
            self.assertEqual(result["status"], "completed_with_warnings",
                             "degraded/source_only builds must report completed_with_warnings")
            self.assertTrue(len(result["missing_artifacts"]) > 0,
                            "missing_artifacts must list absent rendered files")
            self.assertTrue(set(result["missing_artifacts"]).issubset(set(rendered)))
            for name in result["missing_artifacts"]:
                self.assertFalse((folder / name).exists(),
                                 f"{name} listed missing but exists on disk")
            self.assertTrue(len(result["dependency_hints"]) > 0,
                            "dependency_hints must explain installs for missing artifacts")
            for name in result["missing_artifacts"]:
                self.assertEqual(self._manifest()["artifacts"][name]["status"], "failed")

    def test_svg_artifact_valid_when_present(self):
        p = self._folder() / "architecture.svg"
        if not p.exists():
            self.skipTest("architecture.svg not rendered in this environment")
        content = p.read_text(encoding="utf-8")
        self.assertIn("<svg", content)
        ET.fromstring(content)

    def test_png_artifact_magic_when_present(self):
        p = self._folder() / "infographic.png"
        if not p.exists():
            self.skipTest("infographic.png not rendered in this environment")
        data = p.read_bytes()
        self.assertEqual(data[:4], b"\x89PNG")

    def test_pdf_artifact_header_when_present(self):
        p = self._folder() / "infographic.pdf"
        if not p.exists():
            self.skipTest("infographic.pdf not rendered in this environment")
        self.assertEqual(p.read_bytes()[:4], b"%PDF")

    def test_output_folder_name_has_hex_suffix(self):
        name = self._folder().name
        self.assertRegex(name, r"-[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$",
                         f"folder name must end with timestamp and 6-char hex suffix: {name}")


class TestOutputFiles(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Resolve the output folder lazily so folders produced by the fresh
        # build performed earlier in this same test run are visible here.
        global OUTPUT_FOLDER
        OUTPUT_FOLDER = _find_output_folder()

    def _require_folder(self):
        if OUTPUT_FOLDER is None:
            self.skipTest("No output folder found — run the pipeline first")

    def test_all_eight_files_exist(self):
        self._require_folder()
        manifest_path = OUTPUT_FOLDER / "build_manifest.json"
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                mode = manifest.get("rendering_mode", "full")
                if mode in ("degraded", "source_only"):
                    self.skipTest(
                        f"rendering_mode is '{mode}' — rendered artifacts are not expected in this environment"
                    )
            except (json.JSONDecodeError, KeyError):
                pass
        missing = [f for f in EXPECTED_FILES if not (OUTPUT_FOLDER / f).exists()]
        self.assertEqual(missing, [], f"Missing files: {missing}")

    def test_all_files_nonempty(self):
        self._require_folder()
        empty = [f for f in EXPECTED_FILES if (OUTPUT_FOLDER / f).exists() and (OUTPUT_FOLDER / f).stat().st_size == 0]
        self.assertEqual(empty, [], f"Empty files: {empty}")

    def test_json_valid(self):
        self._require_folder()
        p = OUTPUT_FOLDER / "learning_content.json"
        if not p.exists():
            self.skipTest("learning_content.json not found")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
        except json.JSONDecodeError as e:
            self.fail(f"learning_content.json is not valid JSON: {e}")

    def test_mermaid_valid(self):
        self._require_folder()
        p = OUTPUT_FOLDER / "architecture.mmd"
        if not p.exists():
            self.skipTest("architecture.mmd not found")
        content = p.read_text(encoding="utf-8")
        found = any(kw in content for kw in MERMAID_KEYWORDS)
        self.assertTrue(found, f"architecture.mmd does not contain any known Mermaid diagram type. Content starts: {content[:200]}")

    def test_svg_valid(self):
        self._require_folder()
        p = OUTPUT_FOLDER / "architecture.svg"
        if not p.exists():
            self.skipTest("architecture.svg not found")
        content = p.read_text(encoding="utf-8")
        self.assertIn("<svg", content, "architecture.svg does not contain <svg tag")
        try:
            ET.fromstring(content)
        except ET.ParseError as e:
            self.fail(f"architecture.svg is not valid XML: {e}")

    def test_png_dimensions(self):
        self._require_folder()
        p = OUTPUT_FOLDER / "infographic.png"
        if not p.exists():
            self.skipTest("infographic.png not found")
        data = p.read_bytes()
        # Check PNG magic bytes
        self.assertTrue(data[:4] == b"\x89PNG", "infographic.png does not start with PNG magic bytes")
        # Read IHDR chunk dimensions (width at offset 16, height at offset 20, 4 bytes each)
        width = struct.unpack(">I", data[16:20])[0]
        height = struct.unpack(">I", data[20:24])[0]
        self.assertGreater(width, 0, "PNG width is 0")
        self.assertGreater(height, 0, "PNG height is 0")

    def test_pdf_valid(self):
        self._require_folder()
        p = OUTPUT_FOLDER / "infographic.pdf"
        if not p.exists():
            self.skipTest("infographic.pdf not found")
        header = p.read_bytes()[:4]
        self.assertEqual(header, b"%PDF", f"infographic.pdf does not start with %PDF (got {header!r})")

    def test_missing_asset_warning(self):
        """build() should report a warning when mmdc is unavailable / SVG is absent."""
        _add_root_to_path()
        import shutil
        import tempfile
        import pathlib

        payload = {
            "topic": "Test Missing SVG Warning",
            "level": "Beginner",
            "content": {
                "title": "Test", "subtitle": "Test", "learning_objective": "Test",
                "introduction": "Test intro.",
                "key_concepts": [{"title": "A", "explanation": "B", "example": "C"}],
                "workflow_steps": [{"title": "S1", "description": "D1"}],
                "real_world_example": "Example.", "takeaways": ["T1"],
                "interview_questions": ["Q1?"],
                "mermaid_diagram": "graph LR\n  A --> B",
                "illustration_prompts": ["Prompt 1"],
            },
        }

        import local_builder as lb

        # Force the mmdc-unavailable path by patching the resolver, and keep the
        # build output out of the real output/ tree.
        orig_root = lb.ROOT
        orig_out = lb.OUT
        orig_resolve_mmdc = lb._resolve_mmdc

        with tempfile.TemporaryDirectory() as tmp:
            lb.ROOT = pathlib.Path(tmp)
            lb.OUT = pathlib.Path(tmp) / "output"
            lb._resolve_mmdc = lambda: None
            try:
                result = lb.build(payload)
                manifest = json.loads(
                    (Path(result["folder"]) / "build_manifest.json").read_text(encoding="utf-8")
                )
            finally:
                lb.ROOT = orig_root
                lb.OUT = orig_out
                lb._resolve_mmdc = orig_resolve_mmdc

        self.assertIn("warnings", result, "Result must have a 'warnings' key")
        self.assertTrue(len(result["warnings"]) > 0, "Warnings list must be non-empty when mmdc is absent")
        # At least one warning must mention svg, mmdc, or Mermaid
        relevant = [w for w in result["warnings"] if any(kw.lower() in w.lower() for kw in ["mmdc", "svg", "mermaid"])]
        self.assertTrue(len(relevant) > 0, f"No warning mentions mmdc/svg/Mermaid. Got: {result['warnings']}")
        # Degraded contract for the missing artifact
        self.assertEqual(result["status"], "completed_with_warnings",
                         "a build with a missing rendered artifact must report completed_with_warnings")
        self.assertIn("architecture.svg", result["missing_artifacts"],
                      "architecture.svg must be listed in missing_artifacts when mmdc is unavailable")
        hints = " ".join(result["dependency_hints"]).lower()
        self.assertIn("mmdc", hints, f"dependency_hints must explain the mmdc install: {result['dependency_hints']}")
        svg_entry = manifest["artifacts"]["architecture.svg"]
        self.assertEqual(svg_entry["status"], "failed", "manifest must mark the absent SVG failed")
        self.assertTrue(svg_entry["error"], "failed manifest entry must carry an error string")
        self.assertTrue(any(e["artifact"] == "architecture.svg" for e in manifest["errors"]),
                        f"manifest errors must include architecture.svg: {manifest['errors']}")


    def test_rendering_failure_structured_error(self):
        """When render.js is called with an invalid HTML path, build() must return structured output."""
        _add_root_to_path()
        from local_builder import build
        import shutil

        payload = {
            "topic": "Test Rendering Failure",
            "level": "Beginner",
            "content": {
                "title": "Test", "subtitle": "Test", "learning_objective": "Test",
                "introduction": "Test intro.",
                "key_concepts": [{"title": "A", "explanation": "B", "example": "C"}],
                "workflow_steps": [{"title": "S1", "description": "D1"}],
                "real_world_example": "Example.", "takeaways": ["T1"],
                "interview_questions": ["Q1?"],
                "mermaid_diagram": "graph LR\n  A --> B",
                "illustration_prompts": ["Prompt 1"],
            },
        }

        import local_builder as lb
        from pathlib import Path
        import tempfile, os

        orig_which = shutil.which
        orig_run = __import__("subprocess").run

        # Patch render.js invocation to invoke node render.js with a non-existent path
        import subprocess

        def patched_run(cmd, **kwargs):
            # Only intercept the node render.js call
            if len(cmd) >= 3 and "render.js" in str(cmd[1]):
                # Replace the html path argument with an invalid path
                bad_cmd = list(cmd)
                bad_cmd[2] = "/nonexistent/path/does_not_exist.html"
                return subprocess.run.__wrapped__(bad_cmd, **kwargs) if hasattr(subprocess.run, "__wrapped__") else orig_run(bad_cmd, **kwargs)
            return orig_run(cmd, **kwargs)

        subprocess.run = patched_run
        try:
            result = lb.build(payload)
        finally:
            subprocess.run = orig_run

        self.assertIsInstance(result, dict, "build() must return a dict, not raise")
        self.assertIn("status", result, "Result must have 'status' key")
        self.assertEqual(result["status"], "completed_with_warnings",
                         "a rendering failure must yield completed_with_warnings, not 'completed'")
        self.assertIn("warnings", result, "Result must have 'warnings' key")
        self.assertGreater(len(result["warnings"]), 0, "warnings must be non-empty on rendering failure")
        for name in ("infographic.png", "infographic.pdf"):
            self.assertIn(name, result["missing_artifacts"],
                          f"{name} must be reported missing after a render.js failure")
            self.assertNotIn(name, result["files"],
                             f"{name} must not be claimed as produced after a render.js failure")
        hints = " ".join(result["dependency_hints"]).lower()
        self.assertIn("playwright", hints,
                      f"dependency_hints must explain the Playwright failure: {result['dependency_hints']}")
        manifest = json.loads((Path(result["folder"]) / "build_manifest.json").read_text(encoding="utf-8"))
        for name in ("infographic.png", "infographic.pdf"):
            entry = manifest["artifacts"][name]
            self.assertEqual(entry["status"], "failed", f"manifest must mark {name} failed after a render failure")
            self.assertTrue(entry["error"], f"manifest entry for {name} must carry an error string")
            self.assertTrue(any(e["artifact"] == name for e in manifest["errors"]),
                            f"manifest errors must include {name}")


class TestForcedDegradedModes(unittest.TestCase):
    """Force the degraded/source_only branches regardless of the host environment.

    Tool resolution is patched so these contracts are asserted end to end even on
    machines where mmdc and Playwright are installed (full mode).
    """

    def _payload(self):
        return {
            "topic": "Forced Degraded Mode Coverage",
            "level": "Beginner",
            "content": {
                "title": "Forced Degraded", "subtitle": "Patch-driven",
                "learning_objective": "Assert the degraded contract deterministically.",
                "introduction": "Tool resolution is patched so rendering fails.",
                "key_concepts": [{"title": "A", "explanation": "B", "example": "C"}],
                "workflow_steps": [{"title": "S1", "description": "D1"}],
                "real_world_example": "Example.", "takeaways": ["T1"],
                "interview_questions": ["Q1?"],
                "mermaid_diagram": "graph LR\n  A --> B",
                "illustration_prompts": ["Prompt 1"],
            },
        }

    def _build_with(self, resolve_mmdc, resolve_playwright, fake_run=None):
        import local_builder as lb
        import subprocess
        import tempfile
        import pathlib

        orig_root, orig_out = lb.ROOT, lb.OUT
        orig_mmdc, orig_pw = lb._resolve_mmdc, lb._resolve_playwright
        orig_run = subprocess.run

        lb._resolve_mmdc = resolve_mmdc
        lb._resolve_playwright = resolve_playwright
        if fake_run is not None:
            subprocess.run = fake_run
        with tempfile.TemporaryDirectory() as tmp:
            lb.ROOT = pathlib.Path(tmp)
            lb.OUT = pathlib.Path(tmp) / "output"
            try:
                result = lb.build(self._payload())
                manifest = json.loads((Path(result["folder"]) / "build_manifest.json").read_text(encoding="utf-8"))
            finally:
                lb.ROOT, lb.OUT = orig_root, orig_out
                lb._resolve_mmdc, lb._resolve_playwright = orig_mmdc, orig_pw
                subprocess.run = orig_run
        return result, manifest

    def test_source_only_contract_when_no_render_tools_resolve(self):
        """No mmdc and no Playwright: source_only status, missing list, hints, failed manifest entries."""
        result, manifest = self._build_with(lambda: None, lambda: None)

        self.assertEqual(result["rendering_mode"], "source_only")
        self.assertEqual(result["status"], "completed_with_warnings",
                         "source_only builds must never report a plain 'completed' export")
        self.assertEqual(set(result["missing_artifacts"]),
                         {"architecture.svg", "infographic.png", "infographic.pdf"})
        hints = " ".join(result["dependency_hints"]).lower()
        self.assertIn("mmdc", hints, f"hints must explain the mmdc install: {result['dependency_hints']}")
        self.assertIn("playwright", hints, f"hints must explain the Playwright install: {result['dependency_hints']}")
        for name in ("architecture.svg", "infographic.png", "infographic.pdf"):
            self.assertNotIn(name, result["files"], f"{name} must not be claimed in files")
            entry = manifest["artifacts"][name]
            self.assertEqual(entry["status"], "failed", f"manifest entry for {name} must be failed")
            self.assertTrue(entry["error"], f"manifest entry for {name} must carry an error")
        self.assertEqual({e["artifact"] for e in manifest["errors"]},
                         {"architecture.svg", "infographic.png", "infographic.pdf"},
                         f"manifest errors must list every failed artifact: {manifest['errors']}")
        for name in SOURCE_ARTIFACTS:
            self.assertIn(name, result["files"], f"{name} must still be produced in source_only mode")
            self.assertEqual(manifest["artifacts"][name]["status"], "ok")

    def test_partial_playwright_output_reports_only_the_missing_artifact(self):
        """render.js succeeds with a valid PNG but a zero-byte PDF: only the PDF is reported missing."""
        import subprocess

        def fake_run(cmd, **kwargs):
            class _R:
                returncode = 0
                stdout = ""
                stderr = ""

            if any("render.js" in str(c) for c in cmd):
                Path(cmd[3]).write_bytes(b"\x89PNG-fake-but-nonempty")
                Path(cmd[4]).write_bytes(b"")  # zero-byte PDF
            return _R()

        result, manifest = self._build_with(lambda: None, lambda: "node", fake_run=fake_run)

        self.assertEqual(result["rendering_mode"], "degraded",
                         "an SVG miss with rendered PNG/PDF inputs must classify as degraded")
        self.assertEqual(result["status"], "completed_with_warnings")
        self.assertIn("infographic.png", result["files"],
                      "a valid rendered PNG must remain in the reported files")
        self.assertNotIn("infographic.png", result["missing_artifacts"],
                         "a valid on-disk PNG must never be reported missing")
        self.assertEqual(set(result["missing_artifacts"]),
                         {"architecture.svg", "infographic.pdf"})
        hints = " ".join(result["dependency_hints"]).lower()
        self.assertIn("playwright", hints)
        self.assertIn("mmdc", hints)
        self.assertEqual(manifest["artifacts"]["infographic.png"]["status"], "ok")
        self.assertGreater(manifest["artifacts"]["infographic.png"]["size_bytes"], 0)
        pdf_entry = manifest["artifacts"]["infographic.pdf"]
        self.assertEqual(pdf_entry["status"], "failed",
                         "a zero-byte rendered artifact must be recorded as failed, not ok")
        self.assertTrue(pdf_entry["error"], "the failed PDF entry must carry an error string")
        self.assertEqual({e["artifact"] for e in manifest["errors"]},
                         {"architecture.svg", "infographic.pdf"},
                         f"manifest errors must list exactly the failed artifacts: {manifest['errors']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
