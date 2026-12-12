# Visual Learning Automation Studio — Installation and Setup

**Document version:** Stage 3 — Installation and Execution, refreshed for Phase 0 corrections  
**Branch:** phase/0-corrections  
**OS target:** Windows 10 / 11 (PowerShell)  
**Authored:** 2026-12-11; refreshed 2026-12-12

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Python Environment Setup](#2-python-environment-setup)
3. [Project Dependency Installation](#3-project-dependency-installation)
4. [Ollama Installation and Configuration](#4-ollama-installation-and-configuration)
5. [Model Verification](#5-model-verification)
6. [n8n Startup](#6-n8n-startup)
7. [Local Builder Startup](#7-local-builder-startup)
8. [Environment Configuration](#8-environment-configuration)
9. [Port Configuration](#9-port-configuration)
10. [Application Startup Verification](#10-application-startup-verification)
11. [Shutdown Procedure](#11-shutdown-procedure)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Prerequisites

All three runtime components must be installed before the first run. None requires a cloud account or internet access after the initial setup.

### Required software

| Component | Minimum version | Purpose | Download |
|---|---|---|---|
| Python | 3.10 | Runs `local_builder.py` | https://www.python.org/downloads/ |
| Node.js | LTS (18+) | Required by n8n; enables optional rendering tools | https://nodejs.org/ |
| Ollama | Latest stable | Local LLM inference | https://ollama.com |

### Verify installations

Open a PowerShell terminal and run each check:

```powershell
# Confirm Python version
python --version
# Example output (not verified): Python 3.12.10

# Confirm Node.js
node --version
# Example output (not verified): v22.11.0

# Confirm npm (bundled with Node.js)
npm --version
# Example output (not verified): 10.9.0

# Confirm Ollama CLI is on PATH
ollama --version
# Example output (not verified): ollama version is 0.5.1
```

If any command reports `not recognized`, complete the missing installation and reopen PowerShell so PATH changes take effect.

### Python in PATH

The Python installer has an option labelled **"Add Python to PATH"** on the first screen. Enable it before clicking Install. If Python was already installed without this option, add it manually:

```powershell
# Check whether python resolves from PATH
(Get-Command python -ErrorAction SilentlyContinue).Source
# Should print the full path to python.exe, e.g. C:\Python312\python.exe
```

If the command returns nothing, re-run the Python installer and choose **Modify → Add Python to environment variables**.

---

## 2. Python Environment Setup

`local_builder.py` uses only the Python standard library. No virtual environment is strictly required, but using one is recommended to keep the project isolated.

### Option A — Virtual environment (recommended)

```powershell
# Navigate to the project root
cd "j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP"

# Create the virtual environment
python -m venv .venv

# Activate it
.\.venv\Scripts\Activate.ps1

# Verify activation — the prompt should show (.venv)
python --version
# Example output (not verified): Python 3.12.10
```

> **Note on execution policy:** If `Activate.ps1` is blocked, PowerShell's execution policy may need to be relaxed for the current session:
>
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```
>
> This change applies to the current user only and does not affect system policy.

### Option B — Use the system Python directly

If you prefer not to use a virtual environment, run `python local_builder.py` directly from the project root. All commands in this guide work either way.

---

## 3. Project Dependency Installation

### Python dependencies

There are no external Python dependencies. `local_builder.py` imports only standard-library modules:

```
http.server   pathlib   datetime   json   re   html   subprocess   shutil   uuid   os
```

No `pip install` step is required.

### Node.js dependencies (optional rendering tools)

The optional SVG, PNG, and PDF renderers are defined as `devDependencies` in `package.json`:

| Package | Version | Purpose |
|---|---|---|
| `@mermaid-js/mermaid-cli` | ^12.2.0 | Converts `.mmd` Mermaid source to `architecture.svg` |
| `playwright` | ^1.66.0 | Headless Chromium for `infographic.png` and `infographic.pdf` |

Install them from the project root:

```powershell
cd "j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP"
npm install
```

> **Observed output (Phase 0 corrections run, see `docs/phase0/test_execution_report.md`):**
> ```text
> npm install --no-audit --no-fund
> installed @mermaid-js/mermaid-cli 12.2.0 and playwright 1.66.0 (24 packages)
> ```

After `npm install`, install the Playwright Chromium browser:

```powershell
npx playwright install chromium
```

> **Observed output (Phase 0 corrections run):**
> ```text
> Chromium 160.0.8195.19 (playwright build v1259) downloaded to
> C:\Users\<user>\AppData\Local\ms-playwright\chromium-1259
> Chromium Headless Shell 160.0.8195.19 downloaded to
> C:\Users\<user>\AppData\Local\ms-playwright\chromium_headless_shell-1259
> ```

The Chromium download is approximately 300 MB.

**If rendering still fails after installation**, check for a corrupt browser cache. During the Phase 0 dependency restoration, both Playwright browser caches were missing `icudtl.dat`, and every Chromium launch failed with `Invalid file descriptor to ICU data received`. The fix was to delete the affected directories (`%LOCALAPPDATA%\ms-playwright\chromium-*` and `chromium_headless_shell-*`) and re-run `npx playwright install chromium`; the Puppeteer Chrome cache under `%USERPROFILE%\.cache\puppeteer\chrome\` may need the same treatment (`npx puppeteer browsers install chrome` restores it). For SVG rendering, `local_builder.py` pins `PUPPETEER_EXECUTABLE_PATH` to the newest Playwright Chromium when the variable is unset, so mmdc works even when Puppeteer's own Chrome cannot launch; set `PUPPETEER_EXECUTABLE_PATH` yourself only if you need to override that.

**Without these tools:** `local_builder.py` still runs fully. The pipeline writes `learning_content.json`, `explanations.md`, `architecture.mmd`, `illustration_prompts.md`, `index.html`, and `build_manifest.json`. The response reports `rendering_mode: "source_only"`, lists `architecture.svg`, `infographic.png`, and `infographic.pdf` in `missing_artifacts` with matching `dependency_hints`, and records those artifacts as `failed` entries in the build manifest. The status is `completed_with_warnings`, never `completed`.

#### Optional: global Mermaid CLI

If you want `mmdc` available globally (not just inside this project), install it separately:

```powershell
npm install -g @mermaid-js/mermaid-cli
mmdc --version
# Example output (not verified): 12.2.0
```

`local_builder.py` prefers the project-local `node_modules/.bin/mmdc.cmd`, then falls back to a global `mmdc`, then to `npx mmdc`. All three paths work.

---

## 4. Ollama Installation and Configuration

### Install Ollama

Download the Windows installer from https://ollama.com and run it. The installer adds the `ollama` CLI to PATH and registers a background Windows service.

**After installation, Ollama typically starts automatically as a background service.** You do not need to run `ollama serve` manually in a separate terminal. The service listens on `http://127.0.0.1:11434`.

### Verify the service is reachable

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:11434/" -Method Get
# Example output (not verified): Ollama is running
```

If the request fails (connection refused), Ollama is not yet running. See [Troubleshooting → Ollama service not running](#ollama-service-not-running).

### Pull the required models

Both models must be downloaded before first use. This requires internet access and may take several minutes depending on your connection speed.

```powershell
ollama pull qwen3:4b
# Example output (not verified):
# pulling manifest
# pulling 6e9b4a2a1f28... 100% ▕█████████████████████▏ 2.6 GB
# verifying sha256 digest
# writing manifest
# success

ollama pull qwen2.5:3b
# Example output (not verified):
# pulling manifest
# pulling 357c0b9d3ad9... 100% ▕█████████████████████▏ 1.9 GB
# verifying sha256 digest
# writing manifest
# success
```

Approximate download sizes:
- `qwen3:4b` — approximately 2.6 GB
- `qwen2.5:3b` — approximately 1.9 GB

---

## 5. Model Verification

After pulling, confirm that both models appear in Ollama's model list:

```powershell
ollama list
```

> **Example output (not verified):**
> ```
> NAME              ID              SIZE      MODIFIED
> qwen3:4b          ...             2.6 GB    2 minutes ago
> qwen2.5:3b        ...             1.9 GB    1 minute ago
> ```

Both model names must match exactly: `qwen3:4b` and `qwen2.5:3b`. The n8n workflow defaults to `qwen3:4b`; the caller may override it by including `"model": "qwen2.5:3b"` in the POST body.

### Test a model directly

You can run a quick inference test to confirm the model is working before starting the full pipeline:

```powershell
ollama run qwen3:4b "Reply with only the word: OK"
# Example output (not verified): OK
```

Type `/bye` to exit the interactive prompt, or press `Ctrl+C`.

---

## 6. n8n Startup

### Start n8n

Open a dedicated PowerShell terminal (keep it open — this process runs continuously):

```powershell
npx n8n
```

> **Example output (not verified):**
> ```
> ...
> Editor is now accessible via:
> http://localhost:5678/
>
> Press "o" to open in Browser, "ctrl + c" to quit
> ```

n8n binds to port 5678.

### Open the n8n editor

Navigate to http://localhost:5678 in your browser. On first launch, n8n will prompt you to create a local account or sign in. Complete that step.

### Import the workflow

The n8n workflow definition is in `workflow.json` at the project root. It must be imported into n8n before use.

1. In the n8n editor, click **Workflows** in the left sidebar.
2. Click the **⋮** (three-dot) menu or the **Import** button, then choose **Import from file**.
3. Select `workflow.json` from the project root.
4. Click **Save** in the top-right corner of the workflow editor.

> **Important:** The workflow is imported with `"active": false`. It is available in test mode immediately, but it must be activated (toggle the **Active** switch at the top of the editor) before it responds on the production webhook URL.

### Webhook URLs

| Mode | URL | When to use |
|---|---|---|
| Test | `http://localhost:5678/webhook-test/visual-learning-studio` | While the workflow is open in the editor or inactive; used for development |
| Production | `http://localhost:5678/webhook/visual-learning-studio` | After activating the workflow via the toggle |

For local development, the test URL is sufficient. Use the test URL in all PowerShell commands in this guide unless you have explicitly activated the workflow.

---

## 7. Local Builder Startup

`local_builder.py` is the Python HTTP service that generates output files. It binds to `http://127.0.0.1:8765` and must be running before any pipeline request is submitted.

### Start the builder

Open a second dedicated PowerShell terminal and run:

```powershell
cd "j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP"
python local_builder.py
```

> **Expected console output:**
> ```
> VLAS builder listening at http://127.0.0.1:8765
> ```

The process runs in the foreground. Leave this terminal open.

### Alternative: batch launcher

If you prefer not to use a terminal, double-click `start_builder.bat` in File Explorer. It opens a command prompt, changes to the project directory, and starts the builder.

### Output directory

On startup, the builder creates the `output/` directory next to `local_builder.py` if it does not already exist. Each request creates a subdirectory named `<topic-slug>-<YYYYMMDD-HHMMSS>-<hex6>/`, where the six hex characters come from the build's UUID execution ID, so two builds for the same topic never share a folder. Each build also writes `build_manifest.json` inside its folder describing every artifact it produced.

The `output/` directory is listed in `.gitignore` and is not tracked by git.

---

## 8. Environment Configuration

VLAS has no environment variables or `.env` file. All configuration is embedded in source files and the n8n workflow definition.

### Key configuration points and where they live

| Setting | Value | Location | How to change |
|---|---|---|---|
| Builder bind address | `127.0.0.1` | `local_builder.py` — `HTTPServer(("127.0.0.1", 8765), H)` | Edit source (loopback only by design) |
| Builder port | `8765` | `local_builder.py` — same line | Edit source; also update n8n node 4 URL |
| Builder URL in n8n | `http://127.0.0.1:8765/build` | `workflow.json` — node 4 | Re-import workflow after editing |
| Ollama URL | `http://127.0.0.1:11434` | `workflow.json` — node 2 | Re-import workflow after editing |
| Default LLM model | `qwen3:4b` | `workflow.json` — node 2 | Override per request with `"model"` field |
| LLM temperature | `0.25` | `workflow.json` — node 2 | Edit and re-import workflow |
| n8n HTTP timeout | 300,000 ms | `workflow.json` — nodes 2 and 4 | Edit and re-import workflow |
| Output directory | `output/` (relative to `local_builder.py`) | `local_builder.py` — `OUT = ROOT / "output"` | Edit source |

No secrets, API keys, or credentials are stored in any configuration file. The pipeline is intentionally credential-free.

---

## 9. Port Configuration

Three ports are used. All traffic stays on the loopback interface.

| Service | Port | URL | Configured in |
|---|---|---|---|
| n8n | 5678 | http://localhost:5678 | n8n default; set via `N8N_PORT` env var if needed |
| Ollama | 11434 | http://127.0.0.1:11434 | Ollama default; not configurable via VLAS source |
| Python local builder | 8765 | http://127.0.0.1:8765 | `local_builder.py` source |

### Check which ports are in use

Before starting any service, confirm the port is free:

```powershell
# Check port 5678 (n8n)
netstat -ano | Select-String ":5678"

# Check port 8765 (builder)
netstat -ano | Select-String ":8765"

# Check port 11434 (Ollama)
netstat -ano | Select-String ":11434"
```

A result with state `LISTENING` means another process is already using that port. See [Troubleshooting → Port already in use](#port-already-in-use) for resolution steps.

### Changing n8n's port

If port 5678 is taken, you can redirect n8n to a different port using an environment variable before starting it:

```powershell
$env:N8N_PORT = "5679"
npx n8n
```

After changing the port, update the webhook URL in your test commands accordingly.

---

## 10. Application Startup Verification

Run these checks in order after all three services are running.

### Step 1 — Verify the Python builder health endpoint

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -Method Get
```

> **Expected output (implemented):**
> ```
> status  : ok
> service : vlas-builder
> output  : J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\output
> ```

A `Connection refused` error means `local_builder.py` is not running. Start it first.

### Step 2 — Verify Ollama is reachable

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:11434/" -Method Get
```

> **Example output (not verified):** `Ollama is running`

### Step 3 — Verify n8n is reachable

```powershell
Invoke-RestMethod -Uri "http://localhost:5678/" -Method Get
```

> **Example output (not verified):** A JSON response or redirect page from n8n.

Alternatively, open http://localhost:5678 in your browser — the n8n editor should load.

### Step 4 — Send a test request through the full pipeline

Use `sample_request.json` from the project root:

```powershell
$body = Get-Content ".\sample_request.json" -Raw
Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:5678/webhook-test/visual-learning-studio" `
  -ContentType "application/json" `
  -Body $body
```

> **Example of a source-only response (rendering tools not installed):**
> ```text
> status            : completed_with_warnings
> execution_id      : 3f2c1a90-6f9d-4f52-9d1e-2c7ba51f4083
> folder            : J:\...\output\rag-architecture-20261212-093018-4b68c0
> files             : {learning_content.json, explanations.md, architecture.mmd, illustration_prompts.md, index.html, build_manifest.json}
> rendered          : @{architecture_svg=False; infographic_png=False; infographic_pdf=False}
> warnings          : {mmdc not found — SVG not generated; source .mmd saved, Playwright not installed — PNG/PDF not generated; open HTML and print to PDF}
> missing_artifacts : {architecture.svg, infographic.png, infographic.pdf}
> dependency_hints  : {mmdc not found — run: npm install ..., Playwright not installed — run: npm install && npx playwright install chromium}
> rendering_mode     : source_only
> ```
>
> **Example of a full-mode response (rendering tools installed), as observed during the Phase 0 regression run:**
> ```text
> status            : completed
> execution_id      : 7d21e4c0-1b8f-4a3e-9c57-0f4d2a91b3e6
> folder            : J:\...\output\regression-test-topic-20261212-093018-4b68c0
> files             : {learning_content.json, explanations.md, architecture.mmd, illustration_prompts.md, index.html, architecture.svg, infographic.png, infographic.pdf, build_manifest.json}
> rendered          : @{architecture_svg=True; infographic_png=True; infographic_pdf=True}
> warnings          : {}
> missing_artifacts : {}
> dependency_hints  : {}
> rendering_mode     : full
> ```

> **Note on timing:** The request takes 30–210 seconds to complete, depending on the model and hardware. This is normal. The n8n node has a 300-second timeout; Ollama inference at `temperature: 0.25` on `qwen3:4b` typically completes within 120 seconds on a mid-range GPU.

### Step 5 — Confirm output files were written

```powershell
# List the most recent output folder
Get-ChildItem ".\output" | Sort-Object LastWriteTime | Select-Object -Last 1
# Then list its contents
Get-ChildItem (Get-ChildItem ".\output" | Sort-Object LastWriteTime | Select-Object -Last 1 -ExpandProperty FullName)
```

> **Observed output (full-mode build from the Phase 0 regression run):**
> ```text
>     Directory: J:\...\output\regression-test-topic-20261212-093018-4b68c0
>
> Mode                LastWriteTime         Length Name
> ----                -------------         ------
> d----               ...                          assets
> -a---               ...                  19 architecture.mmd
> -a---               ...              196116 architecture.svg
> -a---               ...                1198 build_manifest.json
> -a---               ...                 418 explanations.md
> -a---               ...                  75 illustration_prompts.md
> -a---               ...                3188 index.html
> -a---               ...               81145 infographic.pdf
> -a---               ...              198956 infographic.png
> -a---               ...                 894 learning_content.json
> ```

A degraded or source-only build shows the same listing minus the rendered files (`architecture.svg`, `infographic.png`, `infographic.pdf`); the build manifest records those artifacts as `failed` entries with error strings.

### Step 6 — Run the automated test suites

Two suites validate the builder; run them from the project root with the builder running on port 8765. On the Phase 0 machine the working interpreter was `py -3.11` (the default `py` target had a broken stdlib install); use whichever interpreter runs `local_builder.py` successfully:

```powershell
py -3.11 test_outputs.py     # output artifact suite
py -3.11 test_regression.py  # builder endpoint and validation regression suite
```

> **Observed output (Phase 0 corrections run):**
> ```text
> Ran 22 tests in 10.399s   # test_outputs.py — OK, 0 failures, 0 skips
> Ran 33 tests in 77.197s   # test_regression.py — OK, 0 failures, 0 skips
> ```

The output suite performs a fresh in-process build and validates every artifact type, the build manifest, the unique folder naming, and the degraded/source-only contracts (forced by patching the tool resolvers, so they assert deterministically on any machine). The regression suite exercises the live HTTP endpoints: `/health`, `/build` (success shape, validation 400s with `details`, unique output folders), and the `/review/collect` and `/review/analyze` smoke contracts.

The development-review automation also has an end-to-end cycle test:

```powershell
py -3.11 automation\tests\test_full_cycle.py
```

> **Observed output (Phase 0 corrections run):** `Results: 18 PASS, 0 FAIL — CYCLE TEST: ALL PASSED`.

Verbatim logs for all three runs are preserved in `.agents/tasks/phase0-corrections/` and summarised in `docs/phase0/test_execution_report.md`.

---

## 11. Shutdown Procedure

### Stop the Python builder

In the terminal running `local_builder.py`, press `Ctrl+C`.

> **Example output (not verified):**
> ```
> ^C
> Keyboard interrupt received, exiting.
> ```

### Stop n8n

In the terminal running `npx n8n`, press `Ctrl+C`.

### Stop Ollama

**If Ollama is running as a Windows background service** (the default after installation), it continues running after you close any terminal. You do not need to stop it unless you want to conserve resources.

To stop the Ollama service from PowerShell:

```powershell
Stop-Service -Name "Ollama" -Force
# Then verify it stopped
Get-Service -Name "Ollama"
# Example output (not verified): Stopped  Ollama
```

Alternatively, right-click the Ollama icon in the system tray and choose **Quit Ollama**.

**If Ollama was started manually** with `ollama serve` in a terminal, press `Ctrl+C` in that terminal.

### Full shutdown sequence

```
1. Ctrl+C in the builder terminal (local_builder.py)
2. Ctrl+C in the n8n terminal (npx n8n)
3. Stop the Ollama service (optional — only if you need to free port 11434 or RAM)
```

No data is lost: all generated output is in the `output/` directory on disk.

---

## 12. Troubleshooting

### Port already in use

**Symptom:** Starting `local_builder.py` or n8n fails with an `address already in use` error.

```powershell
# Find the process using port 8765 (builder)
netstat -ano | Select-String ":8765"
# Example output (not verified):
#   TCP    127.0.0.1:8765    0.0.0.0:0    LISTENING    15432

# Find and stop the process by PID
Stop-Process -Id 15432 -Force
```

For port 5678 (n8n), do the same with `:5678`. If stopping the process is not appropriate, change n8n's port as described in [Section 9](#9-port-configuration) or edit `local_builder.py` to use a different port and update the corresponding URL in `workflow.json`.

---

### Ollama service not running

**Symptom:** `Invoke-RestMethod -Uri http://127.0.0.1:11434/` fails with `Unable to connect`.

**Check whether the Windows service exists:**

```powershell
Get-Service -Name "Ollama" -ErrorAction SilentlyContinue
```

If the service is listed but stopped:

```powershell
Start-Service -Name "Ollama"
```

If no service is found, Ollama may have been installed without the service option. Start it manually:

```powershell
ollama serve
```

> **Example output (not verified):**
> ```
> time=2026-12-11T14:30:00.000+05:30 level=INFO source=server.go msg="Listening on 127.0.0.1:11434 (version 0.5.1)"
> ```

Confirm the service is now reachable:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:11434/" -Method Get
```

---

### Model unavailable

**Symptom:** n8n returns an error from Ollama such as `model 'qwen3:4b' not found` or the pipeline fails at the Generate Content node.

**Check which models are locally available:**

```powershell
ollama list
```

If `qwen3:4b` or `qwen2.5:3b` does not appear, pull it:

```powershell
ollama pull qwen3:4b
ollama pull qwen2.5:3b
```

**Check the model name in your request body.** The `model` field in `sample_request.json` must match a name from `ollama list` exactly, including the tag (e.g., `qwen3:4b`, not `qwen3`).

---

### n8n webhook not registered

**Symptom:** `Invoke-RestMethod` to the webhook URL returns HTTP 404 or `The requested webhook ... is not registered`.

**Common causes:**

1. **Workflow not imported.** Import `workflow.json` via the n8n editor (Workflows → Import from file).
2. **Workflow not saved after import.** Click **Save** in the editor after importing.
3. **Using the production URL with an inactive workflow.** The production URL (`/webhook/visual-learning-studio`) requires the workflow to be **activated** (the Active toggle in the top-right of the editor). For testing, always use the test URL (`/webhook-test/visual-learning-studio`), which works without activation.
4. **Workflow was imported into a different n8n instance.** Confirm you are connected to `http://localhost:5678` and not a different host or port.

```powershell
# Confirm n8n is responding on the expected port
Invoke-RestMethod -Uri "http://localhost:5678/" -Method Get
```

---

### Python dependency failures

**Symptom:** `python local_builder.py` exits with an `ImportError` or `ModuleNotFoundError`.

`local_builder.py` uses only the Python standard library. If an import fails, the installed Python version is likely below 3.10, or the script is being run with the wrong Python interpreter.

```powershell
# Confirm the Python version that will run the script
python --version
# Should report 3.10 or higher

# If multiple Python versions are installed, be explicit
py -3.12 local_builder.py
```

If `start_builder.bat` was used and fails silently, run the builder from a PowerShell terminal instead to see the error message.

---

### Connection failures between services

**Symptom:** The pipeline stalls or n8n reports an HTTP error at node 2 (Ollama) or node 4 (builder).

**Builder not reachable from n8n (node 4 failure):**

```powershell
# Confirm builder health
Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -Method Get
```

If this fails, `local_builder.py` is not running. Start it in a separate terminal and retry.

**Ollama not reachable from n8n (node 2 failure):**

```powershell
# Confirm Ollama API
Invoke-RestMethod -Uri "http://127.0.0.1:11434/" -Method Get
```

If this fails, follow [Ollama service not running](#ollama-service-not-running) above.

**Timeout errors:** The n8n HTTP nodes have a 300-second timeout. If Ollama inference takes longer than this (possible on CPU-only machines), the node will time out before Ollama responds. Options:

- Use the lighter `qwen2.5:3b` model: add `"model": "qwen2.5:3b"` to the request body.
- Increase the timeout in `workflow.json` (nodes 2 and 4, `options.timeout` field), re-import the workflow.
- Simplify the topic or reduce the requested content detail in the prompt (`prompts.md`).

**Mermaid CLI or Playwright failures:** These are non-fatal. The pipeline completes with a `completed_with_warnings` status, and the response `warnings` array lists what was skipped. The five core output files are always written regardless.

---

### Quick reference — startup order

```
1. Ollama       — already running as a Windows service (verify with ollama list)
2. n8n          — npx n8n  (port 5678)
3. builder      — python local_builder.py  (port 8765)
4. Verify       — GET http://127.0.0.1:8765/health
5. Send request — POST http://localhost:5678/webhook-test/visual-learning-studio
```
