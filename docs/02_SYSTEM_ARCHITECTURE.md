# Visual Learning Automation Studio — System Architecture

**Document version:** Stage 2 — System Architecture, refreshed for Phase 0 corrections  
**Branch:** phase/0-corrections  
**Source commits:** `9b197f4`, `b4172e4` (HEAD)  
**Authored:** 2026-12-11; refreshed 2026-12-12

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [System Context Diagram](#2-system-context-diagram)
3. [Component Architecture](#3-component-architecture)
4. [Component Diagram](#4-component-diagram)
5. [n8n Orchestration Workflow](#5-n8n-orchestration-workflow)
6. [Python Local Builder Architecture](#6-python-local-builder-architecture)
7. [Ollama Integration](#7-ollama-integration)
8. [Request Processing Lifecycle](#8-request-processing-lifecycle)
9. [Request Processing Sequence Diagram](#9-request-processing-sequence-diagram)
10. [Data Flow Between Components](#10-data-flow-between-components)
11. [Data Flow Diagram](#11-data-flow-diagram)
12. [Error Handling and Retry Mechanisms](#12-error-handling-and-retry-mechanisms)
13. [Error Handling Flowchart](#13-error-handling-flowchart)
14. [Logging and Monitoring](#14-logging-and-monitoring)
15. [Security Considerations](#15-security-considerations)
16. [Implemented vs. Planned Architecture Summary](#16-implemented-vs-planned-architecture-summary)

---

## 1. Architecture Overview

VLAS is a **single-machine, loopback-only pipeline** composed of three independently running processes:

| Process | Technology | Binds on |
|---|---|---|
| Workflow orchestrator | n8n 1.123.106 | `localhost:5678` |
| LLM inference server | Ollama | `127.0.0.1:11434` |
| File-generation service | Python `local_builder.py` | `127.0.0.1:8765` |

A client (browser, `curl`, Postman, or n8n's built-in test runner) sends one HTTP POST to the n8n webhook. n8n owns the orchestration loop: it calls Ollama to generate structured JSON content, validates that JSON in an inline JavaScript node, then hands the validated payload to the Python builder. The Python builder writes all output files to a local `output/` folder and returns a structured result back through n8n to the original caller.

No cloud services, no authentication surface, and no persistent database are involved in the current implementation. All traffic stays within the loopback interface.

### Architecture style

The pipeline follows a **synchronous, request-scoped, fan-in/fan-out** pattern:

- One incoming request triggers one complete execution.
- Each node in n8n completes before the next begins (sequential, not parallel).
- The final response is the builder's JSON response relayed verbatim to the caller.
- All generated artefacts are written to disk; no data is returned in-memory between Python and the caller.

---

## 2. System Context Diagram

The diagram shows all actors and external systems that interact with VLAS. Components within the dashed boundary run on the developer's local machine.

```mermaid
C4Context
    title System Context — Visual Learning Automation Studio

    Person(user, "Developer / Educator", "Sends a topic POST request and receives a learning package")

    System_Boundary(vlas, "Local Developer Machine") {
        System(n8n, "n8n Workflow Engine", "Orchestrates the pipeline: webhook → Ollama → validation → builder")
        System(ollama, "Ollama LLM Service", "Runs qwen3:4b or qwen2.5:3b locally to generate structured JSON content")
        System(builder, "Python Local Builder", "Writes output files and optionally renders SVG, PNG and PDF")
        SystemDb(output, "output/ directory", "Timestamped folders containing learning_content.json, explanations.md, index.html and optional rendered assets")
    }

    System_Ext(mermaid_cli, "Mermaid CLI (optional)", "mmdc — converts Mermaid source to SVG")
    System_Ext(playwright, "Playwright / Chromium (optional)", "Headless browser for PNG screenshot and PDF export")
    System_Ext(gemini, "Gemini Web (manual)", "Human-driven image generation from illustration prompts")
    System_Ext(canva, "Canva Free (manual)", "Human-driven infographic layout and final export")

    Rel(user, n8n, "POST /webhook-test/visual-learning-studio", "HTTP JSON")
    Rel(n8n, ollama, "POST /api/generate", "HTTP JSON — prompt + model config")
    Rel(n8n, builder, "POST /build", "HTTP JSON — validated content payload")
    Rel(builder, mermaid_cli, "subprocess: mmdc -i .mmd -o .svg", "CLI")
    Rel(builder, playwright, "subprocess: node render.js", "CLI")
    Rel(builder, output, "writes files", "filesystem")
    Rel(n8n, user, "Returns builder JSON response", "HTTP JSON")
    Rel(user, gemini, "Pastes illustration prompts manually", "browser")
    Rel(user, canva, "Uploads assets manually", "browser")
```

### Actor responsibilities

| Actor | Role |
|---|---|
| Developer / Educator | Triggers the pipeline with a topic and optional parameters; reviews generated content before publication |
| n8n Workflow Engine | Sole orchestrator; holds the prompt template, owns the validation logic, routes data between Ollama and the builder |
| Ollama LLM Service | Runs inference locally; returns a JSON string in the `response` field of its HTTP response |
| Python Local Builder | Consumes the validated payload; writes all output files; optionally invokes Mermaid CLI and Playwright |
| output/ directory | Persistence layer; each request produces one timestamped folder |
| Mermaid CLI | Optional; converts `.mmd` Mermaid source to `architecture.svg` |
| Playwright / Chromium | Optional; screenshots `index.html` to `infographic.png` and exports `infographic.pdf` |
| Gemini Web | Manual step; not automated; produces illustration images from `illustration_prompts.md` |
| Canva Free | Manual step; not automated; produces the final polished infographic layout |

---

## 3. Component Architecture

The system contains four first-class software components. The diagram below shows them and their dependencies.

### 3.1 Topic Webhook (n8n node 1)

**Type:** `n8n-nodes-base.webhook` v2.1  
**Status: Implemented**

Listens for `POST` requests on:
- **Test URL:** `http://localhost:5678/webhook-test/visual-learning-studio` (used while workflow is inactive or in test mode)
- **Production URL:** `http://localhost:5678/webhook/visual-learning-studio` (used when workflow is activated)

The node's `responseMode` is set to `lastNode`, which means n8n will not return a response to the caller until the final node in the chain completes. The caller therefore receives the Python builder's JSON response directly.

The node passes the entire raw `body` object downstream without modification.

**Input:** HTTP POST with JSON body  
**Output:** `$json.body` — the raw request body passed to the next node

---

### 3.2 Generate Content — Ollama (n8n node 2)

**Type:** `n8n-nodes-base.httpRequest` v4.2  
**Status: Implemented**

Constructs an Ollama API request and sends it to `http://127.0.0.1:11434/api/generate`.

Key request parameters (from `workflow.json`):

| Parameter | Value |
|---|---|
| `model` | `$json.body.model` or `qwen3:4b` (default) |
| `format` | `"json"` — Ollama's native JSON mode |
| `stream` | `false` — full response in one HTTP reply |
| `temperature` | `0.25` — low temperature for structured, deterministic output |
| Timeout | 300,000 ms (5 minutes) |

The prompt template is embedded as a JavaScript expression inside the node's `jsonBody`. It injects `topic`, `level`, and `language` from the original request body and instructs the model to return a strict JSON schema with 11 named fields.

**Input:** `$json.body.model`, `$json.body.topic`, `$json.body.level`, `$json.body.language`  
**Output:** Ollama HTTP response object; the generated content is in `$json.response` (a JSON string)

---

### 3.3 Parse and Validate JSON (n8n node 3)

**Type:** `n8n-nodes-base.code` v2 (JavaScript)  
**Status: Implemented**

Inline JavaScript code node that:

1. Extracts `$input.first().json.response` (the Ollama response string).
2. Throws if the field is missing or not a string.
3. Calls `JSON.parse()` and throws a descriptive error if parsing fails.
4. Checks all 11 required fields exist and are non-null: `title`, `subtitle`, `learning_objective`, `introduction`, `key_concepts`, `workflow_steps`, `real_world_example`, `takeaways`, `interview_questions`, `mermaid_diagram`, `illustration_prompts`.
5. Checks that five fields are arrays: `key_concepts`, `workflow_steps`, `takeaways`, `interview_questions`, `illustration_prompts`.
6. Reconstructs the original request fields (`topic`, `level`, `language`, `output`, `aspect_ratio`) from the Topic Webhook node using `$('Topic Webhook').first().json.body`.
7. Returns a single item combining the request metadata with the parsed `content` object.

Errors thrown by this node surface directly to the webhook caller as n8n execution errors.

**Input:** Ollama HTTP response (`$input.first().json.response`)  
**Output:** `{topic, level, language, output, aspect_ratio, content: {...}}` — the validated payload

---

### 3.4 Build Local Learning Package (n8n node 4)

**Type:** `n8n-nodes-base.httpRequest` v4.2  
**Status: Implemented**

Posts the validated payload (`$json`) to `http://127.0.0.1:8765/build`.

| Parameter | Value |
|---|---|
| Method | POST |
| URL | `http://127.0.0.1:8765/build` |
| Body | `={{ $json }}` — entire validated payload |
| Timeout | 300,000 ms (5 minutes) |

Because `responseMode` on node 1 is `lastNode`, the HTTP response from the Python builder is returned verbatim to the original webhook caller.

**Input:** Validated content payload  
**Output:** Python builder's JSON response (`{status, folder, files, rendered, warnings}`)

---

### 3.5 Python Local Builder (`local_builder.py`)

**Status: Implemented**

A minimal `http.server.HTTPServer` with a single `BaseHTTPRequestHandler`. No third-party Python packages are required.

**Server binding:** `127.0.0.1:8765` (loopback only)

**Endpoints:**

| Method | Path | Handler |
|---|---|---|
| `GET` | `/health` | Returns `{"status": "ok", "service": "vlas-builder", "output": "<path>"}` |
| `POST` | `/build` | Validates the payload, calls `build(payload)`, returns the result or a structured error |
| `POST` | `/review/collect` | Runs the automation artifact collector for the given `phase_id`/`execution_id` (1 MB body cap; HTTP 400 when either ID is missing) |
| `POST` | `/review/analyze` | Runs the automation review client and decision engine; dry-run unless `REVIEW_LIVE_MODE=1` (1 MB body cap; HTTP 400 when either ID is missing) |
| Any | Any other path | Returns HTTP 404 |

**Key internal functions:**

| Function | Responsibility |
|---|---|
| `slug(s)` | Converts topic string to safe filesystem name (alphanumeric + hyphens, max 70 chars) |
| `validate_request(p)` | Strict payload validation: object shape, non-blank strings with length caps, list-of-object array fields with 1–10 items, nested field checks. Returns a list of `{"field", "issue"}` details |
| `e(s)` | HTML-escapes a value using Python's `html.escape`; used in all HTML output |
| `make_html(p, folder)` | Builds a self-contained 1600×900 px HTML infographic. Uses `architecture.svg` if present on disk; falls back to a `<pre>` block of raw Mermaid source |
| `_resolve_mmdc()` / `_resolve_playwright()` | Resolve the rendering tools at call time (project-local mmdc preferred; Playwright requires node plus the local `node_modules/playwright`) |
| `_validate_svg(folder, r)` | Validates the generated SVG (existence, non-zero size, `<svg` bytes, closing/self-closing marker) and deletes an invalid file |
| `_artifact_entry(folder, filename, error)` | Produces one manifest entry (`status`, `size_bytes`, `error`); a file must be non-zero to be `ok` |
| `build(p)` | Main processing function: validates the payload, creates a unique output folder, writes all source files, renders SVG/PNG/PDF, classifies the rendering mode, writes the build manifest, returns the structured result dict |
| `H.do_GET` | Handles health-check requests |
| `H.do_POST` | Reads body (1 byte – 2 MB limit for `/build`), delegates to `build()` or the review handlers, catches all exceptions and maps them to HTTP 400 |
| `H.log_message` | Prefixes all HTTP log lines with `[builder]` |

---

### 3.6 Playwright Renderer (`render.js`)

**Status: Implemented (optional dependency)**

A standalone Node.js script invoked as a subprocess by `local_builder.py`. Requires Playwright and Chromium to be installed (`npm install` + `npx playwright install chromium`).

**Arguments:** `<html_path> <png_path> <pdf_path>`

**Behaviour:**
- Launches Chromium headless at 1600 × 900 px viewport.
- Loads `index.html` via `file://` URL; waits for `networkidle` (up to 30 s).
- Waits an additional 500 ms to allow any in-page rendering to settle.
- Takes a full-page PNG screenshot.
- Exports a 16in × 9in PDF with background graphics, zero margins.
- Validates both output files exist and have non-zero size.
- Exits with code 1 on any failure; `local_builder.py` treats this as a warning, not an abort.

---

## 4. Component Diagram

```mermaid
graph TB
    subgraph Client["Client (Browser / curl / Postman)"]
        REQ[HTTP POST Request]
    end

    subgraph n8n["n8n Workflow Engine :5678"]
        WH["Node 1: Topic Webhook<br/>webhook v2.1<br/>POST /webhook-test/visual-learning-studio<br/>responseMode: lastNode"]
        OL["Node 2: Generate Content — Ollama<br/>httpRequest v4.2<br/>POST http://127.0.0.1:11434/api/generate<br/>model: qwen3:4b (default)<br/>temperature: 0.25, format: json"]
        VAL["Node 3: Parse and Validate JSON<br/>code v2 (JavaScript)<br/>JSON.parse + 11-field schema check<br/>array type validation"]
        BLD["Node 4: Build Local Learning Package<br/>httpRequest v4.2<br/>POST http://127.0.0.1:8765/build"]
    end

    subgraph ollama_svc["Ollama Service :11434"]
        OAPI["/api/generate endpoint"]
        Q3["qwen3:4b model (default)"]
        Q2["qwen2.5:3b model (alternative)"]
    end

    subgraph builder_svc["Python Local Builder :8765"]
        HEALTH["GET /health"]
        BUILD["POST /build"]
        SLUG["slug() — safe folder name"]
        MAKE_HTML["make_html() — HTML infographic"]
        BUILD_FN["build() — main processor"]
        subgraph mmdc_tier["Mermaid CLI Resolution (3-tier)"]
            MMDC1["1. shutil.which('mmdc') — global"]
            MMDC2["2. node_modules/.bin/mmdc.cmd — local npm"]
            MMDC3["3. npx mmdc — if npx available"]
        end
    end

    subgraph render_svc["render.js (Node.js subprocess)"]
        CHROME["Chromium headless 1600×900"]
        PNG_OUT["PNG screenshot"]
        PDF_OUT["PDF export"]
    end

    subgraph output_fs["output/ (filesystem)"]
        FOLDER["&lt;slug&gt;-&lt;YYYYMMDD-HHMMSS&gt;/"]
        F1["learning_content.json"]
        F2["explanations.md"]
        F3["architecture.mmd"]
        F4["illustration_prompts.md"]
        F5["architecture.svg (optional)"]
        F6["index.html"]
        F7["infographic.png (optional)"]
        F8["infographic.pdf (optional)"]
    end

    REQ -->|HTTP POST JSON| WH
    WH -->|$json.body| OL
    OL -->|HTTP POST /api/generate| OAPI
    OAPI --> Q3
    OAPI --> Q2
    OAPI -->|{response: '...' JSON string}| VAL
    VAL -->|{topic, level, language, output, aspect_ratio, content}| BLD
    BLD -->|HTTP POST /build| BUILD
    BUILD --> BUILD_FN
    BUILD_FN --> SLUG
    BUILD_FN --> MAKE_HTML
    BUILD_FN --> mmdc_tier
    BUILD_FN -->|subprocess| render_svc
    BUILD_FN --> FOLDER
    FOLDER --> F1
    FOLDER --> F2
    FOLDER --> F3
    FOLDER --> F4
    FOLDER --> F5
    FOLDER --> F6
    FOLDER --> F7
    FOLDER --> F8
    BLD -->|{status, folder, files, rendered, warnings}| WH
    WH -->|HTTP response| REQ
```

**Component responsibilities summary:**

| Component | Responsibility |
|---|---|
| Client | Provides the topic and optional parameters; receives the structured result |
| Node 1: Topic Webhook | Entry point; holds the caller connection open until the pipeline finishes |
| Node 2: Generate Content | Formats the Ollama prompt; handles model selection; sets inference parameters |
| Node 3: Parse and Validate JSON | Schema enforcement gate; prevents malformed content reaching the builder |
| Node 4: Build Local Learning Package | Relay node; sends validated payload to the Python service and passes its response back |
| Ollama Service | Local LLM inference; produces the content JSON |
| Python Local Builder | File writer; HTML generator; subprocess orchestrator for rendering tools |
| render.js | Headless rendering; produces pixel-perfect PNG and PDF from the HTML infographic |
| output/ directory | Only persistence layer in the MVP |

---

## Phase 1 Addition: Image Generation Subsystem

Phase 1 adds an optional `image_generation/` Python package that integrates into `local_builder.py` between the Mermaid SVG step and `make_html()`.

### Extended pipeline with image generation

```
Topic → n8n → Ollama → Validated JSON
  → local_builder.py:
      1. Write source files (JSON, MD, Mermaid)
      2. Run Mermaid CLI → architecture.svg
      3. [NEW] ImageGenerationService.run() → illustration_N.jpg/png (optional)
      4. make_html() → index.html (embeds <img> tags or text-prompt cards)
      5. Run render.js → infographic.png + infographic.pdf
      6. Write build_manifest.json
  → HTTP response (with image_generation_mode if images were requested)
```

### Image generation package structure

```
image_generation/
├── __init__.py               # re-exports ImageGenerationService
├── config.py                 # ImageGenerationConfig frozen dataclass; reads env vars
├── constants.py              # acceptance-tested log message constants
├── exceptions.py             # domain exception hierarchy rooted at ImageGenerationError
├── validation.py             # ImageValidationService (magic bytes, size, dimensions)
├── metadata.py               # ImageMetadataRepository (atomic JSON write)
├── service.py                # ImageGenerationService (orchestrator)
└── providers/
    ├── base.py               # ImageGenerationProvider Protocol
    ├── gemini.py             # GeminiImageProvider (google-genai SDK, lazy import)
    ├── manual.py             # ManualImageProvider (base64 upload)
    └── null_provider.py      # NullImageProvider (test-only)
```

### Provider selection flowchart

```
image_provider field in request
      │
      ├── absent or "none"  →  short-circuit; no provider constructed; backward compat preserved
      │
      ├── "manual"          →  ManualImageProvider(request["manual_images"])
      │
      └── "gemini"
            │
            ├── GEMINI_API_KEY absent  →  skipped / no_api_key
            ├── google-genai missing  →  skipped / dependency_missing
            ├── API billing error     →  skipped / api_billing_required (all images)
            └── key present           →  GeminiImageProvider(config)
                  │
                  └── per-image loop with retry, backoff, total-budget guard
                        → illustration_N.jpg written to output folder
```

### Image generation modes (returned as `image_generation_mode` in `/build` response)

| Mode | Meaning |
|---|---|
| `"gemini"` | All images generated successfully via Gemini API |
| `"manual"` | All manual images accepted and stored |
| `"partial"` | Mix of successes and failures |
| `"failed"` | Loop ran but every image failed (generic errors) |
| `"skipped"` | Pre-flight stop — no API calls made (key absent, billing error, dependency missing, or no provider requested) |
| absent | `image_provider` was `"none"` or not supplied — full backward compatibility |

### Security properties

- `GEMINI_API_KEY` is never logged, included in exception messages, or written to any output file.
- The `google-genai` package is imported lazily; its absence does not break the builder startup.
- `google.api_core` and `google-cloud-core` are not imported.
- Image bytes are validated before writing to disk (magic bytes, minimum size, minimum dimensions).

The workflow definition lives in `workflow.json`. It is not active by default (`"active": false`) and must be imported into the running n8n instance.

### Workflow settings

| Setting | Value |
|---|---|
| Name | Visual Learning Automation Studio - Local MVP |
| Execution order | v1 |
| Active (at import) | `false` |
| Save manual executions | `true` |
| Version ID | `vlas-local-mvp-v1` |

### Node execution order

```
Topic Webhook → Generate Content - Ollama → Parse and Validate JSON → Build Local Learning Package
```

The connections object in `workflow.json` defines this linear chain explicitly. No branching, no parallel execution, and no conditional routing are present in the current implementation.

### Webhook URL modes

| Mode | URL | Activation required |
|---|---|---|
| Test | `http://localhost:5678/webhook-test/visual-learning-studio` | No — available whenever n8n is running |
| Production | `http://localhost:5678/webhook/visual-learning-studio` | Yes — workflow must be activated |

### Prompt construction (node 2)

The Ollama prompt is built as a JavaScript expression within node 2's `jsonBody`. It is not stored in a separate file. The expression injects three fields from the request body:

```
"You are an expert technical educator. Topic: {topic}. Level: {level}. Language: {language}.
Return ONLY valid JSON with keys title, subtitle, learning_objective, introduction,
key_concepts (4-6 objects), workflow_steps (4-7 objects), real_world_example,
takeaways (3-5 strings), interview_questions (3-5 strings),
mermaid_diagram (valid Mermaid flowchart TD source, no fences),
illustration_prompts (3-5 detailed prompts).
Use simple English, explain acronyms, avoid unsupported statistics,
keep text concise for a 16:9 infographic."
```

The `format: "json"` parameter enables Ollama's native JSON mode, which constrains the model to output only valid JSON tokens. This reduces (but does not eliminate) the chance of malformed output.

---

## 6. Python Local Builder Architecture

`local_builder.py` is a **single-file, zero-dependency** Python 3 service. It uses only the standard library.

### Internal processing pipeline inside `build()`

```
Receive POST body
  → validate_request(): object shape, non-blank strings with length caps,
    array fields with 1–10 items, nested field checks
  → validation failure → HTTP 400 with {"status":"error","error":"Validation failed","details":[...]}
  → create output folder: output/<slug>-<YYYYMMDD-HHMMSS>-<hex6>/  (hex6 from a UUID execution ID)
  → create output/assets/ subdirectory
  → write learning_content.json
  → write architecture.mmd
  → build explanations.md string → write
  → build illustration_prompts.md string → write
  → resolve Mermaid CLI (project-local → global → npx)
  → if mmdc found: run mmdc subprocess (timeout 120 s) → validate SVG output
  → build index.html via make_html() → write
  → resolve Playwright (node on PATH + local node_modules/playwright)
  → if present: run render.js subprocess (timeout 180 s) → validate PNG and PDF as separate outcomes
  → classify rendering mode: full / degraded / source_only
  → populate missing_artifacts and dependency_hints for absent rendered artifacts
  → set status: completed (full, no warnings) or completed_with_warnings
  → write build_manifest.json (execution ID, topic, UTC timestamp, mode, per-artifact entries, warnings, errors)
  → return result dict {status, execution_id, folder, files, rendered, warnings,
     missing_artifacts, dependency_hints, rendering_mode}
```

### Output folder layout

```
output/
└── <slug>-<YYYYMMDD-HHMMSS>-<hex6>/
    ├── assets/                   (empty directory, reserved for future use)
    ├── learning_content.json     (always written — full payload as JSON)
    ├── architecture.mmd          (always written — Mermaid source from LLM)
    ├── explanations.md           (always written — Markdown explanation document)
    ├── illustration_prompts.md   (always written — numbered prompts for Gemini)
    ├── index.html                (always written — self-contained HTML infographic)
    ├── build_manifest.json       (always written — per-build manifest, see below)
    ├── architecture.svg          (written if Mermaid CLI available and succeeds)
    ├── infographic.png           (written if Playwright available and succeeds)
    └── infographic.pdf           (written if Playwright available and succeeds)
```

Files marked "always written" are guaranteed on any successful `build()` call. The three rendered files depend on tool availability and are individually tracked: a build with a valid PNG but no PDF is a degraded build reporting only the PDF as missing.

**Build manifest (`build_manifest.json`):** every build records its `execution_id`, `topic`, UTC generation `timestamp`, `rendering_mode`, an `artifacts` map with a `status` / `size_bytes` / `error` entry per file, the `warnings` list, and an `errors` array listing `{artifact, error}` for every artifact whose entry is `failed`. An existing-but-zero-byte rendered artifact is recorded `failed`, never `ok`, so the manifest cannot claim a complete export that the disk does not contain.

### HTML infographic layout

`make_html()` generates a self-contained HTML page with:

- Inline CSS targeting a 1600 × 900 px (`@page{size:16in 9in}`) canvas.
- A header with title, subtitle, and difficulty pill.
- A learning objective banner.
- An introduction paragraph.
- A diagram section: `<img>` pointing to `architecture.svg` if the file exists on disk; otherwise a `<pre>` block of the raw Mermaid source.
- A three-column grid of key concept cards.
- A four-column workflow step grid.
- A real-world example block.
- Two-column bottom section: takeaways list + interview questions list.
- An illustration prompts section.
- A disclaimer footer.

No external CSS frameworks, fonts, or JavaScript libraries are referenced — the page renders fully offline.

### Mermaid CLI resolution (three-tier fallback, project-local first)

| Tier | Check | Command used |
|---|---|---|
| 1 — local npm | `ROOT/node_modules/.bin/mmdc.cmd` or `mmdc` exists | Same command with absolute path |
| 2 — global | `shutil.which("mmdc")` finds a PATH entry | `mmdc -i .mmd -o .svg -b white` |
| 3 — npx | `shutil.which("npx")` succeeds | `npx mmdc -i .mmd -o .svg -b white` |
| None | All three fail | `architecture.svg` added to `missing_artifacts`; `.mmd` preserved; dependency hint added |

The project-local install is preferred over a possibly stale global one. The mmdc subprocess runs with a 120 s timeout. Unless the user has already set `PUPPETEER_EXECUTABLE_PATH`, the builder pins it to the newest Playwright-managed Chromium for the mmdc environment, so Puppeteer-backed rendering works even when Puppeteer's own Chrome cache is unusable.

After Mermaid CLI runs, the builder validates:
1. `architecture.svg` exists on disk.
2. File size is greater than zero.
3. File bytes contain `<svg`.
4. The bytes contain `</svg>` or a self-closing `/>` marker.

If validation fails, the invalid file is deleted, `rendered.architecture_svg` is set to `false`, a warning is added, and the artifact is reported missing.

### Playwright rendering

The builder invokes `render.js` only when both conditions are met:
1. `shutil.which("node")` finds Node.js on PATH.
2. `ROOT/node_modules/playwright/` exists as a directory.

The subprocess timeout is 180 seconds. PNG and PDF are tracked as separate outcomes: after a successful render.js exit, each file must exist with a non-zero size to count as produced. A valid PNG alongside a missing or zero-byte PDF keeps the PNG in `files` and reports only the PDF as missing; both outcomes are recorded as separate manifest entries with their own error strings. A non-zero render.js exit or a subprocess exception adds warnings and manifest errors but does not abort the build.

### Rendering modes and build status

Every build is classified from the three per-artifact outcomes (`svg_ok`, `png_ok`, `pdf_ok`):

| Mode | Condition | Response `status` |
|---|---|---|
| `full` | All three rendered artifacts produced and non-empty | `completed` |
| `degraded` | At least one but not all of the three produced | `completed_with_warnings` |
| `source_only` | None of the three produced | `completed_with_warnings` |

The response exposes `rendering_mode`, `missing_artifacts` (the absent rendered artifacts), `dependency_hints` (install/run guidance per missing artifact class), and per-artifact `rendered` booleans (`architecture_svg`, `infographic_png`, `infographic_pdf`). A build is reported `completed` only when every required rendered artifact actually exists on disk with a non-zero size; otherwise the build is `completed_with_warnings` and the missing artifacts are named in the response and recorded as `failed` entries in `build_manifest.json`.

---

## 7. Ollama Integration

Ollama exposes a REST API at `http://127.0.0.1:11434`. The n8n workflow uses one endpoint.

### Endpoint used

```
POST http://127.0.0.1:11434/api/generate
Content-Type: application/json
```

### Request body structure (sent by n8n node 2)

```json
{
  "model": "qwen3:4b",
  "prompt": "<constructed learning content prompt>",
  "format": "json",
  "stream": false,
  "options": {
    "temperature": 0.25
  }
}
```

### Response structure (returned by Ollama)

```json
{
  "model": "qwen3:4b",
  "created_at": "...",
  "response": "{\"title\":\"...\", \"subtitle\":\"...\", ...}",
  "done": true,
  "context": [...],
  "total_duration": ...,
  "load_duration": ...,
  "prompt_eval_count": ...,
  "eval_count": ...,
  "eval_duration": ...
}
```

The `response` field contains the model's output as a **JSON string** (not an object). The n8n validation node calls `JSON.parse(response)` to convert it to a usable object.

### Model selection

The model defaults to `qwen3:4b`. The caller may override it by including `"model": "qwen2.5:3b"` in the POST body. Both models must be pulled before first use:

```powershell
ollama pull qwen3:4b
ollama pull qwen2.5:3b
```

### JSON mode behaviour

Ollama's `format: "json"` instructs the model to constrain its token output to valid JSON characters. This reduces parsing failures but does not guarantee all required fields are present — which is why the n8n validation node exists as a separate step.

### Ollama startup

Ollama typically runs as a background Windows service after installation. It may also be started manually with `ollama serve`. The pipeline assumes Ollama is reachable at `http://127.0.0.1:11434` when a request is submitted; it does not perform a pre-flight health check.

---

## 8. Request Processing Lifecycle

This section traces one complete request from submission to file output.

### Phase 0: Pre-conditions

- n8n is running on port 5678.
- The VLAS workflow is imported and either in test mode or activated.
- Ollama is running and both models are pulled.
- `local_builder.py` is running on port 8765.

### Phase 1: Request intake (≈ 0 ms)

The client sends:

```http
POST http://localhost:5678/webhook-test/visual-learning-studio
Content-Type: application/json

{
  "topic": "RAG Architecture",
  "level": "Beginner to Intermediate",
  "language": "English",
  "output": "Educational Infographic",
  "aspect_ratio": "16:9",
  "model": "qwen3:4b"
}
```

n8n's Topic Webhook node receives the request. Because `responseMode` is `lastNode`, n8n holds the HTTP connection open.

### Phase 2: LLM content generation (30 – 120 s)

Node 2 constructs the Ollama request body by interpolating the topic, level, and language from `$json.body`. It posts to `http://127.0.0.1:11434/api/generate` with `stream: false`. The node waits (up to 300 s) for Ollama to return the complete response in one HTTP reply.

### Phase 3: JSON parsing and validation (< 1 ms)

Node 3's JavaScript code runs synchronously within n8n:
1. Extracts the `response` string from the Ollama response object.
2. Calls `JSON.parse()`.
3. Verifies 11 required fields are present.
4. Verifies 5 fields are arrays.
5. Returns a clean payload combining request metadata and parsed content.

If any step fails, n8n throws and the caller receives an error response. The pipeline stops here.

### Phase 4: File generation (1 – 5 s without rendering; up to 180 s with Playwright)

Node 4 posts the validated payload to `http://127.0.0.1:8765/build`. The Python builder:
1. Creates a timestamped output folder.
2. Writes the five always-generated files.
3. Attempts Mermaid CLI rendering (up to 120 s).
4. Writes `index.html`.
5. Attempts Playwright rendering (up to 180 s).
6. Returns a structured result.

### Phase 5: Response relay (< 1 ms)

Node 4's HTTP response (the Python builder's JSON) is returned verbatim to the original webhook caller, closing the held connection.

### Timing summary

| Phase | Typical duration |
|---|---|
| Request intake | < 1 ms |
| Ollama inference (`qwen3:4b`) | 30 – 120 s |
| JSON validation | < 1 ms |
| File writing (5 core files) | < 100 ms |
| Mermaid CLI SVG generation | 5 – 30 s |
| `index.html` writing | < 10 ms |
| Playwright PNG + PDF rendering | 10 – 60 s |
| **Total end-to-end** | **~45 – 210 s** |

---

## 9. Request Processing Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client<br/>(Browser / curl)
    participant WH as n8n: Topic Webhook<br/>:5678
    participant OL as n8n: Generate Content<br/>Ollama node
    participant OLS as Ollama Service<br/>:11434
    participant VAL as n8n: Parse & Validate JSON<br/>Code node
    participant BLD as n8n: Build Package<br/>HTTP Request node
    participant PY as Python Local Builder<br/>:8765
    participant MMDC as Mermaid CLI<br/>(subprocess)
    participant RJS as render.js<br/>(subprocess)
    participant FS as output/ directory<br/>(filesystem)

    C->>WH: POST /webhook-test/visual-learning-studio<br/>{topic, level, language, model, ...}
    Note over WH: responseMode=lastNode<br/>Connection held open

    WH->>OL: $json.body passed downstream
    OL->>OLS: POST /api/generate<br/>{model, prompt, format:"json", stream:false, temperature:0.25}
    Note over OLS: Inference: 30–120 s<br/>qwen3:4b or qwen2.5:3b
    OLS-->>OL: {response: "{ JSON string }", done: true}

    OL->>VAL: Ollama response object
    Note over VAL: JSON.parse(response)<br/>11 required fields checked<br/>5 array fields checked
    alt Validation fails
        VAL-->>WH: Throw error
        WH-->>C: HTTP 500 / execution error
    end
    VAL->>BLD: {topic, level, language, output, aspect_ratio, content:{...}}

    BLD->>PY: POST /build<br/>{topic, level, ..., content:{...}}
    Note over PY: Validate payload<br/>Create output folder
    PY->>FS: Write learning_content.json
    PY->>FS: Write architecture.mmd
    PY->>FS: Write explanations.md
    PY->>FS: Write illustration_prompts.md

    PY->>MMDC: subprocess: mmdc -i .mmd -o .svg
    Note over MMDC: Global / local npm / npx fallback
    alt mmdc succeeds
        MMDC-->>PY: architecture.svg written
        PY->>FS: Write architecture.svg (after SVG validity check)
    else mmdc fails or not installed
        MMDC-->>PY: non-zero exit or not found
        Note over PY: Warning added; .mmd preserved
    end

    PY->>FS: Write index.html (SVG or pre-fallback)

    PY->>RJS: subprocess: node render.js index.html infographic.png infographic.pdf
    Note over RJS: Chromium headless<br/>1600×900 px
    alt render.js succeeds
        RJS-->>PY: Exit 0 — PNG + PDF written
        PY->>FS: Confirm infographic.png, infographic.pdf
    else render.js fails or Playwright not installed
        RJS-->>PY: Exit 1 or not invoked
        Note over PY: Warning added; PNG/PDF absent
    end

    PY-->>BLD: {status, folder, files, rendered, warnings}
    BLD-->>WH: Builder response
    WH-->>C: HTTP 200 {status, folder, files, rendered, warnings}
```

---

## 10. Data Flow Between Components

### 10.1 Client → n8n (Node 1)

**Transport:** HTTP POST  
**Content-Type:** `application/json`  
**Body:** `sample_request.json` schema

```json
{
  "topic": "string (required)",
  "level": "string (optional, default: 'Beginner to Intermediate')",
  "language": "string (optional, default: 'English')",
  "output": "string (optional, default: 'Educational Infographic')",
  "aspect_ratio": "string (optional, default: '16:9')",
  "model": "string (optional, default: 'qwen3:4b')"
}
```

### 10.2 n8n (Node 2) → Ollama

**Transport:** HTTP POST  
**Endpoint:** `http://127.0.0.1:11434/api/generate`  
**Body:** Ollama API generate request with interpolated prompt

The prompt is a string that expands to approximately 300–400 tokens, instructing the model to return a specific JSON schema. The `format: "json"` flag is set.

### 10.3 Ollama → n8n (Node 3)

**Transport:** HTTP response body  
**Key field:** `response` — a JSON-encoded string of the content object

The `response` field is a string, not an object. Node 3 must call `JSON.parse()` to convert it.

### 10.4 n8n (Node 3) → n8n (Node 4)

**Transport:** n8n internal data bus  
**Shape:** One n8n item containing the validated and reconstructed payload

```json
{
  "topic": "string",
  "level": "string",
  "language": "string",
  "output": "string",
  "aspect_ratio": "string",
  "content": {
    "title": "string",
    "subtitle": "string",
    "learning_objective": "string",
    "introduction": "string",
    "key_concepts": [{"title":"...", "explanation":"...", "example":"..."}],
    "workflow_steps": [{"title":"...", "description":"..."}],
    "real_world_example": "string",
    "takeaways": ["string"],
    "interview_questions": ["string"],
    "mermaid_diagram": "string (Mermaid source, no code fences)",
    "illustration_prompts": ["string"]
  }
}
```

### 10.5 n8n (Node 4) → Python Builder

**Transport:** HTTP POST  
**Endpoint:** `http://127.0.0.1:8765/build`  
**Body:** Identical to the Node 3 output above  
**Body size limit:** 2 MB (enforced by the Python handler)

### 10.6 Python Builder → Filesystem

All writes are synchronous and blocking. The builder uses `Path.write_text()` with `encoding="utf-8"`. JSON files use `json.dumps(..., ensure_ascii=False, indent=2)`. Each build writes into its own `output/<slug>-<YYYYMMDD-HHMMSS>-<hex6>/` directory, where the hex suffix derives from the build's UUID execution ID, and finishes by writing `build_manifest.json` describing every artifact in that folder.

### 10.7 Python Builder → Subprocesses

**Mermaid CLI:**  
Input: `architecture.mmd` (Mermaid source file on disk)  
Output: `architecture.svg` (written directly to the output folder by mmdc)  
Timeout: 120 s  
Validation: existence + size > 0 + `<svg` bytes + closing/self-closing marker; an invalid file is deleted and reported missing

**render.js:**  
Input: `index.html` path, `infographic.png` path, `infographic.pdf` path (passed as CLI arguments)  
Output: `infographic.png`, `infographic.pdf` (written to paths by Playwright)  
Timeout: 180 s  
Validation: existence + size > 0 per artifact (checked by both render.js and `local_builder.py`), tracked as two separate PNG/PDF outcomes

### 10.8 Python Builder → n8n (Node 4) response

**Transport:** HTTP response  
**Status code:** 200 (success) or 400 (exception during build)  
**Body (success):**

```json
{
  "status": "completed" | "completed_with_warnings",
  "execution_id": "UUID identifying the build",
  "folder": "/absolute/path/to/output/<slug>-<timestamp>-<hex6>",
  "files": ["learning_content.json", "explanations.md", "architecture.mmd",
            "illustration_prompts.md", "index.html", "architecture.svg",
            "infographic.png", "infographic.pdf", "build_manifest.json"],
  "rendered": {
    "architecture_svg": true | false,
    "infographic_png": true | false,
    "infographic_pdf": true | false
  },
  "warnings": ["array of warning strings, empty on clean run"],
  "missing_artifacts": ["rendered artifacts absent from this build"],
  "dependency_hints": ["install/run guidance for missing tools"],
  "rendering_mode": "full" | "degraded" | "source_only"
}
```

The `files` array lists only the artifacts actually produced by the build; rendered artifacts appear in it only when they exist with a non-zero size.

**Body (error):**

```json
{
  "status": "error",
  "error": "descriptive error message",
  "details": [{"field": "...", "issue": "..."}]
}
```

The `details` array is present only for validation failures, where it lists every offending field with a plain-language issue.

---

## 11. Data Flow Diagram

```mermaid
flowchart LR
    subgraph Input["Input Layer"]
        I1["POST Body<br/>{topic, level, language,<br/>output, aspect_ratio, model}"]
    end

    subgraph n8n_layer["n8n Orchestration Layer"]
        direction TB
        N1["Webhook Node<br/>Receives &amp; holds request"]
        N2["HTTP Request Node<br/>Formats &amp; sends Ollama prompt"]
        N3["Code Node<br/>Parses &amp; validates JSON<br/>11 field schema check"]
        N4["HTTP Request Node<br/>Forwards to builder"]
        N1 --> N2 --> N3 --> N4
    end

    subgraph ollama_layer["LLM Inference Layer"]
        O1["Ollama /api/generate<br/>format:json, stream:false<br/>temperature:0.25"]
        O2["qwen3:4b<br/>or qwen2.5:3b"]
        O1 --- O2
    end

    subgraph builder_layer["File Generation Layer"]
        direction TB
        B1["POST /build<br/>Python HTTPServer"]
        B2["validate_request()<br/>strict payload checks"]
        B3["slug() + mkdir<br/>unique folder + hex6 suffix"]
        B4["write_text()<br/>source files"]
        B5["mmdc subprocess<br/>SVG rendering"]
        B6["make_html()<br/>index.html"]
        B7["render.js subprocess<br/>PNG + PDF as separate outcomes"]
        B8["mode classification<br/>full / degraded / source_only"]
        B9["write build_manifest.json<br/>per-artifact status + errors"]
        B1 --> B2 --> B3 --> B4 --> B5 --> B6 --> B7 --> B8 --> B9
    end

    subgraph output_layer["Output Layer"]
        direction TB
        OUT_DIR["output/&lt;slug&gt;-&lt;timestamp&gt;-&lt;hex6&gt;/"]
        F1["learning_content.json ✅"]
        F2["explanations.md ✅"]
        F3["architecture.mmd ✅"]
        F4["illustration_prompts.md ✅"]
        F5["index.html ✅"]
        F6["architecture.svg ⚙️"]
        F7["infographic.png ⚙️"]
        F8["infographic.pdf ⚙️"]
        F9["build_manifest.json ✅"]
        OUT_DIR --- F1
        OUT_DIR --- F2
        OUT_DIR --- F3
        OUT_DIR --- F4
        OUT_DIR --- F5
        OUT_DIR --- F6
        OUT_DIR --- F7
        OUT_DIR --- F8
        OUT_DIR --- F9
    end

    subgraph manual_layer["Manual Handoff (not automated)"]
        M1["illustration_prompts.md<br/>→ Gemini Web"]
        M2["index.html / PDF<br/>→ Canva Free"]
    end

    I1 --> N1
    N2 <-->|POST /api/generate<br/>← {response: JSON string}| O1
    N3 -->|{topic, level, ..., content}| N4
    B9 --> OUT_DIR
    N4 <-->|POST /build<br/>← {status, execution_id, folder, files,<br/>rendering_mode, missing_artifacts}| B1
    N4 -->|HTTP 200 response| I1

    F4 -.->|manual copy-paste| M1
    F5 -.->|manual upload| M2

    style F6 fill:#fff9c4,stroke:#f9a825
    style F7 fill:#fff9c4,stroke:#f9a825
    style F8 fill:#fff9c4,stroke:#f9a825
    style M1 fill:#f3e5f5,stroke:#7b1fa2
    style M2 fill:#f3e5f5,stroke:#7b1fa2
```

**Legend:**
- ✅ Always generated on a successful build
- ⚙️ Generated only when optional rendering tools are installed
- Purple: manual handoff steps (not automated in MVP)

---

## 12. Error Handling and Retry Mechanisms

### 12.1 Error handling map

| Failure point | Mechanism | Caller sees |
|---|---|---|
| Ollama unreachable | n8n HTTP timeout (300 s) | n8n execution error |
| Ollama returns non-JSON `response` | Node 3 throws `"Ollama returned invalid JSON: ..."` | n8n execution error |
| Ollama `response` field missing | Node 3 throws `"Ollama response missing. Check Ollama and model availability."` | n8n execution error |
| Missing required content field | Node 3 throws `"Missing fields: <list>"` | n8n execution error |
| Array field has wrong type | Node 3 throws `"<field> must be an array."` | n8n execution error |
| Python builder unreachable | n8n HTTP timeout (300 s) | n8n execution error |
| `/build` body > 2 MB | Python builder returns HTTP 400 `{"status":"error","error":"Body must be 1 byte to 2 MB"}` | Surfaced through n8n |
| `topic` or `content` missing | Python builder raises `ValueError`; returns HTTP 400 | Surfaced through n8n |
| Required content field missing (second check) | Python builder raises `ValueError`; returns HTTP 400 | Surfaced through n8n |
| mmdc not installed | Warning added; `rendered.architecture_svg = false` | Build completes with warnings |
| mmdc produces invalid SVG | Warning added; `rendered.architecture_svg = false` | Build completes with warnings |
| mmdc subprocess timeout (120 s) | Exception caught; warning added | Build completes with warnings |
| Playwright not installed | Warning + dependency hint added; `rendered.infographic_png` and `rendered.infographic_pdf` set to `false`; both artifacts listed in `missing_artifacts` and as failed manifest entries | Build completes with warnings |
| render.js exits non-zero | Warning added; PNG and PDF each recorded as failed outcomes with their own manifest error strings | Build completes with warnings |
| Rendered artifact present but zero bytes | Manifest entry recorded `failed` ("exists but is empty"); artifact reported missing | Build completes with warnings |
| render.js timeout (180 s) | Exception caught; warning added | Build completes with warnings |
| Filesystem write failure | Uncaught exception propagates to `do_POST`, returns HTTP 400 | Surfaced through n8n |

### 12.2 Two-tier error classification

The Python builder distinguishes two outcome levels:

1. **Hard failure** (`status: "error"`, HTTP 400): invalid payload structure — types, blank values, wrong array shapes, over-length fields — or filesystem errors. Validation failures return `{"status": "error", "error": "Validation failed", "details": [{"field", "issue"}]}` naming each offending field. The pipeline cannot continue.
2. **Soft failure** (`status: "completed_with_warnings"`): rendering tools unavailable or producing invalid output. The core files are written; the caller receives `warnings` explaining what was skipped.

n8n does not apply this two-tier logic itself; it treats any non-2xx response from the builder as an execution failure.

### 12.3 Retry mechanisms

**Currently implemented:** None.

There is no automatic retry at any layer:

- n8n HTTP nodes do not configure retries in `workflow.json`.
- The Python builder makes no retry attempts on subprocess failures.
- The caller receives a single response; re-triggering requires a new POST request.

**This is a known limitation** (documented in Section 10, Limitation 6 of `01_PROJECT_OVERVIEW.md`).

### 12.4 Content validation double-check

Content schema validation is performed **twice**:
1. In n8n node 3 (11 fields + 5 array checks): prevents malformed data reaching the builder.
2. In Python `build()` via `validate_request()` (types, blank-after-strip values, array shapes and 1–10 item counts, nested object fields, and length caps): provides defence-in-depth in case the builder is called directly (e.g. via `run_pipeline.py` or the `/build` endpoint), bypassing n8n.

This redundancy is intentional; the two layers have different callers.

---

## 13. Error Handling Flowchart

```mermaid
flowchart TD
    START([Client sends POST]) --> WH{n8n receives<br/>webhook request?}

    WH -- No: timeout --> ERR1[/"Error: n8n not running<br/>or wrong URL"/]
    WH -- Yes --> OL[Node 2: Send to Ollama]

    OL --> OL_OK{Ollama responds<br/>within 300 s?}
    OL_OK -- No: timeout --> ERR2[/"Error: Ollama unreachable<br/>or model loading timeout"/]
    OL_OK -- Yes --> RESP_OK{response field<br/>present and string?}

    RESP_OK -- No --> ERR3[/"Error: Ollama response missing<br/>Check Ollama and model availability"/]
    RESP_OK -- Yes --> PARSE{JSON.parse<br/>succeeds?}

    PARSE -- No --> ERR4[/"Error: Ollama returned<br/>invalid JSON: message"/]
    PARSE -- Yes --> FIELDS{All 11 fields<br/>present?}

    FIELDS -- No --> ERR5[/"Error: Missing fields: list"/]
    FIELDS -- Yes --> ARRAYS{5 array fields<br/>are arrays?}

    ARRAYS -- No --> ERR6[/"Error: field must be an array"/]
    ARRAYS -- Yes --> BLDOK{Builder reachable<br/>within 300 s?}

    BLDOK -- No: timeout --> ERR7[/"Error: Python builder<br/>not running on :8765"/]
    BLDOK -- Yes --> PYVAL{Payload valid?<br/>topic + content present}

    PYVAL -- No --> ERR8[/"HTTP 400: Request must include<br/>topic and content object"/]
    PYVAL -- Yes --> WRITE[Write 5 core files to output/]

    WRITE --> MMDC{mmdc available<br/>via 3-tier check?}
    MMDC -- No --> WARN1[/"Warning: mmdc not installed<br/>source .mmd saved"/]
    MMDC -- Yes --> MMDC_RUN{mmdc exits 0<br/>and SVG valid?}
    MMDC_RUN -- No --> WARN2[/"Warning: Mermaid error<br/>stderr excerpt"/]
    MMDC_RUN -- Yes --> SVG_OK[architecture.svg added to files]

    WARN1 --> HTML
    WARN2 --> HTML
    SVG_OK --> HTML[Write index.html]

    HTML --> PW{node on PATH<br/>and playwright in<br/>node_modules?}
    PW -- No --> WARN3[/"Warning: Playwright not installed<br/>open HTML and print to PDF"/]
    PW -- Yes --> RJS_RUN{render.js exits 0<br/>and files valid?}
    RJS_RUN -- No --> WARN4[/"Warning: Playwright error<br/>stderr excerpt"/]
    RJS_RUN -- Yes --> PNG_OK[infographic.png + .pdf added to files]

    WARN3 --> DONE
    WARN4 --> DONE
    PNG_OK --> DONE

    DONE{Any warnings?}
    DONE -- Yes --> RESP_WARN[/"status: completed_with_warnings<br/>{folder, files, rendered, warnings}"/]
    DONE -- No --> RESP_OK2[/"status: completed<br/>{folder, files, rendered, warnings:[]}"/]

    ERR1 & ERR2 & ERR3 & ERR4 & ERR5 & ERR6 & ERR7 & ERR8 --> FAIL([Pipeline stops<br/>No output files written])
    RESP_WARN & RESP_OK2 --> SUCCESS([Response returned to client<br/>Output files on disk])
```

---

## 14. Logging and Monitoring

### 14.1 n8n execution logging

**Status: Implemented (built-in n8n feature)**

n8n logs all workflow executions to its internal SQLite database (default n8n data directory). Each execution records:
- Start and end timestamps.
- Input and output data for each node.
- Error messages on failure.
- Execution status (success / error).

Executions are viewable in the n8n UI at `http://localhost:5678`. The workflow is configured with `"saveManualExecutions": true`, so test-mode runs are retained.

### 14.2 Python builder logging

**Status: Implemented (minimal — stdout only)**

The builder overrides `BaseHTTPRequestHandler.log_message` to prefix all HTTP access log lines with `[builder]`:

```
[builder] "POST /build HTTP/1.1" 200 -
[builder] "GET /health HTTP/1.1" 200 -
```

No structured logging, no log files, no log rotation. All output goes to stdout (the terminal where `local_builder.py` was launched or the console window of `start_builder.bat`).

### 14.3 render.js logging

**Status: Implemented (stdout only)**

`render.js` logs to stdout:
- `Loading: file:///...` — the HTML file URL being loaded.
- `Rendering PNG...` / `Rendering PDF...` — progress markers.
- `Done. PNG: X bytes, PDF: Y bytes` — completion with file sizes.
- `[page] ...` — any `console.log` calls from the HTML page.
- `[page error] ...` — any JavaScript errors from the HTML page.

Stderr receives error messages on failure. This output is captured by `subprocess.run(capture_output=True)` in `local_builder.py` and the last 350 characters of stderr are appended to the warning string on failure.

### 14.4 Ollama logging

**Status: Available (Ollama service logs)**

Ollama writes its own logs to the Windows event log and optionally to a log file depending on installation method. These are not read by any VLAS component; they are available for manual inspection when diagnosing inference failures.

### 14.5 Monitoring gaps (not implemented)

The following monitoring capabilities are **not implemented** in the MVP:

| Capability | Status | Notes |
|---|---|---|
| Structured JSON logging | 🔲 Not implemented | stdout text only |
| Log file output | 🔲 Not implemented | No file handler; logs lost on terminal close |
| Health check automation | 🔲 Not implemented | `/health` endpoint exists but no watchdog calls it |
| Metrics (request count, latency, error rate) | 🔲 Not implemented | No instrumentation |
| Alerting | 🔲 Not implemented | Out of scope for MVP |
| Distributed tracing | 🔲 Not implemented | Out of scope for MVP |

---

## 15. Security Considerations

### 15.1 Network exposure

| Service | Binding | Exposure |
|---|---|---|
| n8n webhook | `localhost:5678` | Accessible from any process on the local machine; not exposed to the network by default |
| Python builder | `127.0.0.1:8765` | Loopback only; not reachable from other machines |
| Ollama API | `127.0.0.1:11434` | Loopback only by default |

The pipeline has no external network surface. All communication is loopback-bound. No firewall rules are modified by VLAS.

**Threat surface:** Any process running on the local machine can call the n8n webhook or the Python builder directly, without authentication.

### 15.2 Authentication and authorisation

**Status: Not implemented (explicitly out of scope for MVP)**

No API keys, tokens, or HTTP Basic Auth are configured on any endpoint. This is acceptable for a local developer tool. If the machine is shared or the ports are forwarded, authentication must be added before deployment.

### 15.3 Input validation

The Python builder applies the following input controls:

| Control | Location | What it checks |
|---|---|---|
| Body size limit | `do_POST` | 1 byte to 2 MB (1 MB for the review endpoints) |
| Payload structure | `validate_request()` | Body is a JSON object; `topic` a non-blank string ≤ 200 chars; `content` an object |
| Required field presence and types | `validate_request()` | Six required content strings present, non-blank, within caps (300–5000 chars) |
| Array shape and item counts | `validate_request()` | Five content arrays are lists with 1–10 items; nested `title`/`explanation`/`description` fields and array members are non-blank strings |
| HTML escaping | `e()` / `make_html()` | All content values escaped before HTML output |

The n8n validation node adds:

| Control | Location | What it checks |
|---|---|---|
| Response field presence and type | Node 3 JS code | `response` is a non-empty string |
| JSON parseability | Node 3 JS code | `JSON.parse()` succeeds |
| Required field presence | Node 3 JS code | 11 fields present |
| Array field types | Node 3 JS code | 5 fields confirmed as arrays |

**What is not validated:**
- String length limits (beyond the 2 MB body size cap).
- Character set restrictions on topic, level, language, or content fields.
- Semantic correctness or factual accuracy of LLM-generated content.
- Path traversal in the topic field (the `slug()` function restricts to alphanumeric + hyphens and 70 chars, which prevents path traversal).

### 15.4 Filesystem access

The Python builder writes exclusively to the `output/` subdirectory of the project root. The `slug()` function ensures the folder name contains only `[a-zA-Z0-9-]` characters (max 70), preventing path traversal via a crafted topic string. The `output/` directory is gitignored.

### 15.5 Subprocess execution

The builder invokes two subprocesses:

1. `mmdc` (or `npx mmdc`) — fixed command; arguments are file paths under the controlled output folder.
2. `node render.js` — fixed command; arguments are three file paths under the output folder.

No user-supplied input is interpolated into subprocess commands. The topic string is slugified before it appears in any filesystem path argument. `subprocess.run()` is called with a list argument (not a shell string), preventing shell injection.

### 15.6 Secrets and credentials

No API keys, passwords, tokens, or credentials exist in the codebase. The workflow uses only loopback HTTP with no authentication headers. `workflow.json` contains no secrets. `.gitignore` excludes `output/` and `node_modules/` but does not need to exclude secrets because none exist.

### 15.7 LLM-generated content

Generated content is written to the `output/` folder and displayed in the HTML infographic. The infographic footer includes a disclaimer: "Generated locally · Review technical accuracy before publication". The pipeline does not attempt to sanitise or fact-check LLM output beyond structural validation. Users must review content before using it in teaching or publication contexts.

---

## 16. Implemented vs. Planned Architecture Summary

### Implemented architecture (current state on HEAD `b4172e4`, branch `phase/0-corrections`)

| Capability | Component | Evidence |
|---|---|---|
| Webhook entry point | `workflow.json` node 1 | Defined; test URL works without activation |
| Ollama LLM content generation | `workflow.json` node 2 | `format:json`, `stream:false`, 300 s timeout |
| JSON schema validation | `workflow.json` node 3 | 11-field + 5-array checks |
| Builder relay | `workflow.json` node 4 | 300 s timeout; response relayed to caller |
| HTTP builder service | `local_builder.py` | `HTTPServer` on `127.0.0.1:8765`; `/health`, `/build`, `/review/collect`, `/review/analyze` |
| Strict request validation | `local_builder.py` `validate_request()` | Types, blank values, array shapes, nesting, length caps; HTTP 400 with `details` |
| Core file generation (6 files incl. manifest) | `local_builder.py` `build()` | Always produced on a valid request |
| Unique output directories | `local_builder.py` `build()` | `<slug>-<timestamp>-<hex6>` folders keyed to a UUID execution ID |
| SVG rendering (Mermaid CLI) | `local_builder.py` local-first fallback | Optional; warning + manifest error on failure |
| HTML infographic | `local_builder.py` `make_html()` | Inline CSS; SVG-or-pre fallback |
| PNG + PDF rendering | `render.js` + `local_builder.py` | Optional; PNG and PDF tracked as separate outcomes |
| Rendering modes and status | `local_builder.py` `build()` | `full` / `degraded` / `source_only`; `completed` only when all rendered artifacts exist non-empty |
| Output validation checks | `local_builder.py` | SVG validity; PNG/PDF per-artifact size checks |
| Per-build manifest | `local_builder.py` `build()` | `build_manifest.json` with execution ID, topic, timestamp, mode, per-artifact entries, warnings, errors |
| Output artifact test suite | `test_outputs.py` | 22 tests; all pass on the corrections branch |
| Builder regression suite | `test_regression.py` | 33 tests; all pass against the live builder |
| Automation review cycle | `automation/tests/test_full_cycle.py` | 18 checks PASS (CHANGES_REQUIRED → APPROVED, two-round history) |
| Windows batch launcher | `start_builder.bat` | Double-click launcher |
| Direct pipeline runner | `.agents/tasks/.../run_pipeline.py` | Bypasses n8n for testing |

### Planned / not-yet-implemented architecture

| Capability | Status | Notes |
|---|---|---|
| Automated Gemini image generation | 🔲 Planned, manual handoff | Prompts saved; no API or browser automation |
| Canva Free Autofill automation | 🔲 Planned, manual handoff | Layout guidance in `README.md`; no automation |
| Live ChatGPT review automation | 🔲 Partially implemented | Local review automation with a dry-run default exists (`automation/` + builder review endpoints); no live external AI provider call is wired |
| Retry logic (Ollama or builder) | 🔲 Not planned for MVP | Known limitation |
| Authentication on endpoints | 🔲 Explicitly out of scope | Loopback-only access accepted |
| Docker / container support | 🔲 Not planned for MVP | README notes host-network considerations |
| Persistent storage / database | 🔲 Out of scope | Filesystem-only output |
| Web UI | 🔲 Out of scope | No user-facing application UI |
| Multi-user concurrency | 🔲 Out of scope | Single-threaded Python server |
| Structured logging / log files | 🔲 Not planned for MVP | stdout text only |
| Health check watchdog | 🔲 Not planned for MVP | `/health` exists but no caller |
| Prompt versioning | 🔲 Not planned for MVP | Prompt embedded in `workflow.json` |
| Cross-request output index | 🔲 Not planned for MVP | Per-build manifests exist inside each output folder; no index spans builds |

---

*End of Stage 2 — System Architecture*
