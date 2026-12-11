# Visual Learning Automation Studio — MVP Project Overview

**Document version:** Stage 1 — Repository Inspection  
**Branch inspected:** master  
**Commits inspected:** `bb9ba56`, `5e68a75` (HEAD)  
**Inspection date:** 2026-12-11

---

## 1. Project Introduction

Visual Learning Automation Studio (VLAS) is a local, offline-capable pipeline that converts a plain-text technical topic into a structured educational package. The user submits a topic name and optional parameters (difficulty level, language, aspect ratio, model choice) to an n8n webhook. n8n orchestrates three sequential steps: AI content generation via Ollama, JSON validation, and output rendering via a Python HTTP service. The final package includes structured JSON, Markdown explanations, a Mermaid architecture diagram, an HTML infographic, and — when the optional rendering tools are installed — SVG, PNG, and PDF exports.

The pipeline is designed to run entirely on a Windows developer machine. No cloud APIs, subscriptions, or internet connectivity are required after the initial model pull.

---

## 2. Problem Statement

Creating high-quality technical learning materials is time-consuming. A developer or educator must separately research a topic, structure it for a target audience, produce a diagram, write example prompts for illustrations, and lay out a visual document. These steps are typically done manually across multiple tools.

VLAS automates the structured content creation and rendering steps. It addresses:

- The overhead of formatting technical knowledge into a consistent learning schema.
- The gap between raw LLM text output and a usable visual asset (HTML, SVG, PNG, PDF).
- The absence of a reproducible, local-first workflow that does not depend on paid cloud services.

The MVP explicitly does not replace human judgment: generated content is meant to be reviewed before use in teaching or publication.

---

## 3. Project Objectives

1. Accept a topic name and learner parameters via an HTTP POST request and return a fully structured learning package without manual intervention.
2. Use a locally running LLM (Ollama) to produce content in a strict JSON schema, reducing post-processing.
3. Validate the LLM output programmatically before passing it downstream, so rendering never receives malformed data.
4. Render the content into at least HTML and Markdown; optionally render to SVG, PNG, and PDF when the required Node.js tools are available.
5. Provide a manual handoff path (Gemini for illustrations, Canva for final layout) for assets the pipeline cannot automate in this MVP.
6. Keep the system entirely loopback-bound with no exposed authentication surface.

---

## 4. Scope of the MVP

### In scope

- Webhook-triggered, end-to-end pipeline from topic input to file output.
- Ollama LLM integration with a fixed prompt producing a defined JSON schema.
- Content validation (required fields, correct types) before rendering.
- Output files: `learning_content.json`, `explanations.md`, `architecture.mmd`, `illustration_prompts.md`, `index.html`.
- Optional rendering: `architecture.svg` via Mermaid CLI, `infographic.png` and `infographic.pdf` via Playwright.
- Automated test suite (`test_outputs.py`) covering all eight expected output files and two error-handling scenarios.
- Manual illustration workflow using Gemini (image generation) and Canva Free (layout).

### Out of scope in this MVP

- Automated Gemini website control or API-based image generation.
- Canva Free Autofill automation.
- Web fact-checking or citation retrieval.
- Multi-user access, authentication, or rate limiting.
- Cloud deployment or Docker-first configuration.
- Persistent storage or a database layer.
- A user-facing web UI beyond the generated `index.html`.

---

## 5. Technology Stack

| Layer | Technology | Version / Notes |
|---|---|---|
| Workflow orchestration | n8n (self-hosted, Windows) | 1.123.106 |
| LLM inference | Ollama | Local service, port 11434 |
| LLM models | qwen3:4b (default), qwen2.5:3b | Pulled via `ollama pull` |
| Python runtime | Python 3 (stdlib only) | 3.12.10 confirmed in repo |
| Python HTTP server | `http.server.HTTPServer` (stdlib) | No third-party dependencies |
| Diagram rendering | Mermaid CLI (`@mermaid-js/mermaid-cli`) | ^12.2.0 (devDependency) |
| PNG/PDF rendering | Playwright + Chromium | ^1.66.0 (devDependency) |
| Node.js runtime | Node.js | Required for n8n and optional renderers |
| Package manager | npm / package-lock.json | Locks devDependencies above |
| Operating system | Windows 10/11 (PowerShell) | Primary target |

---

## 6. Repository Structure

```
Visual-Learning-Automation-Studio-MVP/
├── .gitignore                        # Excludes /output/ and /node_modules/
├── .agents/
│   └── tasks/
│       └── mvp-output-rendering/
│           ├── review.json           # Automated review result (APPROVED)
│           ├── review.md             # Detailed review report (Pass 2)
│           ├── run_pipeline.py       # One-shot pipeline runner for manual testing
│           └── test_payload.json     # Minimal valid payload for testing
├── docs/                             # Documentation (created in Stage 1)
│   └── 01_PROJECT_OVERVIEW.md        # This document
├── node_modules/                     # npm devDependencies (gitignored)
├── output/                           # Generated output folders (gitignored)
├── __pycache__/                      # Python bytecache (not in git)
├── local_builder.py                  # Python HTTP builder service
├── package.json                      # Node.js devDependencies definition
├── package-lock.json                 # Locked npm dependency tree
├── prompts.md                        # Prompt library (Ollama, Gemini, Canva, review)
├── README.md                         # Quick-start and troubleshooting guide
├── render.js                         # Playwright-based PNG/PDF renderer
├── sample_request.json               # Example POST body for testing
├── start_builder.bat                 # Windows batch launcher for local_builder.py
├── test_outputs.py                   # Automated output validation test suite
└── workflow.json                     # n8n workflow definition (importable)
```

**Output folder naming convention:** `output/<slugified-topic>-<YYYYMMDD-HHMMSS>/`  
Confirmed output folders at inspection time include topics: `rag-architecture`, `how-apis-work`, `machine-learning-basics`, plus `test-missing-svg-warning` and `test-rendering-failure` folders created by the test suite.

---

## 7. Component Responsibilities

### 7.1 `workflow.json` — n8n Workflow Definition

**Status: Implemented**

The n8n workflow contains four nodes connected in a linear chain.

| Node name | Type | Responsibility |
|---|---|---|
| Topic Webhook | `n8n-nodes-base.webhook` v2.1 | Receives POST requests on `/webhook-test/visual-learning-studio` (test) or `/webhook/visual-learning-studio` (production). Passes `body` downstream. Response mode is `lastNode`, so the caller receives the builder's response. |
| Generate Content - Ollama | `n8n-nodes-base.httpRequest` v4.2 | Posts to `http://127.0.0.1:11434/api/generate` with the learning-content prompt. Uses `format: json` and `stream: false`. Temperature is 0.25. Timeout is 300 s. The model defaults to `qwen3:4b` but is overridable via the request body field `model`. |
| Parse and Validate JSON | `n8n-nodes-base.code` v2 | Parses `response` from Ollama, validates all 11 required fields exist, checks that array fields are actually arrays, and re-packages the original request fields (`topic`, `level`, `language`, `output`, `aspect_ratio`) with the parsed `content` object. Throws descriptive errors that surface to the webhook caller. |
| Build Local Learning Package | `n8n-nodes-base.httpRequest` v4.2 | Posts the validated payload to `http://127.0.0.1:8765/build`. Timeout is 300 s. Returns the builder response as the final webhook response. |

The workflow is not active by default (`"active": false`). It must be imported into n8n, saved, and either run in test mode (using the webhook test URL) or activated for production use.

---

### 7.2 `local_builder.py` — Python Builder Service

**Status: Implemented**

A single-file Python HTTP server using the standard library (`http.server`, `pathlib`, `subprocess`, `shutil`). It has no external Python dependencies.

**Server configuration:** binds to `127.0.0.1:8765`, loopback only.

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Returns `{"status": "ok", "service": "vlas-builder", "output": "<output_path>"}`. Used for startup verification. |
| POST | `/build` | Accepts a JSON body ≤ 2 MB, calls `build()`, returns the result. Returns HTTP 400 with `{"status": "error", "error": "<message>"}` on any exception. Returns HTTP 404 for all other paths. |

**Key functions:**

- `slug(s)` — converts a topic string to a safe filesystem name (alphanumeric and hyphens, max 70 chars).
- `e(s)` — HTML-escapes a value; used throughout `make_html`.
- `make_html(p, folder)` — generates a self-contained HTML infographic page. Uses `architecture.svg` if present on disk; falls back to a `<pre>` block of the raw Mermaid source. The page targets a 1600 × 900 px canvas (16:9) with inline CSS.
- `build(p)` — the main processing function. Validates the request, creates a timestamped output folder under `output/`, writes all output files, runs the Mermaid CLI (three-tier fallback), writes `index.html`, and optionally runs `render.js` via Node.js for PNG/PDF. Returns a structured result dict with keys `status`, `folder`, `files`, `rendered`, and `warnings`.

**Mermaid CLI resolution (three-tier fallback):**
1. `shutil.which("mmdc")` — global installation.
2. `ROOT/node_modules/.bin/mmdc.cmd` or `mmdc` — local npm installation.
3. `npx mmdc` — if `npx` is available on PATH.

If none resolves, the `.mmd` source file is preserved and a warning is added.

**SVG validation:** after generation, checks that the file exists, is non-empty, and contains `<svg` bytes.

**Playwright rendering:** invoked only when `node` is on PATH and `ROOT/node_modules/playwright` exists. Calls `render.js` as a subprocess with three path arguments. Failure adds a warning and does not abort the build.

**Request body schema for `/build`:**

```json
{
  "topic": "string (required)",
  "level": "string (optional)",
  "language": "string (optional)",
  "output": "string (optional)",
  "aspect_ratio": "string (optional)",
  "content": {
    "title": "string",
    "subtitle": "string",
    "learning_objective": "string",
    "introduction": "string",
    "key_concepts": [{"title": "...", "explanation": "...", "example": "..."}],
    "workflow_steps": [{"title": "...", "description": "..."}],
    "real_world_example": "string",
    "takeaways": ["string"],
    "interview_questions": ["string"],
    "mermaid_diagram": "string (Mermaid source, no fences)",
    "illustration_prompts": ["string"]
  }
}
```

**Response body schema for `/build` (success):**

```json
{
  "status": "completed" | "completed_with_warnings",
  "folder": "absolute path to output folder",
  "files": ["list of generated filenames"],
  "rendered": {
    "architecture_svg": true | false,
    "png_pdf": true | false
  },
  "warnings": ["list of warning strings, empty on clean run"]
}
```

---

### 7.3 `render.js` — Playwright PNG/PDF Renderer

**Status: Implemented**

A minimal Node.js script invoked as a subprocess by `local_builder.py`. Accepts three positional arguments: HTML path, PNG output path, PDF output path.

- Launches Chromium headless at 1600 × 900 px viewport.
- Loads the HTML via `file://` URL, waits for `networkidle`.
- Takes a full-page screenshot (PNG) and exports a 16in × 9in PDF.
- Validates that both output files exist and are non-empty before exiting.
- Attaches `console` and `pageerror` listeners so page-level errors appear in subprocess output.
- Exits with code 1 on any failure; `local_builder.py` treats a non-zero exit as a warning.

---

### 7.4 `sample_request.json` — Example Request Payload

**Status: Implemented**

```json
{
  "topic": "RAG Architecture",
  "level": "Beginner to Intermediate",
  "language": "English",
  "output": "Educational Infographic",
  "aspect_ratio": "16:9",
  "model": "qwen3:4b"
}
```

All fields except `topic` are optional. The `model` field is consumed by the n8n workflow's Generate Content node and defaults to `qwen3:4b` if absent.

---

### 7.5 `test_outputs.py` — Automated Test Suite

**Status: Implemented**

A `unittest`-based test suite with nine test cases. The test runner finds the most recent qualifying output folder automatically; tests that require an output folder are skipped (not failed) when none is found.

| Test name | What it checks |
|---|---|
| `test_all_eight_files_exist` | All 8 expected files are present in the output folder |
| `test_all_files_nonempty` | All present files have size > 0 |
| `test_json_valid` | `learning_content.json` parses as a valid JSON dict |
| `test_mermaid_valid` | `architecture.mmd` contains a known Mermaid diagram keyword |
| `test_svg_valid` | `architecture.svg` contains `<svg` and is well-formed XML |
| `test_png_dimensions` | `infographic.png` starts with PNG magic bytes and has non-zero width/height |
| `test_pdf_valid` | `infographic.pdf` starts with `%PDF` |
| `test_missing_asset_warning` | `build()` returns non-empty warnings when mmdc is unavailable |
| `test_rendering_failure_structured_error` | `build()` returns a dict (not an exception) and sets warnings when render.js fails |

The review (`review.md`) confirms: `Ran 9 tests in 2.543s OK` on HEAD commit `5e68a75`.

---

### 7.6 `prompts.md` — Prompt Library

**Status: Implemented (documentation artifact)**

Documents four prompt templates used in the workflow:

1. **Main Ollama learning-content prompt** — the full template with field-by-field output specification.
2. **Gemini illustration prompt template** — style and composition guidance for image generation (manual step).
3. **Technical accuracy review prompt (ChatGPT)** — structured review checklist for generated content.
4. **Canva composition guidance** — layout instructions for the manual Canva infographic step.

---

### 7.7 `start_builder.bat` — Windows Launcher

**Status: Implemented**

A minimal Windows batch file. Changes directory to its own location then runs `python local_builder.py`. Provides a double-clickable alternative to opening a terminal.

---

### 7.8 `.agents/tasks/mvp-output-rendering/` — Agent Task Artefacts

**Status: Implemented (internal tooling)**

Contains artefacts from the AI-assisted development workflow:

- `review.json` — machine-readable review result (`"verdict": "APPROVED"`).
- `review.md` — Pass 2 review document confirming B1 and B2 blockers were resolved.
- `run_pipeline.py` — a one-shot script that calls `build()` directly with `test_payload.json`, bypassing n8n.
- `test_payload.json` — a complete, hardcoded payload (Machine Learning Basics topic) for direct builder testing.

---

## 8. External Dependencies

### Runtime dependencies

| Dependency | Purpose | How to obtain |
|---|---|---|
| Ollama | Runs LLM models locally | https://ollama.com — installer for Windows |
| `qwen3:4b` model | Default content-generation model | `ollama pull qwen3:4b` |
| `qwen2.5:3b` model | Alternative lighter model | `ollama pull qwen2.5:3b` |
| n8n (self-hosted) | Workflow orchestration | `npx n8n` or npm global install |
| Node.js | Required for n8n; optional for rendering | nodejs.org |
| Python 3.10+ | Runs `local_builder.py` | python.org |

### Optional rendering dependencies (devDependencies in `package.json`)

| Dependency | Purpose |
|---|---|
| `@mermaid-js/mermaid-cli` ^12.2.0 | Converts `.mmd` Mermaid source to `architecture.svg` |
| `playwright` ^1.66.0 | Headless Chromium for PNG screenshot and PDF export |

Install with: `npm install` from the project root, then `npx playwright install chromium`.

### Manual workflow dependencies (not automated)

| Tool | Purpose |
|---|---|
| Gemini (web) | Generating illustration images from `illustration_prompts.md` |
| Canva Free | Final infographic layout and export |
| ChatGPT (web) | Optional technical accuracy review using the prompt in `prompts.md` |

---

## 9. Current Implementation Status

| Feature | Status | Notes |
|---|---|---|
| n8n webhook (`/webhook-test/visual-learning-studio`) | ✅ Implemented | Defined in `workflow.json`; must be imported into n8n |
| Ollama content generation (node 2) | ✅ Implemented | Fixed prompt in workflow; model is configurable per request |
| JSON validation node (node 3) | ✅ Implemented | 11 required fields checked; array type checks included |
| Python builder HTTP server (`local_builder.py`) | ✅ Implemented | No external dependencies; binds loopback only |
| `GET /health` endpoint | ✅ Implemented | Returns service name and output path |
| `POST /build` endpoint | ✅ Implemented | Validates request, generates all files, returns structured result |
| `learning_content.json` generation | ✅ Implemented | Full payload serialized to JSON |
| `explanations.md` generation | ✅ Implemented | Markdown document from all content fields |
| `architecture.mmd` generation | ✅ Implemented | Raw Mermaid diagram source written to disk |
| `illustration_prompts.md` generation | ✅ Implemented | Numbered prompt list for Gemini handoff |
| `index.html` generation | ✅ Implemented | Self-contained, inline-CSS 1600×900 px infographic |
| `architecture.svg` generation | ✅ Implemented | Requires Mermaid CLI; three-tier fallback; SVG validity checked |
| `infographic.png` generation | ✅ Implemented | Requires Playwright; validates PNG magic bytes and dimensions |
| `infographic.pdf` generation | ✅ Implemented | Requires Playwright; validates `%PDF` header |
| Automated test suite (9 tests) | ✅ Implemented | `test_outputs.py`; all 9 pass on HEAD |
| Prompt library documentation | ✅ Implemented | `prompts.md` with four templates |
| Windows batch launcher | ✅ Implemented | `start_builder.bat` |
| Mermaid CLI fallback chain | ✅ Implemented | Global → local node_modules → npx |
| Playwright subprocess error handling | ✅ Implemented | Non-zero exit becomes warning; build continues |
| `model` field override in webhook | ✅ Implemented | n8n node 2 reads `$json.body.model`, defaults to `qwen3:4b` |
| Gemini illustration generation | ⚠️ Manual handoff | Prompts saved to file; no API or browser automation |
| Canva layout and export | ⚠️ Manual handoff | User follows guidance in `README.md` and `prompts.md` |
| ChatGPT accuracy review | ⚠️ Manual handoff | Prompt template provided in `prompts.md` |
| Docker / container support | 🔲 Not implemented | README notes host-network considerations only |
| Authentication / API keys | 🔲 Not implemented | Explicitly out of scope; loopback-only binding |
| Web UI | 🔲 Not implemented | Out of scope for MVP |
| Persistent storage / database | 🔲 Not implemented | Out of scope for MVP |
| Multi-language UI | 🔲 Not implemented | Language parameter affects Ollama prompt only |
| n8n workflow activation | 🔲 Requires manual step | `"active": false` in `workflow.json`; must be activated after import |

---

## 10. Known Limitations

1. **LLM output reliability.** The JSON schema is enforced by an n8n validation node, but Ollama may still produce structurally valid JSON with incorrect, shallow, or hallucinated content. No semantic validation is performed. The README explicitly states content should be reviewed before teaching or publication.

2. **Single-request concurrency.** `http.server.HTTPServer` with a single `BaseHTTPRequestHandler` is not multi-threaded. Concurrent `/build` requests will queue and may time out for a slow Ollama inference. This is acceptable for a local developer tool.

3. **LLM generation time.** At `temperature: 0.25`, `qwen3:4b` on a consumer GPU may take 30–120 seconds per request. The n8n HTTP nodes have a 300 s timeout, but n8n itself may display warnings for long-running executions.

4. **Mermaid diagram quality.** The Mermaid source is generated by the LLM. Complex or malformed diagrams may fail to render, producing a `.mmd` file without an SVG. The fallback `<pre>` block in `index.html` preserves the raw source.

5. **Playwright Chromium dependency.** PNG/PDF export requires a full Chromium installation (~300 MB). If unavailable, the pipeline produces the HTML and instructs the user to print-to-PDF manually.

6. **No retry logic.** Neither the n8n nodes nor the Python builder retries on failure. A malformed Ollama response requires re-triggering the entire workflow.

7. **Windows path dependency in `run_pipeline.py`.** The `.agents/tasks/mvp-output-rendering/run_pipeline.py` file contains hardcoded absolute Windows paths and is not portable across machines.

8. **Output folder is gitignored.** The `output/` directory is excluded from version control. Generated artefacts are local only and not shared via git.

9. **Gemini and Canva steps are manual.** The pipeline does not produce final polished infographic images automatically. The Gemini and Canva steps require a human to run them separately.

10. **No input sanitisation beyond HTML escaping.** The `e()` function escapes values for HTML output, but `local_builder.py` does not validate string lengths or character sets beyond what Python's stdlib provides.

---

## 11. Open Questions

1. **n8n workflow import state.** The workflow file is provided as `workflow.json` for manual import. It is unknown whether the workflow has been imported and activated in the developer's running n8n instance, or whether it exists only as a file on disk. The `/health` endpoint of the builder confirms the Python service is running, but there is no programmatic check on n8n workflow state.

2. **Model selection strategy.** The request body supports a `model` field. The relationship between `qwen3:4b` and `qwen2.5:3b` in terms of output quality, latency, and JSON compliance is not documented. No guidance exists on when to prefer one over the other.

3. **Prompt stability.** The Ollama prompt is embedded as a string literal inside `workflow.json` node 2. A change to the prompt requires editing and re-importing the workflow JSON. There is no prompt versioning mechanism.

4. **Versioning of generated output.** Output folders are named by topic slug and timestamp. There is no manifest or index linking requests to outputs. Finding a specific output later requires scanning folder names manually.

5. **Test data determinism.** `test_outputs.py` locates the most recent qualifying output folder automatically. If that folder was generated by a different topic or model run with different content, some structural tests (e.g. `test_mermaid_valid`) might pass on content that was not generated by the current prompt template.

6. **n8n webhook URL after activation.** The README notes the production URL is typically `/webhook/visual-learning-studio`, but this depends on the n8n instance's base path configuration. The exact production URL has not been verified against a live n8n instance.

7. **Ollama service startup.** The README states "Ollama must be running" but notes that `ollama serve` may not need to be called manually if the background service is already active. The exact startup behaviour differs between Ollama installation modes (Windows service vs. manual). This is not fully documented.

8. **Scaling the content schema.** The current schema (11 required top-level fields) is tightly coupled to both the n8n validation node and `local_builder.py`. Adding or renaming a field requires changes in three places: the prompt text in `workflow.json`, the validation code in `workflow.json` node 3, and the rendering code in `local_builder.py`.

---

## 12. Inspection Report and Documentation Gaps

### Files inspected

| File | Inspected |
|---|---|
| `workflow.json` | ✅ Full content read |
| `local_builder.py` | ✅ Full content read |
| `render.js` | ✅ Full content read |
| `package.json` | ✅ Full content read |
| `sample_request.json` | ✅ Full content read |
| `prompts.md` | ✅ Full content read |
| `README.md` | ✅ Full content read |
| `test_outputs.py` | ✅ Full content read |
| `start_builder.bat` | ✅ Full content read |
| `.gitignore` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/review.md` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/review.json` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/run_pipeline.py` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/test_payload.json` | ✅ Full content read |
| `output/` (sample folder listing) | ✅ File inventory of `rag-architecture-20261211-121746` |
| Git log | ✅ Two commits on master |
| n8n runtime state | ❌ Not accessible — n8n is a running service; its internal state (imported workflows, active webhooks) cannot be read from the filesystem |

### Documentation gaps

| Gap | Severity | Notes |
|---|---|---|
| No `docs/` directory existed before Stage 1 | High | Created by this stage |
| n8n workflow activation status undocumented | Medium | Cannot be verified without a live n8n API call |
| Model comparison (qwen3:4b vs qwen2.5:3b) absent | Medium | Performance, latency, and JSON reliability not benchmarked |
| No architecture diagram | Medium | To be addressed in Stage 2 |
| No installation guide | High | To be addressed in Stage 3 |
| No API reference document | Medium | To be addressed in Stage 4 |
| Prompt versioning strategy not defined | Low | Single prompt embedded in workflow JSON |
| Output folder index / manifest absent | Low | No search mechanism beyond filesystem timestamps |
| Docker / container usage path only briefly noted in README | Low | No detailed container setup documented |
| `run_pipeline.py` contains hardcoded paths; no cross-machine guidance | Low | Only usable on the original developer's machine as-is |
| No CHANGELOG or release notes | Low | Two commits; full history is minimal |
