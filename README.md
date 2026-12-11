# Visual Learning Automation Studio — Local MVP

## Files
- `workflow.json`: import into n8n.
- `local_builder.py`: local asset-generation service.
- `render.js`, `package.json`: optional Playwright PNG/PDF renderer.
- `start_builder.bat`: starts the builder.
- `sample_request.json`: sample topic input.

## Architecture
Webhook -> Ollama `/api/generate` -> Code validation -> local builder `/build`.

Generated assets: `learning_content.json`, `explanations.md`, `architecture.mmd`, `illustration_prompts.md`, `index.html`, `architecture.svg`, `infographic.png`, `infographic.pdf`.

Gemini is a manual handoff in this MVP: prompts are saved and generated images can be placed in the topic `assets` folder. Canva Free is used for optional manual import/editing, not Autofill automation.

## Prerequisites
Windows 10/11, Python 3.10+, Node.js compatible with n8n, Ollama with `qwen3:4b`, and n8n self-hosted directly on Windows.

## Setup
1. Verify Ollama: `ollama list`. If needed: `ollama pull qwen3:4b`. Ollama must be running.
2. Start n8n: `npx n8n`; open `http://localhost:5678`.
3. Start the builder in a second terminal: `python local_builder.py` (or double-click `start_builder.bat`).
4. Check `http://127.0.0.1:8765/health`.
5. In n8n: Workflows -> Import from File -> select `workflow.json`; save.
6. Execute the workflow in test mode. Copy the Webhook Test URL shown by n8n. In PowerShell:
   ```powershell
   $body = Get-Content .\sample_request.json -Raw
   Invoke-RestMethod -Method Post -Uri "http://localhost:5678/webhook-test/visual-learning-studio" -ContentType "application/json" -Body $body
   ```
   Replace the URL if n8n displays a different test URL.
7. After testing, activate/publish the workflow and use its Production URL, typically `/webhook/visual-learning-studio`.

## Optional rendering tools
Mermaid CLI:
`npm install -g @mermaid-js/mermaid-cli`
`mmdc --version`

Playwright:
Run from this project folder:
`npm install`
`npx playwright install chromium`

Run automated output validation tests:
`python test_outputs.py`

Restart the builder. Without renderers, `.mmd` and `index.html` remain available; open HTML in Edge/Chrome and use Print -> Save as PDF.

## Node sequence
1. Topic Webhook — POST `/visual-learning-studio`.
2. Generate Content - Ollama — POST `http://127.0.0.1:11434/api/generate`.
3. Parse and Validate JSON — checks required fields.
4. Build Local Learning Package — POST `http://127.0.0.1:8765/build`.

## Request
Required: `topic`. Optional: `level`, `language`, `output`, `aspect_ratio`, `model`.

## Troubleshooting
- Port 11434 refused: start Ollama; check `ollama list` and model name.
- Port 8765 refused: start `local_builder.py`; check `/health`.
- Invalid JSON: retry, lower temperature, simplify the topic, or use a larger model.
- Mermaid failure: inspect `.mmd`; verify Mermaid CLI installation.
- PNG/PDF absent: install Playwright and Chromium, or print HTML manually.
- Slow inference: increase n8n HTTP Request timeout or reduce content size.

## Docker note
This workflow targets n8n running directly on Windows. In Docker, `127.0.0.1` points inside the container. Use `host.docker.internal` for host services and configure the builder to be reachable from the container with appropriate firewall controls. Do not expose it publicly.

## Security
The builder binds to loopback and has no authentication. Keep it local; do not port-forward the webhook or builder. Do not accept untrusted public input.

## Canva Free handoff
Review `index.html`, create a 1920x1080 Canva design, upload `architecture.svg` and Gemini-generated images, copy text from `explanations.md`, then export from Canva as PNG/PDF.

## MVP limitations
No automated Gemini website control, no Canva Free Autofill, and no web fact-checking/citation pass. Review content before teaching or publishing.
