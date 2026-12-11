#!/usr/bin/env python3
"""Automated validation tests for Visual Learning Automation Studio MVP outputs."""
import os
import sys
import json
import struct
import unittest
import xml.etree.ElementTree as ET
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


class TestOutputFiles(unittest.TestCase):

    def _require_folder(self):
        if OUTPUT_FOLDER is None:
            self.skipTest("No output folder found — run the pipeline first")

    def test_all_eight_files_exist(self):
        self._require_folder()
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
        from local_builder import build
        import shutil
        import tempfile
        import pathlib
        import tempfile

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

        # Patch shutil.which so mmdc is not found globally, and patch lb.ROOT to a
        # temp directory that has no node_modules so the local-path fallback also fails.
        orig_which_fn = shutil.which
        orig_root = lb.ROOT

        def patched_which(name):
            if name == "mmdc":
                return None  # simulate mmdc absent globally
            return orig_which_fn(name)

        with tempfile.TemporaryDirectory() as tmp:
            lb.ROOT = pathlib.Path(tmp)
            lb.OUT = pathlib.Path(tmp) / "output"
            shutil.which = patched_which
            try:
                result = lb.build(payload)
            finally:
                shutil.which = orig_which_fn
                lb.ROOT = orig_root
                lb.OUT = orig_root / "output"

        self.assertIn("warnings", result, "Result must have a 'warnings' key")
        self.assertTrue(len(result["warnings"]) > 0, "Warnings list must be non-empty when mmdc is absent")
        # At least one warning must mention svg, mmdc, or Mermaid
        relevant = [w for w in result["warnings"] if any(kw.lower() in w.lower() for kw in ["mmdc", "svg", "mermaid"])]
        self.assertTrue(len(relevant) > 0, f"No warning mentions mmdc/svg/Mermaid. Got: {result['warnings']}")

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
        self.assertIn(result["status"], ["error", "completed_with_warnings"], f"Unexpected status: {result['status']}")
        self.assertIn("warnings", result, "Result must have 'warnings' key")
        self.assertGreater(len(result["warnings"]), 0, "warnings must be non-empty on rendering failure")


if __name__ == "__main__":
    unittest.main(verbosity=2)
