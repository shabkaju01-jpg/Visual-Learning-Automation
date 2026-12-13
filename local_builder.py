#!/usr/bin/env python3
"""
Visual Learning Automation Studio — Local Builder Service
Phase 0 corrections applied: validation, rendering modes, build manifest,
unique output directories, SVG validation, dependency hints.
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from datetime import datetime, timezone
import json, re, html, subprocess, shutil, uuid, os

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def slug(s):
    return re.sub(r"[^a-zA-Z0-9]+", "-", str(s)).strip("-").lower()[:70] or "topic"


def e(s):
    return html.escape(str(s or ""))


def _mmdc_env():
    """Environment for mmdc subprocesses.

    Puppeteer's own Chrome cache can be unusable on some machines while the
    Playwright-managed Chromium works. If the user has not pinned an executable,
    point Puppeteer at the newest Playwright Chromium so SVG rendering succeeds.
    Returns None to inherit the current environment unchanged.
    """
    if os.environ.get("PUPPETEER_EXECUTABLE_PATH"):
        return None
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    root = Path(base) / "ms-playwright"
    if not root.is_dir():
        return None
    for d in sorted(root.glob("chromium-*"), reverse=True):
        for rel in ("chrome-win64", "chrome-win"):
            exe = d / rel / "chrome.exe"
            if exe.exists():
                env = dict(os.environ)
                env["PUPPETEER_EXECUTABLE_PATH"] = str(exe)
                return env
    return None


def _resolve_mmdc():
    """Resolve the Mermaid CLI. Returns an argv list, or None when unavailable.

    The project-local install is preferred over a stale global one.
    """
    for candidate in (ROOT / "node_modules" / ".bin" / "mmdc.cmd",
                      ROOT / "node_modules" / ".bin" / "mmdc"):
        if candidate.exists():
            return [str(candidate)]
    found = shutil.which("mmdc")
    if found:
        return [found]
    if shutil.which("npx"):
        return ["npx", "mmdc"]
    return None


def _resolve_playwright():
    """Return the node executable path when the local Playwright install is usable, else None."""
    node = shutil.which("node")
    if node and (ROOT / "node_modules" / "playwright").exists():
        return node
    return None


# ---------------------------------------------------------------------------
# Fix 3 — comprehensive request validation
# ---------------------------------------------------------------------------

def validate_request(p):
    """Validate the build request payload.

    Returns a list of dicts with keys 'field' and 'issue'.
    An empty list means the payload is valid.
    """
    errors = []

    def _bad_str(v):
        # A string that is missing, non-string, or blank after stripping is invalid.
        return (not isinstance(v, str)) or v.strip() == ""

    def _str(field, value, required=True, max_len=None):
        if value is None:
            if required:
                errors.append({"field": field, "issue": "required and must be a non-empty string"})
        elif not isinstance(value, str):
            errors.append({"field": field, "issue": "must be a string"})
        elif value.strip() == "":
            if required:
                errors.append({"field": field, "issue": "required and must be a non-empty string"})
        elif max_len and len(value) > max_len:
            errors.append({"field": field, "issue": f"must not exceed {max_len} characters"})

    def _list(field, value, required=True, min_items=1, max_items=10):
        if value is None:
            if required:
                errors.append({"field": field, "issue": "required and must be a list"})
            return False
        if not isinstance(value, list):
            errors.append({"field": field, "issue": "must be a list (array)"})
            return False
        if len(value) < min_items:
            errors.append({"field": field, "issue": f"must contain at least {min_items} item(s)"})
        if len(value) > max_items:
            errors.append({"field": field, "issue": f"must not exceed {max_items} items"})
        return True

    # Top-level
    if not isinstance(p, dict):
        errors.append({"field": ".", "issue": "request body must be a JSON object"})
        return errors

    _str("topic", p.get("topic"), required=True, max_len=200)

    level = p.get("level")
    if level is not None:
        if not isinstance(level, str):
            errors.append({"field": "level", "issue": "must be a string"})
        elif len(level) > 100:
            errors.append({"field": "level", "issue": "must not exceed 100 characters"})

    c = p.get("content")
    if c is None or not isinstance(c, dict):
        errors.append({"field": "content", "issue": "required and must be a JSON object"})
        return errors  # can't validate sub-fields

    _str("content.title",              c.get("title"),              required=True,  max_len=300)
    _str("content.subtitle",           c.get("subtitle"),           required=True,  max_len=300)
    _str("content.learning_objective", c.get("learning_objective"), required=True,  max_len=500)
    _str("content.introduction",       c.get("introduction"),       required=True,  max_len=2000)
    _str("content.real_world_example", c.get("real_world_example"), required=True,  max_len=1000)
    _str("content.mermaid_diagram",    c.get("mermaid_diagram"),    required=True,  max_len=5000)

    # key_concepts
    if _list("content.key_concepts", c.get("key_concepts"), required=True, min_items=1, max_items=10):
        for i, item in enumerate(c.get("key_concepts", [])):
            if not isinstance(item, dict):
                errors.append({"field": f"content.key_concepts[{i}]", "issue": "must be an object"})
                continue
            if _bad_str(item.get("title")):
                errors.append({"field": f"content.key_concepts[{i}].title", "issue": "must be a non-empty string"})
            if _bad_str(item.get("explanation")):
                errors.append({"field": f"content.key_concepts[{i}].explanation", "issue": "must be a non-empty string"})
            if "example" in item and not isinstance(item["example"], str):
                errors.append({"field": f"content.key_concepts[{i}].example", "issue": "must be a string"})

    # workflow_steps
    if _list("content.workflow_steps", c.get("workflow_steps"), required=True, min_items=1, max_items=10):
        for i, item in enumerate(c.get("workflow_steps", [])):
            if not isinstance(item, dict):
                errors.append({"field": f"content.workflow_steps[{i}]", "issue": "must be an object"})
                continue
            if _bad_str(item.get("title")):
                errors.append({"field": f"content.workflow_steps[{i}].title", "issue": "must be a non-empty string"})
            if _bad_str(item.get("description")):
                errors.append({"field": f"content.workflow_steps[{i}].description", "issue": "must be a non-empty string"})

    # takeaways
    if _list("content.takeaways", c.get("takeaways"), required=True, min_items=1, max_items=10):
        for i, item in enumerate(c.get("takeaways", [])):
            if _bad_str(item):
                errors.append({"field": f"content.takeaways[{i}]", "issue": "must be a non-empty string"})

    # interview_questions
    if _list("content.interview_questions", c.get("interview_questions"), required=True, min_items=1, max_items=10):
        for i, item in enumerate(c.get("interview_questions", [])):
            if _bad_str(item):
                errors.append({"field": f"content.interview_questions[{i}]", "issue": "must be a non-empty string"})

    # illustration_prompts
    if _list("content.illustration_prompts", c.get("illustration_prompts"), required=True, min_items=1, max_items=10):
        for i, item in enumerate(c.get("illustration_prompts", [])):
            if _bad_str(item):
                errors.append({"field": f"content.illustration_prompts[{i}]", "issue": "must be a non-empty string"})

    # image_provider (optional)
    import base64 as _b64
    image_provider = p.get("image_provider")
    if image_provider is not None:
        if image_provider not in ("gemini", "manual", "none"):
            errors.append({"field": "image_provider",
                            "issue": "must be 'gemini', 'manual', or 'none'"})
        if image_provider == "manual":
            mi = p.get("manual_images")
            if mi is None:
                errors.append({"field": "manual_images",
                                "issue": "required when image_provider is 'manual'"})
            elif not isinstance(mi, list):
                errors.append({"field": "manual_images", "issue": "must be a list"})
            elif len(mi) == 0:
                errors.append({"field": "manual_images",
                                "issue": "must contain at least one image"})
            elif len(mi) > 20:
                errors.append({"field": "manual_images",
                                "issue": "must not exceed 20 images"})
            else:
                for idx, item in enumerate(mi):
                    if not isinstance(item, str) or not item.strip():
                        errors.append({"field": f"manual_images[{idx}]",
                                        "issue": "must be a non-empty base64 string"})
                    else:
                        # Validate base64 syntax (not image content — that is ImageValidationService's job)
                        try:
                            _b64.b64decode(item, validate=True)
                        except Exception:
                            errors.append({"field": f"manual_images[{idx}]",
                                            "issue": "must be a valid base64-encoded string"})

    return errors


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------

def _render_illustration(i, prompt, folder, image_filenames):
    """Return an <article> for one illustration prompt.

    If no matching filename is found in image_filenames (e.g., that image
    failed), the text-prompt card fallback is used. This is correct and
    expected behaviour for partially-failed runs — it is not an error.
    """
    fname = None
    if image_filenames:
        for name in image_filenames:
            if name == f"illustration_{i}.jpg" or name == f"illustration_{i}.png":
                fname = name
                break
    if fname and (folder / fname).exists():
        return (
            '<article>'
            f'<figure><img src="{e(fname)}" alt="{e(prompt)}" '
            'style="max-width:100%;border-radius:6px;" loading="lazy">'
            f'<figcaption style="font-size:10px;color:#475569">{e(prompt)}</figcaption>'
            '</figure></article>'
        )
    # fallback: existing text card (also used when image_filenames is None or empty)
    return (
        '<article><h3>Image prompt ' + str(i) + '</h3>'
        '<p>' + e(prompt) + '</p></article>'
    )


def make_html(p, folder, image_filenames=None):
    c = p["content"]
    cards = "".join(
        '<article><h3>' + e(x.get("title")) + '</h3><p>' + e(x.get("explanation")) +
        '</p><small>Example: ' + e(x.get("example")) + '</small></article>'
        for x in c["key_concepts"]
    )
    steps = "".join(
        '<div class="step"><b>' + str(i + 1) + '. ' + e(x.get("title")) +
        '</b><p>' + e(x.get("description")) + '</p></div>'
        for i, x in enumerate(c["workflow_steps"])
    )
    takes = "".join("<li>" + e(x) + "</li>" for x in c["takeaways"])
    qs = "".join("<li>" + e(x) + "</li>" for x in c["interview_questions"])
    imgs = "".join(
        _render_illustration(i + 1, x, folder, image_filenames)
        for i, x in enumerate(c["illustration_prompts"])
    )
    diagram = (
        '<img class="diagram" src="architecture.svg">'
        if (folder / "architecture.svg").exists()
        else '<pre>' + e(c["mermaid_diagram"]) + '</pre>'
    )
    return (
        """<!doctype html><html><head><meta charset="utf-8"><title>""" + e(c["title"]) + """</title><style>
@page{size:16in 9in;margin:0}*{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;color:#172033;background:#f4f7fb}
.sheet{width:1600px;min-height:900px;padding:34px 44px;margin:auto;background:linear-gradient(135deg,#f8fbff,#eef2ff)}
header{display:flex;justify-content:space-between;border-bottom:3px solid #d9e3f3;padding-bottom:16px}h1{font-size:44px;margin:0 0 7px;color:#172554}.subtitle{font-size:20px;color:#475569;margin:0}
.pill{background:#dbeafe;color:#1d4ed8;padding:9px 15px;border-radius:20px;height:max-content;font-weight:bold}
.objective{margin:15px 0;padding:13px 17px;background:#e0f2fe;border-left:6px solid #0284c7;border-radius:9px;font-size:17px}.intro{font-size:15px;line-height:1.4}
h2{color:#1e3a8a;font-size:22px;margin:14px 0 9px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
article{background:white;border:1px solid #dbe3ef;border-radius:10px;padding:12px}article h3{margin:0 0 6px;color:#1d4ed8;font-size:16px}article p{font-size:12px;line-height:1.35;margin:0 0 5px}small{font-size:10px;color:#475569}
.diagram-wrap{background:white;border:1px solid #dbe3ef;border-radius:10px;padding:9px;text-align:center}.diagram{max-width:100%;max-height:270px;object-fit:contain}pre{font-size:11px;text-align:left;white-space:pre-wrap}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.step{background:#eff6ff;border-radius:8px;padding:10px;font-size:12px}.step p{margin:5px 0 0;line-height:1.3}
.bottom{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:11px}.bottom section{background:white;border:1px solid #dbe3ef;border-radius:9px;padding:9px 14px}li{font-size:12px;margin:4px 0}
.example{margin-top:10px;padding:10px 13px;background:#ecfdf5;border-left:5px solid #10b981;border-radius:8px;font-size:13px}.footer{text-align:right;color:#64748b;font-size:10px;margin-top:10px}
</style></head><body><main class="sheet"><header><div><h1>""" + e(c["title"]) + """</h1><p class="subtitle">""" + e(c["subtitle"]) + """</p></div><span class="pill">""" + e(p.get("level", "Beginner–Intermediate")) + """</span></header>
<div class="objective"><b>Learning objective:</b> """ + e(c["learning_objective"]) + """</div><p class="intro">""" + e(c["introduction"]) + """</p>
<h2>1. Main architecture</h2><div class="diagram-wrap">""" + diagram + """</div>
<h2>2. Key concepts</h2><div class="grid">""" + cards + """</div>
<h2>3. How it works</h2><div class="steps">""" + steps + """</div>
<div class="example"><b>Real-world example:</b> """ + e(c["real_world_example"]) + """</div>
<div class="bottom"><section><h2>Key takeaways</h2><ul>""" + takes + """</ul></section><section><h2>Interview revision</h2><ol>""" + qs + """</ol></section></div>
<h2>4. Illustration prompts</h2><div class="grid">""" + imgs + """</div><div class="footer">Generated locally · Review technical accuracy before publication</div></main></body></html>"""
    )


# ---------------------------------------------------------------------------
# Fix 6 — build manifest helper
# ---------------------------------------------------------------------------

def _artifact_entry(folder, filename, error=None):
    p = folder / filename
    if p.exists():
        size = p.stat().st_size
        if size > 0:
            return {"status": "ok", "size_bytes": size, "error": None}
        return {"status": "failed", "size_bytes": 0,
                "error": error or f"{filename} exists but is empty (0 bytes)"}
    return {"status": "failed" if error else "skipped", "size_bytes": 0, "error": error}


# ---------------------------------------------------------------------------
# Main build function
# ---------------------------------------------------------------------------

def build(p):
    # Fix 3 — validate before doing any work
    validation_errors = validate_request(p)
    if validation_errors:
        raise _ValidationError(validation_errors)

    c = p["content"]

    # Fix 4 — unique output directory: slug-YYYYMMDD-HHMMSS-hex6
    execution_id = str(uuid.uuid4())
    hex6 = execution_id.replace("-", "")[:6]
    folder_name = slug(p["topic"]) + "-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + hex6
    folder = OUT / folder_name
    folder.mkdir(parents=True)
    (folder / "assets").mkdir()

    # Always-generated files
    (folder / "learning_content.json").write_text(
        json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (folder / "architecture.mmd").write_text(str(c["mermaid_diagram"]), encoding="utf-8")

    md = "# " + str(c["title"]) + "\n\n## Objective\n" + str(c["learning_objective"]) + \
         "\n\n## Introduction\n" + str(c["introduction"]) + "\n\n## Key concepts\n"
    for x in c["key_concepts"]:
        md += "\n### " + str(x.get("title", "Concept")) + "\n" + str(x.get("explanation", "")) + \
              "\n\nExample: " + str(x.get("example", "")) + "\n"
    md += "\n## Workflow\n" + "\n".join(
        str(i + 1) + ". **" + str(x.get("title", "Step")) + "** — " + str(x.get("description", ""))
        for i, x in enumerate(c["workflow_steps"])
    )
    md += "\n\n## Real-world example\n" + str(c["real_world_example"]) + \
          "\n\n## Takeaways\n" + "\n".join("- " + str(x) for x in c["takeaways"])
    md += "\n\n## Interview questions\n" + "\n".join(
        str(i + 1) + ". " + str(x) for i, x in enumerate(c["interview_questions"])
    )
    (folder / "explanations.md").write_text(md, encoding="utf-8")
    (folder / "illustration_prompts.md").write_text(
        "# Gemini illustration prompts\n\n" +
        "\n\n".join(
            "## Prompt " + str(i + 1) + "\n" + str(x)
            for i, x in enumerate(c["illustration_prompts"])
        ),
        encoding="utf-8",
    )

    r = {
        "status": "completed",
        "execution_id": execution_id,
        "folder": str(folder),
        "files": ["learning_content.json", "explanations.md", "architecture.mmd", "illustration_prompts.md"],
        "rendered": {},
        "warnings": [],
        "missing_artifacts": [],
        "dependency_hints": [],
    }

    # --- Mermaid CLI resolution (project-local install preferred over global) ---
    mmdc_cmd = _resolve_mmdc()
    svg_error = None
    if mmdc_cmd is None:
        r["rendered"]["architecture_svg"] = False
        r["warnings"].append("mmdc not found — SVG not generated; source .mmd saved")
        r["missing_artifacts"].append("architecture.svg")
        r["dependency_hints"].append("mmdc not found — run: npm install  (then optionally: npm install -g @mermaid-js/mermaid-cli)")
        svg_error = "mmdc not available"
    else:
        label = " ".join(mmdc_cmd[:2]) if len(mmdc_cmd) > 1 else mmdc_cmd[0]
        try:
            x = subprocess.run(
                mmdc_cmd + ["-i", str(folder / "architecture.mmd"),
                             "-o", str(folder / "architecture.svg"), "-b", "white"],
                capture_output=True, text=True, timeout=120, env=_mmdc_env(),
            )
            if x.returncode == 0:
                ok = _validate_svg(folder, r)
                r["rendered"]["architecture_svg"] = ok
                if not ok:
                    svg_error = "SVG validation failed (see warnings)"
            else:
                r["rendered"]["architecture_svg"] = False
                r["warnings"].append("Mermaid error (%s): %s" % (label, x.stderr[-350:]))
                svg_error = "Mermaid CLI exited with error: " + x.stderr[-200:]
        except Exception as ex:
            r["rendered"]["architecture_svg"] = False
            r["warnings"].append(label + " failed: " + str(ex))
            svg_error = str(ex)
    if r["rendered"].get("architecture_svg"):
        r["files"].append("architecture.svg")

    # --- Image generation (Phase 1) ---
    image_result = None
    if p.get("image_provider") not in (None, "none"):
        try:
            from image_generation import ImageGenerationService
            svc = ImageGenerationService()
            image_result = svc.run(p, folder)
            if image_result.get("image_generation_mode"):
                r["image_generation_mode"] = image_result["image_generation_mode"]
            if image_result.get("image_generation_reason"):
                r["image_generation_reason"] = image_result["image_generation_reason"]
            r["files"].extend(image_result.get("image_filenames", []))
            # NOTE: manifest["image_generation"] is added below,
            # after the manifest dict is constructed (see manifest construction site).
        except Exception as _img_exc:
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "Image generation raised an unhandled exception: %s", _img_exc
            )
            r["warnings"].append(f"Image generation failed unexpectedly: {_img_exc}")

    # --- index.html ---
    (folder / "index.html").write_text(
        make_html(p, folder, image_result.get("image_filenames") if image_result else None),
        encoding="utf-8"
    )
    if "index.html" not in r["files"]:
        r["files"].append("index.html")

    # --- Playwright rendering (PNG and PDF are tracked as separate outcomes) ---
    node = _resolve_playwright()
    png_ok = False
    pdf_ok = False
    png_error = None
    pdf_error = None

    if node:
        try:
            x = subprocess.run(
                [node, str(ROOT / "render.js"),
                 str(folder / "index.html"),
                 str(folder / "infographic.png"),
                 str(folder / "infographic.pdf")],
                capture_output=True, text=True, timeout=180,
            )
            if x.returncode == 0:
                png = folder / "infographic.png"
                pdf = folder / "infographic.pdf"
                png_ok = png.exists() and png.stat().st_size > 0
                pdf_ok = pdf.exists() and pdf.stat().st_size > 0
                invalid = [name for name, ok in (("infographic.png", png_ok), ("infographic.pdf", pdf_ok)) if not ok]
                if invalid:
                    r["warnings"].append("Playwright produced invalid output (missing or empty: " + ", ".join(invalid) + ")")
                if not png_ok:
                    png_error = "Playwright output invalid: infographic.png missing or empty"
                if not pdf_ok:
                    pdf_error = "Playwright output invalid: infographic.pdf missing or empty"
            else:
                r["warnings"].append("Playwright error: " + x.stderr[-350:])
                png_error = "Playwright exited with error: " + x.stderr[-200:]
                pdf_error = png_error
        except Exception as ex:
            r["warnings"].append("render.js failed: " + str(ex))
            png_error = str(ex)
            pdf_error = str(ex)
    else:
        r["warnings"].append("Playwright not installed — PNG/PDF not generated; open HTML and print to PDF")
        r["missing_artifacts"] += ["infographic.png", "infographic.pdf"]
        r["dependency_hints"].append(
            "Playwright not installed — run: npm install && npx playwright install chromium"
        )
        png_error = "Playwright not available"
        pdf_error = "Playwright not available"

    r["rendered"]["infographic_png"] = png_ok
    r["rendered"]["infographic_pdf"] = pdf_ok
    if png_ok:
        r["files"].append("infographic.png")
    if pdf_ok:
        r["files"].append("infographic.pdf")

    # Fix 2 — rendering mode and status
    svg_ok = r["rendered"].get("architecture_svg", False)

    if svg_ok and png_ok and pdf_ok:
        r["rendering_mode"] = "full"
    elif not svg_ok and not png_ok and not pdf_ok:
        # Only source files generated — check if even HTML is present
        r["rendering_mode"] = "source_only"
    else:
        r["rendering_mode"] = "degraded"

    # Warn if any missing artifacts not already listed
    for art in ["architecture.svg", "infographic.png", "infographic.pdf"]:
        if art not in r["files"] and art not in r["missing_artifacts"]:
            r["missing_artifacts"].append(art)

    # Ensure a dependency hint exists for every class of missing artifact,
    # including the case where the tool was found but failed to run.
    hints_blob = " ".join(r["dependency_hints"]).lower()
    if any(a.endswith(".svg") for a in r["missing_artifacts"]) and "mmdc" not in hints_blob:
        r["dependency_hints"].append(
            "architecture.svg missing — install/run the Mermaid CLI: npm install (project-local mmdc)"
        )
    if any(a.endswith((".png", ".pdf")) for a in r["missing_artifacts"]) and "playwright" not in hints_blob:
        r["dependency_hints"].append(
            "infographic.png/pdf missing — install Playwright: npm install && npx playwright install chromium"
        )

    if r["warnings"] or r["rendering_mode"] in ("degraded", "source_only"):
        r["status"] = "completed_with_warnings"

    # Fix 6 — build manifest
    manifest = {
        "execution_id": execution_id,
        "topic": p.get("topic", ""),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "rendering_mode": r["rendering_mode"],
        "artifacts": {
            "learning_content.json":   _artifact_entry(folder, "learning_content.json"),
            "explanations.md":         _artifact_entry(folder, "explanations.md"),
            "architecture.mmd":        _artifact_entry(folder, "architecture.mmd"),
            "illustration_prompts.md": _artifact_entry(folder, "illustration_prompts.md"),
            "index.html":              _artifact_entry(folder, "index.html"),
            "architecture.svg":        _artifact_entry(folder, "architecture.svg", error=svg_error if not svg_ok else None),
            "infographic.png":         _artifact_entry(folder, "infographic.png", error=png_error if not png_ok else None),
            "infographic.pdf":         _artifact_entry(folder, "infographic.pdf", error=pdf_error if not pdf_ok else None),
            "build_manifest.json":      {"status": "ok", "size_bytes": 0, "error": None},
        },
        "warnings": list(r["warnings"]),
        "errors": [
            {"artifact": name, "error": entry["error"]}
            for name, entry in {
                "architecture.svg": _artifact_entry(folder, "architecture.svg", error=svg_error if not svg_ok else None),
                "infographic.png": _artifact_entry(folder, "infographic.png", error=png_error if not png_ok else None),
                "infographic.pdf": _artifact_entry(folder, "infographic.pdf", error=pdf_error if not pdf_ok else None),
            }.items()
            if entry["status"] == "failed"
        ],
    }
    manifest_path = folder / "build_manifest.json"
    # Phase 1: add image_generation key to manifest if image generation ran
    if image_result and image_result.get("manifest_data"):
        manifest["image_generation"] = image_result["manifest_data"]
    # Write the manifest, then converge the self-referencing size entry so the
    # recorded size of build_manifest.json matches the bytes actually on disk.
    for _ in range(3):
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        size = manifest_path.stat().st_size
        manifest["artifacts"]["build_manifest.json"]["size_bytes"] = size
        if len(json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")) == size:
            break
    r["files"].append("build_manifest.json")

    return r


# ---------------------------------------------------------------------------
# Fix 5 — SVG validation helper
# ---------------------------------------------------------------------------

def _validate_svg(folder, r):
    """Validate the generated SVG.  Returns True if valid, False otherwise.
    Adds a warning and deletes the invalid file on failure.
    """
    svg = folder / "architecture.svg"
    if not svg.exists():
        r["warnings"].append("SVG validation failed: architecture.svg does not exist after mmdc run")
        return False
    if svg.stat().st_size == 0:
        r["warnings"].append("SVG validation failed: architecture.svg is empty")
        svg.unlink()
        return False
    content = svg.read_bytes()
    if b"<svg" not in content.lower():
        r["warnings"].append("SVG validation failed: architecture.svg does not contain <svg element")
        svg.unlink()
        return False
    # Check for closing tag or self-close
    lower = content.lower()
    if b"</svg>" not in lower and b"/>" not in lower:
        r["warnings"].append("SVG validation failed: architecture.svg appears malformed (no closing tag)")
        svg.unlink()
        return False
    return True


# ---------------------------------------------------------------------------
# Custom exception for validation errors
# ---------------------------------------------------------------------------

class _ValidationError(Exception):
    def __init__(self, details):
        super().__init__("Validation failed")
        self.details = details


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class H(BaseHTTPRequestHandler):
    def sendj(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            self.sendj(200, {"status": "ok", "service": "vlas-builder", "output": str(OUT)})
        else:
            self.sendj(404, {"error": "Not found"})

    def do_POST(self):
        if self.path == "/build":
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n < 1 or n > 2_000_000:
                    raise ValueError("Body must be 1 byte to 2 MB")
                payload = json.loads(self.rfile.read(n).decode("utf-8"))
                self.sendj(200, build(payload))
            except _ValidationError as ex:
                self.sendj(400, {"status": "error", "error": "Validation failed", "details": ex.details})
            except Exception as ex:
                self.sendj(400, {"status": "error", "error": str(ex)})

        elif self.path == "/review/collect":
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n < 1 or n > 1_000_000:
                    raise ValueError("Body must be 1 byte to 1 MB")
                body = json.loads(self.rfile.read(n).decode("utf-8"))
                phase_id = body.get("phase_id", "")
                execution_id = body.get("execution_id", "")
                if not phase_id or not execution_id:
                    raise ValueError("phase_id and execution_id are required")
                scripts_dir = ROOT / "automation" / "scripts"
                import sys as _sys
                r = subprocess.run(
                    [_sys.executable, str(scripts_dir / "collect_artifacts.py"),
                     "--phase", phase_id, "--execution-id", execution_id],
                    capture_output=True, text=True, cwd=str(ROOT), timeout=120,
                )
                if r.returncode != 0:
                    raise RuntimeError(r.stderr[-500:] or "collect_artifacts failed")
                out = r.stdout.strip()
                import re as _re
                m = _re.search(r'\{.*\}', out, _re.DOTALL)
                self.sendj(200, json.loads(m.group(0)) if m else {"status": "completed", "output": out})
            except Exception as ex:
                self.sendj(400, {"status": "error", "error": str(ex)})

        elif self.path == "/review/analyze":
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n < 1 or n > 1_000_000:
                    raise ValueError("Body must be 1 byte to 1 MB")
                body = json.loads(self.rfile.read(n).decode("utf-8"))
                phase_id = body.get("phase_id", "")
                execution_id = body.get("execution_id", "")
                if not phase_id or not execution_id:
                    raise ValueError("phase_id and execution_id are required")
                import os as _os, sys as _sys
                live_mode = _os.environ.get("REVIEW_LIVE_MODE", "0") == "1"
                scripts_dir = ROOT / "automation" / "scripts"
                rc_args = [_sys.executable, str(scripts_dir / "review_client.py"),
                           "--execution-id", execution_id, "--phase", phase_id]
                if not live_mode:
                    rc_args.append("--dry-run")
                r = subprocess.run(rc_args, capture_output=True, text=True, cwd=str(ROOT), timeout=300)
                if r.returncode != 0:
                    raise RuntimeError(r.stderr[-500:] or "review_client failed")
                re_args = [_sys.executable, str(scripts_dir / "review_engine.py"),
                           "--execution-id", execution_id, "--phase", phase_id]
                r2 = subprocess.run(re_args, capture_output=True, text=True, cwd=str(ROOT), timeout=60)
                if r2.returncode != 0:
                    raise RuntimeError(r2.stderr[-500:] or "review_engine failed")
                out = r2.stdout.strip()
                import re as _re
                m = _re.search(r'\{.*\}', out, _re.DOTALL)
                self.sendj(200, json.loads(m.group(0)) if m else {"status": "completed", "output": out})
            except Exception as ex:
                self.sendj(400, {"status": "error", "error": str(ex)})

        else:
            self.sendj(404, {"error": "Not found"})

    def log_message(self, fmt, *args):
        print("[builder] " + (fmt % args))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    print("VLAS builder listening at http://127.0.0.1:8765")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
