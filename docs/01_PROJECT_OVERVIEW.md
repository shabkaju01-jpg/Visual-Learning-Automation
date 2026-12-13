# Visual Learning Automation Studio — MVP Project Overview

**Document version:** Stage 1 — Repository Inspection, refreshed for Phase 0 corrections  
**Branch inspected:** phase/0-corrections  
**Commits inspected:** `9b197f4`, `b4172e4` (HEAD)  
**Inspection date:** 2026-12-11; refreshed 2026-12-12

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
│       ├── mvp-output-rendering/
│       │   ├── review.json           # Automated review result (APPROVED)
│       │   ├── review.md            # Detailed review report (Pass 2)
│       │   ├── run_pipeline.py      # One-shot pipeline runner for manual testing
│       │   └── test_payload.json     # Minimal valid payload for testing
│       └── phase0-corrections/       # Phase 0 test evidence logs and review documents
├── automation/                      # Development-review automation (scripts, tests, gitignored run state)
├── docs/                             # Documentation
│   ├── 01_PROJECT_OVERVIEW.md        # This document
│   └── phase0/
│       └── test_execution_report.md  # Phase 0 corrections test report
├── node_modules/                     # npm devDependencies (gitignored)
├── output/                           # Generated output folders (gitignored)
├── local_builder.py                  # Python HTTP builder service
├── package.json                      # Node.js devDependencies definition
├── package-lock.json                 # Locked npm dependency tree
├── prompts.md                        # Prompt library (Ollama, Gemini, Canva, review)
├── README.md                         # Quick-start and troubleshooting guide (project root)
├── render.js                         # Playwright-based PNG/PDF renderer
├── sample_request.json               # Example POST body for testing
├── start_builder.bat                 # Windows batch launcher for local_builder.py
├── test_outputs.py                   # Output artifact validation suite (22 tests)
├── test_regression.py                # Builder endpoint and validation regression suite (33 tests)
└── workflow.json                     # n8n workflow definition (importable)
```

**Output folder naming convention:** `output/<slugified-topic>-<YYYYMMDD-HHMMSS>-<hex6>/`, where the final segment is the first six hex characters of the build's UUID execution ID, so two builds for the same topic never share a folder even within the same second.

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
| POST | `/build` | Accepts a JSON body ≤ 2 MB, validates it, calls `build()`, and returns the result. Returns HTTP 400 with `{"status": "error", "error": "Validation failed", "details": [{"field": ..., "issue": ...}]}` for invalid payloads, or `{"status": "error", "error": "<message>"}` for any other exception. |
| POST | `/review/collect` | Runs the automation artifact collector for a given `phase_id` / `execution_id` (both required; missing values return HTTP 400 `{"status": "error"}`). Returns the collected manifest JSON. Body limit 1 MB. |
| POST | `/review/analyze` | Runs the automation review client and decision engine for a given `phase_id` / `execution_id`. Runs in dry-run mode unless `REVIEW_LIVE_MODE=1` is set in the builder's environment. Body limit 1 MB. |
| Any | Any other path | Returns HTTP 404. |

**Key functions:**

- `slug(s)` — converts a topic string to a safe filesystem name (alphanumeric and hyphens, max 70 chars).
- `e(s)` — HTML-escapes a value; used throughout `make_html`.
- `validate_request(p)` — strict request validation (Phase 0 Fix 3). Checks that the body is a JSON object, that `topic` is a non-blank string of at most 200 characters, that `content` is an object, that the six required content strings are present, non-blank, and within their length caps (300–5000 characters), and that the five content arrays (`key_concepts`, `workflow_steps`, `takeaways`, `interview_questions`, `illustration_prompts`) are lists of 1–10 items with non-blank nested `title`/`explanation`/`description` fields and string members. Returns a list of `{"field", "issue"}` details; an empty list means the payload is valid.
- `make_html(p, folder)` — generates a self-contained HTML infographic page. Uses `architecture.svg` if present on disk; falls back to a `<pre>` block of the raw Mermaid source. The page targets a 1600 × 900 px canvas (16:9) with inline CSS.
- `_validate_svg(folder, r)` — validates the generated SVG: existence, non-zero size, `<svg` bytes, and a closing or self-closing marker. An invalid file is deleted and reported as a failure.
- `_artifact_entry(folder, filename, error)` — builds a manifest entry (`status`, `size_bytes`, `error`) for one artifact; an existing file must be non-zero to be recorded `ok`.
- `build(p)` — the main processing function. Validates the request, creates a unique output folder (`<slug>-<timestamp>-<hex6>`) under `output/`, writes all source files, runs the Mermaid CLI, writes `index.html`, optionally runs `render.js` for PNG and PDF as two separately tracked outcomes, classifies the rendering mode, and writes `build_manifest.json`. Returns a structured result dict.

**Mermaid CLI resolution (three-tier fallback, project-local install preferred):**
1. `ROOT/node_modules/.bin/mmdc.cmd` or `mmdc` — local npm installation (preferred, avoids stale global installs).
2. `shutil.which("mmdc")` — global installation.
3. `npx mmdc` — if `npx` is available on PATH.

If none resolves, the `.mmd` source file is preserved, `architecture.svg` is listed in `missing_artifacts`, and a dependency hint is added. When mmdc runs, the builder pins `PUPPETEER_EXECUTABLE_PATH` to the newest Playwright-managed Chromium unless the user has already set it, so Puppeteer-backed SVG rendering works even when Puppeteer's own Chrome cache is unusable.

**SVG validation:** after generation, checks that the file exists, is non-empty, contains `<svg` bytes, and carries a closing or self-closing marker; an invalid file is deleted so it is never reported as a produced artifact.

**Playwright rendering:** invoked only when `node` is on PATH and `ROOT/node_modules/playwright` exists. Calls `render.js` as a subprocess with three path arguments. PNG and PDF are tracked as separate outcomes: a valid PNG with a missing or zero-byte PDF leaves the PNG in `files` and reports only the PDF as missing. Any failure adds a warning and a manifest error and does not abort the build.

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
  "execution_id": "UUID identifying this build",
  "folder": "absolute path to output folder",
  "files": ["list of generated filenames, ending with build_manifest.json"],
  "rendered": {
    "architecture_svg": true | false,
    "infographic_png": true | false,
    "infographic_pdf": true | false
  },
  "warnings": ["list of warning strings, empty on clean run"],
  "missing_artifacts": ["rendered artifacts that were not produced"],
  "dependency_hints": ["install/run suggestions for missing tools"],
  "rendering_mode": "full" | "degraded" | "source_only"
}
```

`status` is `"completed"` only in full mode with no warnings; any warning or a degraded/source-only mode yields `"completed_with_warnings"`.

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

### 7.5 `test_outputs.py` and `test_regression.py` — Automated Test Suites

**Status: Implemented**

Two `unittest`-based suites cover the builder end to end. They were both run against the live builder during the Phase 0 corrections (see `docs/phase0/test_execution_report.md` for the verbatim logs).

**`test_outputs.py` — 22 tests, all passing (`Ran 22 tests in 10.399s — OK`, no skips).** It performs a fresh in-process build and validates every artifact type plus the degraded contracts:

| Test group | What it checks |
|---|---|
| `TestOutputFiles` (9 tests) | The output folder's files exist and are non-empty; `learning_content.json` parses as JSON; `architecture.mmd` contains a known Mermaid keyword; `architecture.svg` contains `<svg` and parses as well-formed XML; `infographic.png` starts with PNG magic bytes and has non-zero IHDR width/height; `infographic.pdf` starts with `%PDF` |
| `TestBuildArtifactsAndManifest` (11 tests) | Per-artifact checks for HTML, JSON, Mermaid source, SVG (when present), PNG magic and PDF header (when present); `build_manifest.json` exists, is listed in the response `files`, and carries the required fields with an empty `errors` array in full mode; the output folder name carries the six-hex-character execution suffix; rendered artifacts match the reported rendering mode; source artifacts exist and are non-empty |
| `TestForcedDegradedModes` (2 tests) | Forced `source_only` build (no mmdc, no Playwright) asserting `completed_with_warnings`, the exact three-artifact `missing_artifacts` set, dependency hints, failed manifest entries, and the manifest `errors` array; and a partial-Playwright build (valid PNG, zero-byte PDF) asserting that only the PDF is reported missing while the PNG stays in `files` and records `ok` with a positive size |
| Failure-injection tests | `test_missing_asset_warning` (mmdc forced unavailable) and `test_rendering_failure_structured_error` (render.js failure) assert the full degraded contract: warnings, missing-artifact reporting, hints, and failed manifest entries with error strings |

The tool-resolver and render-subprocess seams are patched for the degraded tests, so those contracts are asserted deterministically regardless of the host toolchain.

**`test_regression.py` — 33 tests, all passing (`Ran 33 tests in 77.197s — OK`).** It exercises the HTTP contracts against the running builder: `/health` response fields; `/build` success shape (including `execution_id`, `rendering_mode`, `missing_artifacts`, and `dependency_hints`), unique output folders for consecutive builds, the `<slug>-<YYYYMMDD-HHMMSS>-<hex6>` folder-name pattern, HTTP 400 validation errors with structured `details` (including whitespace-only `topic` and `content.title`), direct `validate_request()` unit cases (missing/oversized topic, non-list `key_concepts`, empty and whitespace-only titles, whitespace-only nested concept and takeaway members, more than ten key concepts), and `/review/collect` plus `/review/analyze` smoke tests (400 on missing IDs, manifest JSON collection, dry-run decision JSON).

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

A sibling directory, `.agents/tasks/phase0-corrections/`, holds the Phase 0 correction evidence: the three verbatim test logs (`test-outputs-log.txt`, `test-regression-log.txt`, `test-full-cycle-log.txt`) and the independent review documents (`review.json`, `review.md`, verdict APPROVED with three minor non-blocking findings).

### 7.9 `automation/` and `docs/phase0/` — Development Review Automation and Phase 0 Evidence

**Status: Implemented (internal tooling)**

- `automation/` — the development-review automation added for the Kiro → GitHub → ChatGPT review loop: scripts for phase-completion detection, artifact collection, review-client and review-engine decision handling, plus `automation/tests/test_full_cycle.py`, which drives a full simulated review cycle. Its run state (`.logs/`, `.artifacts/`, `.phase_status/`) is gitignored. The builder exposes it over loopback via `/review/collect` and `/review/analyze`, dry-run by default (`REVIEW_LIVE_MODE`).
- `automation/tests/test_full_cycle.py` — the end-to-end cycle test; its latest run reported 18 PASS / 0 FAIL (phase completion, artifact collection fixture, CHANGES_REQUIRED decision with a correction task, corrections-complete revalidation, APPROVED round 2, and two-round review history).
- `docs/phase0/test_execution_report.md` — the Phase 0 corrections test report: dependency restoration steps, the three test-suite results, and full-mode build evidence listing the nine files written per build with sizes.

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
| `POST /build` endpoint | ✅ Implemented | Strict payload validation with structured `details` on HTTP 400; generates all files; returns mode-aware structured result |
| `POST /review/collect` and `/review/analyze` endpoints | ✅ Implemented | Loopback-only bridges to the development-review automation scripts; dry-run unless `REVIEW_LIVE_MODE=1` |
| `learning_content.json` generation | ✅ Implemented | Full payload serialized to JSON |
| `explanations.md` generation | ✅ Implemented | Markdown document from all content fields |
| `architecture.mmd` generation | ✅ Implemented | Raw Mermaid diagram source written to disk |
| `illustration_prompts.md` generation | ✅ Implemented | Numbered prompt list for Gemini handoff |
| `index.html` generation | ✅ Implemented | Self-contained, inline-CSS 1600×900 px infographic |
| Strict request validation | ✅ Implemented | Types, required and blank-after-strip values, array shapes and item counts, nested object fields, and length caps enforced before any file is written |
| Rendering modes (`full` / `degraded` / `source_only`) | ✅ Implemented | Per-artifact SVG/PNG/PDF outcome tracking; a build is `completed` only when all rendered artifacts exist non-empty |
| Unique output directories | ✅ Implemented | `<slug>-<YYYYMMDD-HHMMSS>-<hex6>` folder names keyed to a UUID execution ID |
| Per-build manifest | ✅ Implemented | `build_manifest.json` records execution ID, topic, UTC timestamp, rendering mode, per-artifact status/size/error, warnings, and an `errors` array |
| `architecture.svg` generation | ✅ Implemented | Requires Mermaid CLI; project-local install preferred; SVG validity checked and invalid files removed |
| `infographic.png` generation | ✅ Implemented | Requires Playwright; PNG magic bytes and IHDR dimensions validated by the test suite |
| `infographic.pdf` generation | ✅ Implemented | Requires Playwright; `%PDF` header validated by the test suite |
| Output artifact test suite (`test_outputs.py`) | ✅ Implemented | 22 tests, all passing on the corrections branch |
| Builder regression suite (`test_regression.py`) | ✅ Implemented | 33 tests, all passing against the live builder |
| Automation review-cycle test | ✅ Implemented | 18 checks PASS, covering the simulated CHANGES_REQUIRED → APPROVED cycle |
| Prompt library documentation | ✅ Implemented | `prompts.md` with four templates |
| Windows batch launcher | ✅ Implemented | `start_builder.bat` |
| Mermaid CLI fallback chain | ✅ Implemented | Project-local node_modules → global → npx |
| Playwright subprocess error handling | ✅ Implemented | Non-zero exit becomes a warning and a manifest error entry; PNG and PDF outcomes tracked separately; build continues |
| `model` field override in webhook | ✅ Implemented | n8n node 2 reads `$json.body.model`, defaults to `qwen3:4b` |
| Gemini illustration generation | ✅ Implemented (Phase 1) | `image_generation/` package; `GeminiImageProvider`; optional — requires `GEMINI_API_KEY` and paid tier |
| Manual image upload (`image_provider=manual`) | ✅ Implemented (Phase 1) | `ManualImageProvider`; accepts base64 images in `/build` request; always available |
| Image generation provider architecture | ✅ Implemented (Phase 1) | `ImageGenerationProvider` Protocol; `GeminiImageProvider`, `ManualImageProvider`, `NullImageProvider` |
| Image byte validation (magic bytes, size, dimensions) | ✅ Implemented (Phase 1) | `ImageValidationService` — JPEG/PNG magic bytes, ≥4096 bytes, ≥128×128 px |
| Image generation metadata (`image_generation_metadata.json`) | ✅ Implemented (Phase 1) | `ImageMetadataRepository` — atomic write; records mode, model, per-image results |
| `image_generation_mode` in `/build` response | ✅ Implemented (Phase 1) | Five values: `gemini`, `manual`, `skipped`, `partial`, `failed`; omitted for no-provider requests |
| `image_generation_reason` in `/build` response | ✅ Implemented (Phase 1) | Companion field for `mode=skipped`; values: `no_api_key`, `api_billing_required`, `dependency_missing` |
| HTML `<img>` embedding for illustration images | ✅ Implemented (Phase 1) | `make_html()` + `_render_illustration()` helper; text-card fallback for failed/absent images |
| Phase 1 unit test suite | ✅ Implemented (Phase 1) | `tests/phase1/` — 45 passed, 22 skipped (require live builder), 0 failed |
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

4. **Mermaid diagram quality.** The Mermaid source is generated by the LLM. Complex or malformed diagrams may fail to render, producing a `.mmd` file without an SVG. The fallback `<pre>` block in `index.html` preserves the raw source, and the missing SVG is reported in `missing_artifacts` and the build manifest.

5. **Playwright Chromium dependency.** PNG/PDF export requires a full Chromium installation (~300 MB). If unavailable, the pipeline produces the HTML and instructs the user to print-to-PDF manually.

6. **No retry logic.** Neither the n8n nodes nor the Python builder retries on failure. A malformed Ollama response requires re-triggering the entire workflow.

7. **Windows path dependency in `run_pipeline.py`.** The `.agents/tasks/mvp-output-rendering/run_pipeline.py` file contains hardcoded absolute Windows paths and is not portable across machines.

8. **Output folder is gitignored.** The `output/` directory is excluded from version control. Generated artefacts are local only and not shared via git.

9. **Gemini and Canva steps are manual.** The pipeline does not produce final polished infographic images automatically. The Gemini and Canva steps require a human to run them separately.

10. **Validation is structural only.** `validate_request()` enforces types, required and non-blank values, array shapes, item counts, nesting, and length caps, and HTML output is escaped — but no semantic or factual validation of the LLM content is performed, and character sets beyond length are unrestricted.

11. **Dependency hints conflate missing tools with failing tools.** When a rendered artifact is missing, an install hint is appended even if the tool resolved and then failed; the per-artifact error in `build_manifest.json` carries the real failure message.

12. **SVG structural validation is substring-based.** `_validate_svg()` checks for `<svg` plus a closing or self-closing marker rather than performing an XML parse, so a truncated SVG containing a self-closing element can pass the builder gate. The test suite's `xml.etree` parse is stricter.

13. **Endpoint smoke tests leave fixture output behind.** The regression suite seeds an automation artifacts fixture and writes real partial-output folders during failure-injection tests; repeated runs accumulate directories under `output/` and `automation/.artifacts/`.

---

## 11. Open Questions

1. **n8n workflow import state.** The workflow file is provided as `workflow.json` for manual import. It is unknown whether the workflow has been imported and activated in the developer's running n8n instance, or whether it exists only as a file on disk. The `/health` endpoint of the builder confirms the Python service is running, but there is no programmatic check on n8n workflow state.

2. **Model selection strategy.** The request body supports a `model` field. The relationship between `qwen3:4b` and `qwen2.5:3b` in terms of output quality, latency, and JSON compliance is not documented. No guidance exists on when to prefer one over the other.

3. **Prompt stability.** The Ollama prompt is embedded as a string literal inside `workflow.json` node 2. A change to the prompt requires editing and re-importing the workflow JSON. There is no prompt versioning mechanism.

4. **Cross-request output index.** Each build writes its own `build_manifest.json` recording execution ID, topic, timestamp, rendering mode, and per-artifact statuses, but no index spans all builds; finding a specific output still requires scanning folder names.

5. **Test data determinism.** `test_outputs.py` performs a fresh in-process build, so its artifact assertions always target output produced by the current builder; the legacy folder-scanning assertions could still observe an older folder if the fresh build fails, in which case the suite fails rather than passing silently.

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
| `test_regression.py` | ✅ Full content read |
| `automation/` (scripts and tests) | ✅ Content read during Phase 0 review |
| `.agents/tasks/phase0-corrections/` (test logs, review documents) | ✅ Full content read |
| `start_builder.bat` | ✅ Full content read |
| `.gitignore` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/review.md` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/review.json` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/run_pipeline.py` | ✅ Full content read |
| `.agents/tasks/mvp-output-rendering/test_payload.json` | ✅ Full content read |
| `output/` (sample folder listing) | ✅ File inventory of full-mode build folders, e.g. `regression-test-topic-20261212-093018-4b68c0` |
| Git log | ✅ History through the Phase 0 corrections commits (`9b197f4`, `b4172e4`) on `phase/0-corrections` |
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
| Output folder index absent (per-build manifest exists) | Low | Each build writes `build_manifest.json`; no cross-request index exists yet |
| Docker / container usage path only briefly noted in README | Low | No detailed container setup documented |
| `run_pipeline.py` contains hardcoded paths; no cross-machine guidance | Low | Only usable on the original developer's machine as-is |
| No CHANGELOG or release notes | Low | Two commits; full history is minimal |
