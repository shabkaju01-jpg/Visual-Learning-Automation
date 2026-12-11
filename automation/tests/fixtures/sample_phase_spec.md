# Phase 1: Core Pipeline — Phase Specification

## Overview

Phase 1 establishes the foundational generation pipeline for the Visual Learning Automation Studio. This phase delivers a working end-to-end flow from topic input through AI content generation to rendered infographic output.

## Objectives

1. Accept a topic and difficulty level via HTTP POST `/build`.
2. Generate structured learning content via Ollama (qwen2.5:3b or qwen3:4b).
3. Render a Mermaid architecture diagram to SVG.
4. Produce an HTML infographic, PNG screenshot, and PDF export via Playwright.
5. Return a manifest of produced files with status and warnings.

## Requirements

### R1 — HTTP Interface
- `POST /build` accepts JSON with `topic` (string) and `content` (object).
- `GET /health` returns `{"status": "ok"}`.
- Input validated; malformed requests return HTTP 400 with descriptive error.

### R2 — Content Structure
The `content` object must include: `title`, `subtitle`, `learning_objective`, `introduction`, `key_concepts` (array), `workflow_steps` (array), `real_world_example`, `takeaways` (array), `interview_questions` (array), `mermaid_diagram` (string), `illustration_prompts` (array).

### R3 — File Output
Each build produces an isolated output folder named `<slug>-<timestamp>/` containing:
- `learning_content.json`
- `explanations.md`
- `architecture.mmd`
- `architecture.svg` (if mmdc available)
- `index.html`
- `infographic.png` (if Playwright available)
- `infographic.pdf` (if Playwright available)
- `illustration_prompts.md`

### R4 — Rendering Fallbacks
- If `mmdc` is not installed, save `.mmd` and add a warning; do not fail the build.
- If Playwright is not installed, skip PNG/PDF and add a warning; do not fail the build.
- Return `status: "completed_with_warnings"` when any fallback is triggered.

### R5 — Error Handling
- All exceptions caught and returned as `{"status": "error", "error": "<message>"}` with HTTP 400.
- No unhandled exceptions propagate to the client.

## Acceptance Criteria

- [ ] `POST /build` with a valid payload returns HTTP 200 and a manifest.
- [ ] Missing required fields return HTTP 400 with the field name in the error message.
- [ ] `GET /health` returns HTTP 200.
- [ ] Output folder contains at minimum `learning_content.json`, `explanations.md`, `index.html`.
- [ ] Warnings array is populated when optional renderers are absent.

## Out of Scope (Phase 1)

- Ollama integration (content is supplied by the caller in Phase 1).
- n8n workflow integration.
- Authentication.
- Multi-language support.
