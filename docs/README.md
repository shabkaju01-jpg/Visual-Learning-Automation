# Visual Learning Automation Studio — Documentation Index

**Branch:** phase/0-corrections  
**Last updated:** Phase 0 review corrections — documentation refresh (Fix 8)

---

## Project Introduction

Visual Learning Automation Studio (VLAS) is a local, offline-capable pipeline that converts a plain-text technical topic into a structured educational package. You POST a topic name to an n8n webhook; the pipeline generates structured JSON, Markdown explanations, a Mermaid architecture diagram, an HTML infographic, and — when optional rendering tools are present — an SVG diagram, a PNG screenshot, and a PDF export.

Everything runs on a Windows developer machine. No cloud APIs, subscriptions, or internet connectivity are required after the initial model pull.

---

## Key Capabilities

| Capability | Status |
|---|---|
| Webhook-triggered, end-to-end pipeline | Implemented |
| AI content generation via Ollama (local LLM) | Implemented |
| Structured JSON schema enforcement (11 required fields) | Implemented |
| Markdown and HTML output from every run | Implemented |
| Mermaid diagram rendering to SVG | Implemented (project-local Mermaid CLI preferred) |
| PNG screenshot and PDF export | Implemented (requires Playwright + Chromium; PNG and PDF tracked as separate outcomes) |
| Model selection per request (`qwen3:4b` / `qwen2.5:3b`) | Implemented |
| Health-check endpoint for startup verification | Implemented |
| Strict request validation with structured error details | Implemented |
| Explicit rendering modes (full / degraded / source_only) | Implemented |
| Per-build manifest (`build_manifest.json`) with artifact statuses | Implemented |
| Unique output directory per build execution | Implemented |
| Builder regression suite and automation review-cycle test | Implemented |
| Illustration prompt generation for Gemini (manual handoff) | Implemented (manual step) |
| Canva layout and final export | Manual handoff — not automated |

---

## Architecture Overview

VLAS is a **single-machine, loopback-only pipeline** running three independent processes:

```
Client → n8n :5678 → Ollama :11434 → n8n validation → Python builder :8765 → output/
```

1. **n8n** (port 5678) — receives the HTTP POST, calls Ollama, validates the response, and forwards the payload to the Python builder.
2. **Ollama** (port 11434) — runs the `qwen3:4b` or `qwen2.5:3b` model locally to produce structured JSON content.
3. **Python local builder** (`local_builder.py`, port 8765) — writes all output files and optionally invokes Mermaid CLI and Playwright as subprocesses.

The n8n webhook uses `responseMode: lastNode`, so the caller receives the Python builder's JSON response directly when the pipeline completes.

For the full architecture with Mermaid diagrams, see [`02_SYSTEM_ARCHITECTURE.md`](02_SYSTEM_ARCHITECTURE.md).

---

## Technology Stack

| Component | Technology | Version |
|---|---|---|
| Workflow orchestration | n8n (self-hosted, Windows) | 1.123.106 |
| LLM inference | Ollama | Local service |
| LLM models | qwen3:4b (default), qwen2.5:3b | Via `ollama pull` |
| Python runtime | Python 3 (stdlib only) | 3.10+ required |
| Python HTTP server | `http.server.HTTPServer` | No third-party deps |
| Diagram rendering | Mermaid CLI (`@mermaid-js/mermaid-cli`) | ^12.2.0 (devDep) |
| PNG/PDF rendering | Playwright + Chromium | ^1.66.0 (devDep) |
| Node.js runtime | Node.js | 18+ (LTS) |
| Operating system | Windows 10/11 (PowerShell) | Primary target |

---

## Prerequisites

- **Python 3.10+** — [python.org/downloads](https://www.python.org/downloads/)
- **Node.js 18+ (LTS)** — [nodejs.org](https://nodejs.org/)
- **Ollama** (latest stable) — [ollama.com](https://ollama.com)
- Both LLM models pulled: `ollama pull qwen3:4b` and `ollama pull qwen2.5:3b`
- **n8n** — launched via `npx n8n` (no global install required)

No Python third-party packages are required. `local_builder.py` uses the standard library only.

---

## Quick Start

### Step 1 — Verify installed tools

```powershell
python --version   # expect 3.10 or higher
node --version     # expect v18 or higher
ollama list        # expect qwen3:4b and qwen2.5:3b in the list
```

### Step 2 — Start n8n

Open a dedicated PowerShell terminal and leave it running:

```powershell
npx n8n
```

Navigate to `http://localhost:5678`. On first launch, create a local account. Then import the workflow:

- **Workflows → Import from file** → select `workflow.json` from the project root → **Save**.

### Step 3 — Start the Python builder

Open a second PowerShell terminal:

```powershell
cd "j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP"
python local_builder.py
```

Expected output:
```
VLAS builder listening at http://127.0.0.1:8765
```

### Step 4 — Verify services

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -Method Get
# Expected: status=ok, service=vlas-builder
```

### Step 5 — Install optional rendering tools (recommended)

```powershell
npm install
npx playwright install chromium
```

This enables `architecture.svg`, `infographic.png`, and `infographic.pdf` output. Without these tools, the pipeline still runs, writes the source files plus `build_manifest.json`, and reports `rendering_mode: "source_only"` with `missing_artifacts` and `dependency_hints` in the response.

---

## Example Execution

Send the sample request from the project root:

```powershell
$body = Get-Content ".\sample_request.json" -Raw
Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:5678/webhook-test/visual-learning-studio" `
  -ContentType "application/json" `
  -Body $body
```

The request takes 30–210 seconds to complete (most of that time is Ollama inference). A successful response with the rendering tools installed (full mode) looks like:

```json
{
  "status": "completed",
  "execution_id": "3f2c1a90-6f9d-4f52-9d1e-2c7ba51f4083",
  "folder": "J:\\...\\output\\rag-architecture-20261212-093018-4b68c0",
  "files": [
    "learning_content.json",
    "explanations.md",
    "architecture.mmd",
    "illustration_prompts.md",
    "architecture.svg",
    "index.html",
    "infographic.png",
    "infographic.pdf",
    "build_manifest.json"
  ],
  "rendered": {
    "architecture_svg": true,
    "infographic_png": true,
    "infographic_pdf": true
  },
  "warnings": [],
  "missing_artifacts": [],
  "dependency_hints": [],
  "rendering_mode": "full"
}
```

The output folder name ends with a six-hex-character suffix derived from the build's UUID execution identifier, so two builds for the same topic in the same second never collide.

Without the rendering tools, the same request completes in source-only mode: `status` becomes `"completed_with_warnings"`, `rendering_mode` is `"source_only"`, the three rendered artifacts are absent from `files`, and they are listed in `missing_artifacts` with matching `dependency_hints` and failed entries in `build_manifest.json`.

After a successful run, open the output folder in Explorer. Open `index.html` in a browser to see the full 1600 × 900 px infographic.

### Minimal valid request

Only `topic` is required:

```json
{ "topic": "Kubernetes Pods" }
```

Send it with:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:5678/webhook-test/visual-learning-studio" `
  -ContentType "application/json" `
  -Body '{"topic": "Kubernetes Pods"}'
```

---

## Rendering Modes

The builder (`local_builder.py`) classifies every build into one of three rendering modes. Classification is per artifact: `architecture.svg`, `infographic.png`, and `infographic.pdf` are each tracked as a separate success/failure outcome, so a build that renders a valid PNG but no PDF is never reported as complete.

| Mode | Condition | Response `status` |
|---|---|---|
| `full` | SVG, PNG, and PDF all generated and validated non-empty | `completed` |
| `degraded` | Some but not all of the three rendered artifacts are present | `completed_with_warnings` |
| `source_only` | None of the three rendered artifacts could be produced | `completed_with_warnings` |

Every build response carries the fields used to diagnose a degraded run:

- `execution_id` — UUID identifying the build.
- `rendered` — per-artifact booleans: `architecture_svg`, `infographic_png`, `infographic_pdf`.
- `missing_artifacts` — rendered artifacts that were not produced (never the always-written source files).
- `dependency_hints` — install/run suggestions for each class of missing artifact.
- `rendering_mode` — one of `full`, `degraded`, `source_only`.

Each build also writes `build_manifest.json` into its output folder. The manifest records the execution ID, topic, UTC generation timestamp, rendering mode, a per-artifact entry (`status`, `size_bytes`, `error`) for all eight artifacts, the warnings list, and an `errors` array listing every artifact whose entry is `failed`. A build is only reported as complete when the required artifacts actually exist on disk with non-zero size; a zero-byte rendered artifact is recorded as `failed`, not `ok`.

The source files (`learning_content.json`, `explanations.md`, `architecture.mmd`, `illustration_prompts.md`, `index.html`) and `build_manifest.json` are written on every successful build regardless of mode.

---

## Documentation Index

| File | Description |
|---|---|
| **[README.md](README.md)** (this file) | Project introduction, quick start, and documentation index |
| [01_PROJECT_OVERVIEW.md](01_PROJECT_OVERVIEW.md) | Problem statement, objectives, technology stack, repository structure, component responsibilities, implementation status, known limitations, and open questions |
| [02_SYSTEM_ARCHITECTURE.md](02_SYSTEM_ARCHITECTURE.md) | High-level and component architecture, Mermaid diagrams (system context, component, sequence, data flow, error handling), security considerations, and implemented vs. planned architecture summary |
| [03_INSTALLATION_AND_SETUP.md](03_INSTALLATION_AND_SETUP.md) | Full Windows setup guide — prerequisites, Python environment, Ollama installation, model pull, n8n startup, builder startup, port configuration, startup verification, and shutdown procedure |
| [04_WORKFLOW_AND_API.md](04_WORKFLOW_AND_API.md) | Request structure, field reference, webhook configuration, validation logic, workflow node descriptions, Python builder API endpoints, Ollama integration, document generation details, output storage, and error responses |
| [05_DOCUMENTATION_VALIDATION.md](05_DOCUMENTATION_VALIDATION.md) | Validation of all documentation (01–04 and this README) against source code — accuracy, Mermaid syntax, PowerShell commands, API endpoints, file paths, internal links, contradictions, security, and feature labelling |
| [phase0/test_execution_report.md](phase0/test_execution_report.md) | Phase 0 corrections test report — dependency restoration, the three test-suite runs with verbatim logs, and full-mode build evidence |

---

## Phase 1 — Gemini Image Generation

Phase 1 adds an optional, provider-based image generation capability. The `image_generation/` package integrates with the existing pipeline after the Mermaid SVG step and before HTML generation. When a Gemini API key is present and billing is enabled, educational illustration images are generated from the prompts already produced by the Ollama Qwen3 pipeline and embedded in the HTML output. When no key is configured, the system behaves exactly as Phase 0.

| File | Description |
|---|---|
| [phase1/gemini_api_feasibility.md](phase1/gemini_api_feasibility.md) | Gemini API feasibility research — confirmed model IDs, endpoints, authentication, pricing, rate limits, regional availability |
| [phase1/model_comparison.md](phase1/model_comparison.md) | Side-by-side comparison of the five supported Gemini image generation models |
| [phase1/cost_and_limitations.md](phase1/cost_and_limitations.md) | Pricing, free-tier eligibility, rate limits, quota, SynthID watermark, and known constraints |
| [phase1/phase_summary.md](phase1/phase_summary.md) | Phase 1 deliverables overview: provider architecture, Gemini integration, manual fallback, NullProvider, `local_builder.py` integration, architecture decisions, known limitations |
| [phase1/requirements_traceability.md](phase1/requirements_traceability.md) | Traceability matrix: each requirement from `.kiro/specs/phase1/requirements.md` → implementing file + function → test name → status |
| [phase1/implementation_review.md](phase1/implementation_review.md) | Component-by-component technical review: `config.py`, `exceptions.py`, `constants.py`, `providers/gemini.py`, `providers/manual.py`, `providers/null_provider.py`, `validation.py`, `metadata.py`, `service.py`, `local_builder.py` Wave 4 changes |
| [phase1/test_execution_report.md](phase1/test_execution_report.md) | Phase 1 test execution report — verbatim pytest output, pass/fail counts, skipped test explanation |
| [phase1/known_issues.md](phase1/known_issues.md) | Known issues KI-1 through KI-8 with severity ratings and resolution paths |
| [phase1/CHATGPT_REVIEW_PACKAGE.md](phase1/CHATGPT_REVIEW_PACKAGE.md) | Structured brief for external ChatGPT validation: project context, architecture decisions, exception hierarchy, test coverage summary, known issues, files to review, questions for the reviewer |

---

## Troubleshooting

### Builder health check fails (connection refused)

`local_builder.py` is not running. Start it:

```powershell
python local_builder.py
```

### n8n webhook returns 404

One of three causes:

1. **Workflow not imported** — import `workflow.json` via the n8n editor.
2. **Workflow not saved** — click **Save** after importing.
3. **Using the production URL with an inactive workflow** — use the test URL (`/webhook-test/visual-learning-studio`) for local development. The production URL (`/webhook/visual-learning-studio`) requires the workflow to be activated.

### Ollama not reachable

```powershell
# Check whether the Windows service is running
Get-Service -Name "Ollama" -ErrorAction SilentlyContinue

# Start it if stopped
Start-Service -Name "Ollama"

# Or start manually if no service was registered
ollama serve
```

### Model not found

```powershell
ollama list          # confirm model names and tags
ollama pull qwen3:4b
ollama pull qwen2.5:3b
```

The `model` field in the request body must match a name from `ollama list` exactly, including the tag (e.g., `qwen3:4b`, not `qwen3`).

### Port already in use

```powershell
# Find the PID occupying port 8765
netstat -ano | Select-String ":8765"
# Kill it
Stop-Process -Id <PID> -Force
```

Repeat for port 5678 (n8n) or 11434 (Ollama) as needed.

### Request times out

Ollama inference on `qwen3:4b` can take 30–120 s on a consumer GPU and longer on CPU-only machines. Try the lighter model:

```json
{ "topic": "RAG Architecture", "model": "qwen2.5:3b" }
```

### SVG, PNG, or PDF not generated

These files require optional tools. Check the response fields first: `rendering_mode`, `missing_artifacts`, and `dependency_hints` name exactly which artifacts are absent and which tool to install; `build_manifest.json` in the output folder carries the per-artifact error strings. Install the tools with:

```powershell
npm install
npx playwright install chromium
```

Without them the pipeline still completes. Open `index.html` in a browser and use **Print → Save as PDF** as an alternative to the PDF export.

### Python dependency error (ImportError)

`local_builder.py` uses only the standard library. An `ImportError` means the Python version is below 3.10, or the wrong interpreter is running. Check with `python --version`.

---

## Known Limitations

1. **LLM output reliability.** Ollama may produce structurally valid JSON with shallow, hallucinated, or inaccurate content. The builder validates structure strictly (types, required values, array shapes, nesting, and length caps) but performs no semantic validation. Review generated content before teaching or publication.
2. **Single-request concurrency.** `http.server.HTTPServer` does not handle concurrent requests. A second request while one is in progress will queue and may time out.
3. **LLM generation time.** At `temperature: 0.25`, `qwen3:4b` on a consumer GPU takes 30–120 s per request.
4. **Mermaid diagram quality.** The LLM generates the Mermaid source. Complex or malformed diagrams fail to render; the raw `.mmd` source is preserved as a fallback.
5. **Playwright requires ~300 MB.** The Chromium binary is large. If unavailable, use print-to-PDF from the browser.
6. **No retry logic.** A malformed Ollama response requires re-triggering the entire workflow. Rendering subprocess failures are not retried either, but they degrade the build mode instead of failing it.
7. **Dependency hints cannot distinguish a missing tool from a failing one.** When a rendered artifact is missing, the response appends an install hint even if the tool was found and crashed; the per-artifact error in `build_manifest.json` carries the real failure message.
8. **SVG structural validation is byte-substring based.** `_validate_svg()` checks for `<svg` plus a closing or self-closing marker rather than performing a full XML parse; a truncated SVG containing a self-closing element can pass the builder gate (the test suite's XML parse is stricter).
9. **Windows path in `run_pipeline.py`.** `.agents/tasks/mvp-output-rendering/run_pipeline.py` contains hardcoded absolute Windows paths and is not portable.
10. **Output is not version-controlled.** The `output/` directory is gitignored. Generated artefacts are local only. A per-build `build_manifest.json` exists inside each folder, but there is no cross-request index of all builds.
11. **Gemini and Canva steps are manual.** The pipeline does not produce final polished illustration images automatically.
12. **No authentication.** The builder and n8n webhook are loopback-only and have no authentication. The builder's `/review/collect` and `/review/analyze` endpoints run the review automation scripts and default to dry-run mode unless `REVIEW_LIVE_MODE=1` is set; do not expose these ports on a network interface.
13. **Endpoint smoke tests leave fixture output behind.** The regression suite seeds an artifacts fixture directory and writes real partial-output folders during failure-injection tests; repeated runs accumulate directories under `output/` and `automation/.artifacts/`.

---

## Future Roadmap

The items below are out of scope for this MVP. They are recorded as candidate next steps.

| Item | Description |
|---|---|
| Automated Gemini integration | Use Gemini API to generate illustration images from `illustration_prompts.md` without manual browser steps |
| Canva API integration | Automate infographic layout via the Canva Connect API |
| Retry logic | Add a retry loop in n8n (or the builder) for Ollama failures and malformed JSON |
| Concurrency | Replace `http.server.HTTPServer` with a multi-threaded or async server (e.g., FastAPI) for concurrent requests |
| Prompt versioning | Move the Ollama prompt out of `workflow.json` and into a versioned file, with a mechanism to update the workflow without manual re-import |
| Output index | A per-build `build_manifest.json` now exists inside every output folder; add a cross-request index linking every build to its folder, topic, model, and timestamp |
| Docker support | Containerise the Python builder and optionally n8n for reproducible setup on any OS |
| Web UI | Add a minimal form-based frontend so non-developer users can submit topics without editing JSON |
| Cloud deployment | Document a path to deploying the pipeline on a cloud VM or managed container service |
| Multi-language output validation | Validate that generated content actually appears in the requested language |
| Semantic content review | Integrate an automated accuracy check (e.g., a second LLM call) to flag hallucinated or unsupported claims |
