# Visual Learning Automation Studio — Documentation Index

**Branch:** master  
**Last updated:** Stage 5 — Final Documentation and Quality Review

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
| Mermaid diagram rendering to SVG | Implemented (requires Mermaid CLI) |
| PNG screenshot and PDF export | Implemented (requires Playwright + Chromium) |
| Model selection per request (`qwen3:4b` / `qwen2.5:3b`) | Implemented |
| Health-check endpoint for startup verification | Implemented |
| Automated test suite (9 tests) | Implemented |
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

This enables `architecture.svg`, `infographic.png`, and `infographic.pdf` output. Without these tools, the pipeline still runs and produces the five core files.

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

The request takes 30–210 seconds to complete (most of that time is Ollama inference). A successful response looks like:

```json
{
  "status": "completed_with_warnings",
  "folder": "J:\\...\\output\\rag-architecture-20261211-143022",
  "files": [
    "learning_content.json",
    "explanations.md",
    "architecture.mmd",
    "illustration_prompts.md",
    "index.html"
  ],
  "rendered": {
    "architecture_svg": false,
    "png_pdf": false
  },
  "warnings": [
    "mmdc not installed; source .mmd saved",
    "Playwright not installed; open HTML and print to PDF"
  ]
}
```

With optional rendering tools installed, `architecture.svg`, `infographic.png`, and `infographic.pdf` are added to `files`, `rendered` values become `true`, and `warnings` is empty.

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

## Documentation Index

| File | Description |
|---|---|
| **[README.md](README.md)** (this file) | Project introduction, quick start, and documentation index |
| [01_PROJECT_OVERVIEW.md](01_PROJECT_OVERVIEW.md) | Problem statement, objectives, technology stack, repository structure, component responsibilities, implementation status, known limitations, and open questions |
| [02_SYSTEM_ARCHITECTURE.md](02_SYSTEM_ARCHITECTURE.md) | High-level and component architecture, Mermaid diagrams (system context, component, sequence, data flow, error handling), security considerations, and implemented vs. planned architecture summary |
| [03_INSTALLATION_AND_SETUP.md](03_INSTALLATION_AND_SETUP.md) | Full Windows setup guide — prerequisites, Python environment, Ollama installation, model pull, n8n startup, builder startup, port configuration, startup verification, and shutdown procedure |
| [04_WORKFLOW_AND_API.md](04_WORKFLOW_AND_API.md) | Request structure, field reference, webhook configuration, validation logic, workflow node descriptions, Python builder API endpoints, Ollama integration, document generation details, output storage, and error responses |
| [05_DOCUMENTATION_VALIDATION.md](05_DOCUMENTATION_VALIDATION.md) | Validation of all documentation (01–04 and this README) against source code — accuracy, Mermaid syntax, PowerShell commands, API endpoints, file paths, internal links, contradictions, security, and feature labelling |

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

These files require optional tools. Install them with:

```powershell
npm install
npx playwright install chromium
```

Without them the pipeline still completes. Open `index.html` in a browser and use **Print → Save as PDF** as an alternative to the PDF export.

### Python dependency error (ImportError)

`local_builder.py` uses only the standard library. An `ImportError` means the Python version is below 3.10, or the wrong interpreter is running. Check with `python --version`.

---

## Known Limitations

1. **LLM output reliability.** Ollama may produce structurally valid JSON with shallow, hallucinated, or inaccurate content. No semantic validation is performed. Review generated content before teaching or publication.
2. **Single-request concurrency.** `http.server.HTTPServer` does not handle concurrent requests. A second request while one is in progress will queue and may time out.
3. **LLM generation time.** At `temperature: 0.25`, `qwen3:4b` on a consumer GPU takes 30–120 s per request.
4. **Mermaid diagram quality.** The LLM generates the Mermaid source. Complex or malformed diagrams fail to render; the raw `.mmd` source is preserved as a fallback.
5. **Playwright requires ~300 MB.** The Chromium binary is large. If unavailable, use print-to-PDF from the browser.
6. **No retry logic.** A malformed Ollama response requires re-triggering the entire workflow.
7. **Windows path in `run_pipeline.py`.** `.agents/tasks/mvp-output-rendering/run_pipeline.py` contains hardcoded absolute Windows paths and is not portable.
8. **Output is not version-controlled.** The `output/` directory is gitignored. Generated artefacts are local only.
9. **Gemini and Canva steps are manual.** The pipeline does not produce final polished illustration images automatically.
10. **No authentication.** The builder and n8n webhook are loopback-only and have no authentication. Do not expose these ports on a network interface.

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
| Output manifest | Write a machine-readable index linking each request to its output folder, topic, model, and timestamp |
| Docker support | Containerise the Python builder and optionally n8n for reproducible setup on any OS |
| Web UI | Add a minimal form-based frontend so non-developer users can submit topics without editing JSON |
| Cloud deployment | Document a path to deploying the pipeline on a cloud VM or managed container service |
| Multi-language output validation | Validate that generated content actually appears in the requested language |
| Semantic content review | Integrate an automated accuracy check (e.g., a second LLM call) to flag hallucinated or unsupported claims |
