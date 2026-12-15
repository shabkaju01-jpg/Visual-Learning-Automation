# Visual Learning Automation Studio — Workflow and API Documentation

**Document version:** Stage 4 — Workflow and API  
**Branch:** master  
**Source files read:** `workflow.json`, `local_builder.py`, `sample_request.json`, `docs/01_PROJECT_OVERVIEW.md`, `docs/02_SYSTEM_ARCHITECTURE.md`, `docs/03_INSTALLATION_AND_SETUP.md`  
**Authored:** 2026-12-11

---

## Table of Contents

1. [User Request Structure](#1-user-request-structure)
2. [sample_request.json Field Reference](#2-sample_requestjson-field-reference)
3. [n8n Webhook Configuration](#3-n8n-webhook-configuration)
4. [Webhook Input Validation](#4-webhook-input-validation)
5. [Workflow Execution Steps](#5-workflow-execution-steps)
6. [Python Builder Integration](#6-python-builder-integration)
7. [Ollama Request and Response Processing](#7-ollama-request-and-response-processing)
8. [Document Generation](#8-document-generation)
9. [Output Storage](#9-output-storage)
10. [Error Responses](#10-error-responses)
11. [End-to-End Sequence Diagram](#11-end-to-end-sequence-diagram)
12. [API Endpoint Reference](#12-api-endpoint-reference)

---

## 1. User Request Structure

A VLAS pipeline run starts with a single HTTP POST to the n8n webhook. The request body is a flat JSON object with one required field and five optional fields.

### Request schema

| Field | Type | Required | Default used by node 3 | Description |
|---|---|---|---|---|
| `topic` | string | **Yes** | — | The technical topic to generate learning content for |
| `level` | string | No | `"Beginner to Intermediate"` | Target learner difficulty level |
| `language` | string | No | `"English"` | Language for the generated content |
| `output` | string | No | `"Educational Infographic"` | Intended output format descriptor (informational only) |
| `aspect_ratio` | string | No | `"16:9"` | Intended rendering aspect ratio (informational only) |
| `model` | string | No | `"qwen3:4b"` | Ollama model name to use for inference |

> **Source:** `workflow.json` node 3 `jsCode` field — defaults are set there:
> ```javascript
> level: input.level || 'Beginner to Intermediate',
> language: input.language || 'English',
> output: input.output || 'Educational Infographic',
> aspect_ratio: input.aspect_ratio || '16:9'
> ```
> The `model` default is set in node 2 `jsonBody`:
> ```javascript
> model: ($json.body.model || 'qwen3:4b')
> ```

### Input validation rules (node 1 / node 3)

- `topic` must be present and non-empty. n8n node 3 will propagate it verbatim; `local_builder.py` raises `ValueError("Request must include topic and content object")` if `topic` is falsy.
- All other fields are optional strings. No type or length enforcement is applied by the webhook at this stage — Ollama generates the content regardless of level or language values, as they are interpolated into the prompt string.
- `model` must match an Ollama model name that is locally available (output of `ollama list`). An unrecognised model name causes Ollama to return an error response, which surfaces at node 2.
- Body size: `local_builder.py` enforces `1 byte ≤ Content-Length ≤ 2,000,000 bytes` on the `/build` endpoint. The n8n webhook (node 1) has no body-size limit defined in `workflow.json`.

### PowerShell example

```powershell
$body = Get-Content ".\sample_request.json" -Raw
Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:5678/webhook-test/visual-learning-studio" `
  -ContentType "application/json" `
  -Body $body
```

---

## 2. sample_request.json Field Reference

The file `sample_request.json` at the project root is the canonical example request body. Its actual contents, read verbatim from the file, are:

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

### Field-by-field notes

| Field | Value in file | Where consumed |
|---|---|---|
| `topic` | `"RAG Architecture"` | n8n node 2 prompt injection; n8n node 3 payload reconstruction; `local_builder.py` folder naming (`slug()`) |
| `level` | `"Beginner to Intermediate"` | n8n node 2 prompt injection (`Level: ...`) |
| `language` | `"English"` | n8n node 2 prompt injection (`Language: ...`) |
| `output` | `"Educational Infographic"` | n8n node 3 — passed through to builder payload; not used in rendering logic |
| `aspect_ratio` | `"16:9"` | n8n node 3 — passed through; HTML infographic is hardcoded to 1600×900 px; this field is informational |
| `model` | `"qwen3:4b"` | n8n node 2 — sets `model` field in Ollama API request; overrides the default |

### Minimal valid request

Only `topic` is strictly required. All other fields have defaults applied by node 3:

```json
{
  "topic": "RAG Architecture"
}
```

### Alternative model override

To use the lighter model:

```json
{
  "topic": "RAG Architecture",
  "level": "Beginner to Intermediate",
  "language": "English",
  "output": "Educational Infographic",
  "aspect_ratio": "16:9",
  "model": "qwen2.5:3b"
}
```

---

## 3. n8n Webhook Configuration

The VLAS n8n workflow is defined in `workflow.json` at the project root. It must be imported into the running n8n instance before use.

### Workflow metadata

| Property | Value (from `workflow.json`) |
|---|---|
| Name | `Visual Learning Automation Studio - Local MVP` |
| `versionId` | `vlas-local-mvp-v1` |
| `active` (at import) | `false` |
| `executionOrder` | `v1` |
| `saveManualExecutions` | `true` |

### Webhook node parameters (node 1 — `Topic Webhook`)

| Parameter | Value (from `workflow.json`) |
|---|---|
| Node ID | `1c1a5b36-1a8e-4f7a-8d4d-01a2b3c4d501` |
| Node type | `n8n-nodes-base.webhook` v2.1 |
| `httpMethod` | `POST` |
| `path` | `visual-learning-studio` |
| `responseMode` | `lastNode` |
| `webhookId` | `vlas-local-topic-webhook` |

The `responseMode: lastNode` setting means the webhook holds the HTTP connection open and returns the response only after all downstream nodes have completed. The caller receives the Python builder's JSON as the final HTTP response.

### Webhook URLs

| Mode | URL | When available |
|---|---|---|
| Test | `http://localhost:5678/webhook-test/visual-learning-studio` | While the workflow is open in the n8n editor, or any time n8n is running (workflow does not need to be active) |
| Production | `http://localhost:5678/webhook/visual-learning-studio` | Only after the workflow is activated (the **Active** toggle in the editor is switched on) |

> **Important:** The workflow is imported with `"active": false`. For local development, always use the test URL. The production URL returns HTTP 404 until the workflow is activated.

### How to import the workflow

1. Start n8n: `npx n8n`
2. Open the editor at `http://localhost:5678`.
3. Click **Workflows** in the left sidebar.
4. Use the **Import** option to load `workflow.json` from the project root.
5. Click **Save** in the top-right of the editor.

---

## 4. Webhook Input Validation

Validation occurs at two points: within the n8n workflow (node 3) and inside `local_builder.py` (the `build()` function).

### n8n node 3 — Parse and Validate JSON

This node runs inline JavaScript (read verbatim from `workflow.json`):

```javascript
const response = $input.first().json.response;
if (!response || typeof response !== 'string')
  throw new Error('Ollama response missing. Check Ollama and model availability.');

let content;
try { content = JSON.parse(response); }
catch(e) { throw new Error('Ollama returned invalid JSON: ' + e.message); }

const required = [
  'title', 'subtitle', 'learning_objective', 'introduction',
  'key_concepts', 'workflow_steps', 'real_world_example',
  'takeaways', 'interview_questions', 'mermaid_diagram', 'illustration_prompts'
];
const missing = required.filter(k => content[k] === undefined || content[k] === null);
if (missing.length) throw new Error('Missing fields: ' + missing.join(', '));

for (const k of ['key_concepts', 'workflow_steps', 'takeaways', 'interview_questions', 'illustration_prompts'])
  if (!Array.isArray(content[k])) throw new Error(k + ' must be an array.');

const input = $('Topic Webhook').first().json.body || {};
return [{json: {
  topic: input.topic,
  level: input.level || 'Beginner to Intermediate',
  language: input.language || 'English',
  output: input.output || 'Educational Infographic',
  aspect_ratio: input.aspect_ratio || '16:9',
  content
}}];
```

**Checks performed by node 3:**

| Check | Error message if it fails |
|---|---|
| `response` field exists and is a string | `"Ollama response missing. Check Ollama and model availability."` |
| `response` parses as valid JSON | `"Ollama returned invalid JSON: <parse error message>"` |
| All 11 required content fields are present and non-null | `"Missing fields: <comma-separated list>"` |
| `key_concepts` is an array | `"key_concepts must be an array."` |
| `workflow_steps` is an array | `"workflow_steps must be an array."` |
| `takeaways` is an array | `"takeaways must be an array."` |
| `interview_questions` is an array | `"interview_questions must be an array."` |
| `illustration_prompts` is an array | `"illustration_prompts must be an array."` |

Errors from this node propagate back through the n8n webhook as execution failures. The pipeline stops at this point; the Python builder is not called.

### local_builder.py — build() function

After node 3 passes, the Python builder applies a second validation layer:

```python
if not isinstance(p, dict) or not p.get("topic") or not isinstance(p.get("content"), dict):
    raise ValueError("Request must include topic and content object")
c = p["content"]
required = ["title","subtitle","learning_objective","introduction","key_concepts",
            "workflow_steps","real_world_example","takeaways","interview_questions",
            "mermaid_diagram","illustration_prompts"]
miss = [k for k in required if k not in c]
if miss:
    raise ValueError("Missing fields: " + ", ".join(miss))
```

**Checks performed by `build()`:**

| Check | Error if it fails |
|---|---|
| Body is a dict | `ValueError("Request must include topic and content object")` |
| `topic` field is truthy | Same as above |
| `content` is a dict | Same as above |
| All 11 content fields are present (key existence check) | `ValueError("Missing fields: <comma-separated list>")` |
| Body size (enforced by `do_POST`) | `ValueError("Body must be 1 byte to 2 MB")` |

Errors from `build()` are caught by `do_POST` and returned as HTTP 400 with `{"status": "error", "error": "<message>"}`.

### Content schema required by both node 3 and build()

Both validators check for the same 11 required fields in the `content` object:

| Field | Expected type | Array element shape |
|---|---|---|
| `title` | string | — |
| `subtitle` | string | — |
| `learning_objective` | string | — |
| `introduction` | string | — |
| `key_concepts` | array | `{"title": "...", "explanation": "...", "example": "..."}` (4–6 objects) |
| `workflow_steps` | array | `{"title": "...", "description": "..."}` (4–7 objects) |
| `real_world_example` | string | — |
| `takeaways` | array | strings (3–5 items) |
| `interview_questions` | array | strings (3–5 items) |
| `mermaid_diagram` | string | Mermaid flowchart TD source, no code fences |
| `illustration_prompts` | array | strings (3–5 items) |

> **Note:** Node 3 checks that array fields are arrays using `Array.isArray()`. `build()` checks only key existence, not type. String field types are not validated by either component; `local_builder.py` calls `str()` on all values when writing files.

---

## 5. Workflow Execution Steps

The n8n workflow (`workflow.json`) defines four nodes connected in a linear chain with no branching.

```
Topic Webhook → Generate Content - Ollama → Parse and Validate JSON → Build Local Learning Package
```

### Node 1 — Topic Webhook

| Property | Value |
|---|---|
| Type | `n8n-nodes-base.webhook` v2.1 |
| Node ID | `1c1a5b36-1a8e-4f7a-8d4d-01a2b3c4d501` |
| Position | `[240, 300]` |
| HTTP method | `POST` |
| Path | `visual-learning-studio` |
| Response mode | `lastNode` |

**What it does:** Receives the incoming HTTP POST, makes the entire request body available as `$json.body` to downstream nodes, and holds the caller's connection open until node 4 completes.

**Output to next node:** `$json.body` — the raw parsed JSON body of the POST request.

---

### Node 2 — Generate Content - Ollama

| Property | Value |
|---|---|
| Type | `n8n-nodes-base.httpRequest` v4.2 |
| Node ID | `2c2a5b36-2a8e-4f7a-8d4d-01a2b3c4d502` |
| Position | `[480, 300]` |
| Method | `POST` |
| URL | `http://127.0.0.1:11434/api/generate` |
| Timeout | 300,000 ms |

**What it does:** Constructs the Ollama API request body using a JavaScript expression that reads from `$json.body`:

```javascript
{
  model: ($json.body.model || 'qwen3:4b'),
  prompt: 'You are an expert technical educator. Topic: ' + $json.body.topic +
          '. Level: ' + ($json.body.level || 'Beginner to Intermediate') +
          '. Language: ' + ($json.body.language || 'English') +
          '. Return ONLY valid JSON with keys title, subtitle, learning_objective,' +
          ' introduction, key_concepts (4-6 objects with title, explanation, example),' +
          ' workflow_steps (4-7 objects with title, description), real_world_example,' +
          ' takeaways (3-5 strings), interview_questions (3-5 strings),' +
          ' mermaid_diagram (valid Mermaid flowchart TD source, no fences),' +
          ' illustration_prompts (3-5 detailed prompts).' +
          ' Use simple English, explain acronyms, avoid unsupported statistics,' +
          ' keep text concise for a 16:9 infographic.',
  format: 'json',
  stream: false,
  options: { temperature: 0.25 }
}
```

**Output to next node:** The Ollama HTTP response object; the generated content is in `$json.response` as a JSON-encoded string.

---

### Node 3 — Parse and Validate JSON

| Property | Value |
|---|---|
| Type | `n8n-nodes-base.code` v2 |
| Node ID | `3c3a5b36-3a8e-4f7a-8d4d-01a2b3c4d503` |
| Position | `[720, 300]` |

**What it does:** Parses the Ollama `response` string, validates all 11 required fields and 5 array types, then reconstructs a clean payload combining original request metadata with the parsed content object. See [Section 4](#4-webhook-input-validation) for the full validation logic.

**Output to next node:**
```json
{
  "topic": "string",
  "level": "string",
  "language": "string",
  "output": "string",
  "aspect_ratio": "string",
  "content": { "...11 validated fields..." }
}
```

---

### Node 4 — Build Local Learning Package

| Property | Value |
|---|---|
| Type | `n8n-nodes-base.httpRequest` v4.2 |
| Node ID | `4d4a5b36-4a8e-4f7a-8d4d-01a2b3c4d504` |
| Position | `[960, 300]` |
| Method | `POST` |
| URL | `http://127.0.0.1:8765/build` |
| Body | `={{ $json }}` — the entire validated payload from node 3 |
| Timeout | 300,000 ms |

**What it does:** Forwards the validated payload to `local_builder.py` and returns the builder's response verbatim. Because node 1's `responseMode` is `lastNode`, this response is delivered directly to the original webhook caller.

**Output (returned to caller):** Python builder's JSON response — see [Section 6](#6-python-builder-integration) for the full response schema.

### Node connections (from `workflow.json`)

```json
{
  "Topic Webhook": {
    "main": [[{"node": "Generate Content - Ollama", "type": "main", "index": 0}]]
  },
  "Generate Content - Ollama": {
    "main": [[{"node": "Parse and Validate JSON", "type": "main", "index": 0}]]
  },
  "Parse and Validate JSON": {
    "main": [[{"node": "Build Local Learning Package", "type": "main", "index": 0}]]
  }
}
```

No connection is defined from "Build Local Learning Package" — it is the terminal node, and its output goes back to the webhook caller via `responseMode: lastNode`.

---

## 6. Python Builder Integration

`local_builder.py` is a minimal Python `http.server.HTTPServer` with no external dependencies. It binds to `127.0.0.1:8765` (loopback only) and exposes two endpoints.

### Endpoints

#### GET /health

**Purpose:** Startup verification  
**Authentication:** None  
**Request body:** None

**Response (HTTP 200):**
```json
{
  "status": "ok",
  "service": "vlas-builder",
  "output": "J:\\Android\\GenAI\\ShabKaju\\Visual-Learning-Automation-Studio-MVP\\output"
}
```

> Source: `local_builder.py`, `do_GET` method:
> ```python
> self.sendj(200, {"status":"ok","service":"vlas-builder","output":str(OUT)})
>   if self.path=="/health" else self.sendj(404,{"error":"Not found"})
> ```

**PowerShell verification:**
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -Method Get
```

---

#### POST /build

**Purpose:** Generate all output documents from a validated content payload  
**Authentication:** None  
**Content-Type:** `application/json`  
**Body size limit:** 1 byte to 2,000,000 bytes (2 MB), enforced by `do_POST`

**Request body schema (Phase 1 — includes image generation fields):**

```json
{
  "topic": "string (required)",
  "level": "string (optional)",
  "language": "string (optional)",
  "output": "string (optional)",
  "aspect_ratio": "string (optional)",
  "image_provider": "string (optional) — 'gemini', 'manual', or 'none'",
  "manual_images": ["base64-string (required when image_provider is 'manual')"],
  "content": {
    "title": "string",
    "subtitle": "string",
    "learning_objective": "string",
    "introduction": "string",
    "key_concepts": [
      {"title": "string", "explanation": "string", "example": "string"}
    ],
    "workflow_steps": [
      {"title": "string", "description": "string"}
    ],
    "real_world_example": "string",
    "takeaways": ["string"],
    "interview_questions": ["string"],
    "mermaid_diagram": "string (Mermaid source, no code fences)",
    "illustration_prompts": ["string"]
  }
}
```

### Phase 1 request field reference

| Field | Type | Required | Validation |
|---|---|---|---|
| `image_provider` | string | No | Must be `"gemini"`, `"manual"`, or `"none"` if present. Omitting is equivalent to `"none"` — full backward compatibility. |
| `manual_images` | list | Conditional | Required when `image_provider` is `"manual"`. Must be a list of 1–20 non-empty strings. Each entry must be a syntactically valid base64-encoded string (validated with `base64.b64decode(item, validate=True)`). An entry that fails this check produces a 400 response with field `manual_images[N]`. Image-byte validation (magic bytes, size, dimensions) is performed inside `ImageValidationService` — a byte-level rejection records a per-image failure in the manifest, not a 400 response. |

Omitting `image_provider` or supplying `"none"` preserves the full Phase 0 response contract. No new keys appear in the response.

**Success response (HTTP 200) — with image generation (Gemini, all images OK):**
```json
{
  "status": "completed",
  "execution_id": "3f2c1a90-6f9d-4f52-9d1e-2c7ba51f4083",
  "folder": "J:\\...\\output\\rag-architecture-20261211-143022-4b68c0",
  "files": [
    "learning_content.json",
    "explanations.md",
    "architecture.mmd",
    "illustration_prompts.md",
    "illustration_1.jpg",
    "illustration_2.jpg",
    "illustration_3.jpg",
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
  "rendering_mode": "full",
  "image_generation_mode": "gemini"
}
```

**Success response (HTTP 200) — image generation skipped (no API key):**
```json
{
  "status": "completed",
  "execution_id": "...",
  "folder": "...",
  "files": ["learning_content.json", "explanations.md", "architecture.mmd",
            "illustration_prompts.md", "architecture.svg", "index.html",
            "infographic.png", "infographic.pdf", "build_manifest.json"],
  "rendered": {"architecture_svg": true, "infographic_png": true, "infographic_pdf": true},
  "warnings": [],
  "missing_artifacts": [],
  "dependency_hints": [],
  "rendering_mode": "full",
  "image_generation_mode": "skipped",
  "image_generation_reason": "no_api_key"
}
```

**Success response (HTTP 200) — partial image failure:**
```json
{
  "status": "completed",
  "execution_id": "...",
  "folder": "...",
  "files": ["...", "illustration_1.jpg", "build_manifest.json"],
  "rendered": {"architecture_svg": true, "infographic_png": true, "infographic_pdf": true},
  "warnings": [],
  "missing_artifacts": [],
  "dependency_hints": [],
  "rendering_mode": "full",
  "image_generation_mode": "partial"
}
```

### Phase 1 response field reference

| Field | When present | Values |
|---|---|---|
| `image_generation_mode` | When `image_provider` is `"gemini"` or `"manual"` (even if the system skipped or failed). **Absent** when `image_provider` is `"none"` or omitted — full backward compatibility. | `"gemini"`, `"manual"`, `"skipped"`, `"partial"`, `"failed"` |
| `image_generation_reason` | Only when `image_generation_mode` is `"skipped"` due to a non-request-level cause | `"no_api_key"`, `"api_billing_required"`, `"dependency_missing"` |
| `files` additions | When images were generated or accepted | Illustration filenames (`illustration_1.jpg`, `illustration_2.jpg`, ...) appended to the existing `files` list |

### Image generation mode semantics

| Mode | Meaning |
|---|---|
| `"gemini"` | Gemini API was used and all images succeeded |
| `"manual"` | Manual images were supplied and all were accepted |
| `"skipped"` | No API calls were made — key absent, billing error, dependency missing, or no provider requested |
| `"partial"` | Loop ran; at least one image succeeded and at least one failed |
| `"failed"` | Loop ran but every image call failed (generic errors; no `image_generation_reason` field) |

### `build_manifest.json` additions (Phase 1)

When image generation was requested, `build_manifest.json` gains an `image_generation` key:

```json
{
  "execution_id": "...",
  "topic": "...",
  "timestamp": "...",
  "rendering_mode": "full",
  "image_generation": {
    "mode": "gemini",
    "model": "gemini-nano-banana-2.1",
    "images": [
      {
        "index": 1,
        "prompt": "A detailed illustration of...",
        "filename": "illustration_1.jpg",
        "status": "ok",
        "reason": null,
        "size_bytes": 45678
      },
      {
        "index": 2,
        "prompt": "...",
        "filename": null,
        "status": "failed",
        "reason": "GeminiTimeoutError: request exceeded 90-second timeout",
        "size_bytes": null
      }
    ]
  }
}
```

This key is omitted when `image_provider` is `"none"` or absent.

### `image_generation_metadata.json` (Phase 1)

Written to the build output folder whenever image generation was attempted (even if all images failed). Contains the same content as `build_manifest.json["image_generation"]` plus a `timestamp` field. Always present when any image generation was attempted.

**Success response (HTTP 200) — clean run, no image provider (unchanged from Phase 0):**
```json
{
  "status": "completed",
  "folder": "J:\\...\\output\\rag-architecture-20261211-143022",
  "files": [
    "learning_content.json",
    "explanations.md",
    "architecture.mmd",
    "illustration_prompts.md",
    "architecture.svg",
    "index.html",
    "infographic.png",
    "infographic.pdf"
  ],
  "rendered": {
    "architecture_svg": true,
    "png_pdf": true
  },
  "warnings": []
}
```

**Success response (HTTP 200) — with warnings (optional renderers not installed):**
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

**Error response (HTTP 400) — image provider validation failure:**
```json
{
  "status": "error",
  "error": "Validation failed",
  "details": [
    {
      "field": "manual_images[0]",
      "issue": "must be a valid base64-encoded string"
    }
  ]
}
```

**Error response (HTTP 400) — other validation failure:**
```json
{
  "status": "error",
  "error": "Request must include topic and content object"
}
```

> **Source for all response shapes:** `local_builder.py`, `build()` function — the `r` dict is initialised as:
> ```python
> r = {"status":"completed","folder":str(folder),"files":[...],"rendered":{},"warnings":[]}
> ```
> Status is changed to `"completed_with_warnings"` only if `r["warnings"]` is non-empty at the end of `build()`.

**All paths other than `/health` (GET) and `/build` (POST) return HTTP 404:**
```json
{"error": "Not found"}
```

---

## 7. Ollama Request and Response Processing

### Endpoint called by n8n node 2

```
POST http://127.0.0.1:11434/api/generate
Content-Type: application/json
```

### Request body (constructed by node 2)

The `jsonBody` expression in node 2 of `workflow.json` produces the following structure:

```json
{
  "model": "qwen3:4b",
  "prompt": "You are an expert technical educator. Topic: RAG Architecture. Level: Beginner to Intermediate. Language: English. Return ONLY valid JSON with keys title, subtitle, learning_objective, introduction, key_concepts (4-6 objects with title, explanation, example), workflow_steps (4-7 objects with title, description), real_world_example, takeaways (3-5 strings), interview_questions (3-5 strings), mermaid_diagram (valid Mermaid flowchart TD source, no fences), illustration_prompts (3-5 detailed prompts). Use simple English, explain acronyms, avoid unsupported statistics, keep text concise for a 16:9 infographic.",
  "format": "json",
  "stream": false,
  "options": {
    "temperature": 0.25
  }
}
```

> The prompt shown above uses the values from `sample_request.json`. The actual `model` value comes from `$json.body.model || 'qwen3:4b'`; `topic`, `level`, and `language` are interpolated from `$json.body`.

**Key inference parameters:**

| Parameter | Value | Purpose |
|---|---|---|
| `format` | `"json"` | Ollama's native JSON mode — constrains token output to valid JSON characters |
| `stream` | `false` | Returns the complete response in a single HTTP reply instead of a stream |
| `temperature` | `0.25` | Low temperature — more deterministic, less creative; reduces schema drift |
| Timeout (n8n node) | 300,000 ms | Maximum wait for Ollama to return a complete response |

### Ollama response structure

Ollama returns the following HTTP response body. Only the `response` field is used by node 3:

```json
{
  "model": "qwen3:4b",
  "created_at": "2026-12-11T14:30:00.000Z",
  "response": "{\"title\":\"RAG Architecture\",\"subtitle\":\"Retrieval-Augmented Generation Explained\",\"learning_objective\":\"...\", ...}",
  "done": true,
  "context": ["...array of token IDs..."],
  "total_duration": 45123456789,
  "load_duration": 1234567890,
  "prompt_eval_count": 312,
  "eval_count": 1024,
  "eval_duration": 43000000000
}
```

> The `response` field is a **JSON-encoded string**, not a JSON object. Node 3 must call `JSON.parse(response)` to convert it to a usable object.

> **Undocumented:** The exact shapes of `context`, the units of `total_duration` / `eval_duration`, and the full range of fields in the Ollama response are not part of the VLAS source code. To verify them, consult the Ollama API documentation at `http://127.0.0.1:11434` or run `curl http://127.0.0.1:11434/api/generate` with a test prompt. VLAS only reads `response` from this object; all other fields are ignored.

### Expected `response` JSON content (after JSON.parse)

After node 3 parses the `response` string, it must have this structure (abbreviated to show types):

```json
{
  "title": "RAG Architecture",
  "subtitle": "Retrieval-Augmented Generation Explained",
  "learning_objective": "Understand how RAG combines retrieval and generation...",
  "introduction": "RAG (Retrieval-Augmented Generation) is...",
  "key_concepts": [
    {"title": "Vector Store", "explanation": "...", "example": "..."},
    {"title": "Embedding", "explanation": "...", "example": "..."},
    {"title": "LLM", "explanation": "...", "example": "..."},
    {"title": "Retriever", "explanation": "...", "example": "..."}
  ],
  "workflow_steps": [
    {"title": "Query Encoding", "description": "..."},
    {"title": "Document Retrieval", "description": "..."},
    {"title": "Context Augmentation", "description": "..."},
    {"title": "LLM Generation", "description": "..."}
  ],
  "real_world_example": "ChatGPT with Bing search uses RAG...",
  "takeaways": ["RAG reduces hallucination", "...", "..."],
  "interview_questions": ["What is RAG?", "...", "..."],
  "mermaid_diagram": "graph TD\n  Q[User Query] --> E[Embedding Model]\n  E --> VS[Vector Store]\n  VS --> R[Retriever]\n  R --> C[Context]\n  C --> G[LLM Generator]\n  G --> A[Answer]",
  "illustration_prompts": [
    "A diagram showing a user query flowing through a vector database...",
    "...",
    "..."
  ]
}
```

> This is a representative example showing the schema shape. Actual values are generated by the LLM at runtime and will differ between requests.

### Model selection

| Model | Trigger |
|---|---|
| `qwen3:4b` | Used when `model` field is absent from the request body, or explicitly set to `"qwen3:4b"` |
| `qwen2.5:3b` | Used when the request body contains `"model": "qwen2.5:3b"` |

Both models must be pulled before first use (`ollama pull qwen3:4b`, `ollama pull qwen2.5:3b`). The model name used by node 2 is `$json.body.model || 'qwen3:4b'` — any value provided in the request body overrides the default, so other locally installed Ollama models can be used as well.

---

## 8. Document Generation

The `build()` function in `local_builder.py` generates up to eight output files. Five files are always written on a successful call; three are conditional on optional tool availability.

### Processing sequence inside build()

```
1. Validate payload (topic present, content is dict, 11 required fields)
2. Create output folder: output/<slug(topic)>-<YYYYMMDD-HHMMSS>/
3. Create output/<slug>-.../assets/ (empty, reserved)
4. Write learning_content.json
5. Write architecture.mmd
6. Build and write explanations.md
7. Build and write illustration_prompts.md
8. Resolve Mermaid CLI (3-tier fallback)
9. If mmdc found: run mmdc subprocess → validate SVG → write architecture.svg
10. Build and write index.html
11. Check node on PATH and playwright in node_modules
12. If both present: run render.js subprocess → validate PNG + PDF → list infographic.png, infographic.pdf
13. Collect warnings
14. Return result dict
```

### File generation details

#### learning_content.json (always written)

The entire request payload (`p`) serialised to JSON with `indent=2`:
```python
(folder/"learning_content.json").write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
```

This is a full echo of the validated payload: `{topic, level, language, output, aspect_ratio, content: {...}}`.

---

#### architecture.mmd (always written)

The raw Mermaid diagram source string from `content["mermaid_diagram"]`:
```python
(folder/"architecture.mmd").write_text(str(c["mermaid_diagram"]), encoding="utf-8")
```

No fences, no processing — the string is written as-is.

---

#### explanations.md (always written)

A structured Markdown document built by string concatenation in `build()`. Its structure:

```
# <title>

## Objective
<learning_objective>

## Introduction
<introduction>

## Key concepts
### <concept.title>
<concept.explanation>

Example: <concept.example>

(one section per key_concept)

## Workflow
1. **<step.title>** — <step.description>
(one item per workflow_step)

## Real-world example
<real_world_example>

## Takeaways
- <takeaway>
(one per item)

## Interview questions
1. <question>
(one per item)
```

---

#### illustration_prompts.md (always written)

A numbered list of illustration prompts for use with Gemini or other image-generation tools:

```
# Gemini illustration prompts

## Prompt 1
<illustration_prompts[0]>

## Prompt 2
<illustration_prompts[1]>

...
```

---

#### index.html (always written)

A self-contained HTML infographic page generated by `make_html(p, folder)`. Key characteristics:

- Inline CSS only — no external stylesheet or script dependencies.
- Target canvas: 1600 × 900 px (`@page{size:16in 9in;margin:0}`).
- Uses `architecture.svg` as an `<img>` if the file exists in the same folder; falls back to a `<pre>` block of the raw Mermaid source text if the SVG was not generated.
- All user-supplied strings are HTML-escaped via `e(s)` = `html.escape(str(s or ""))`.
- Sections rendered: title/subtitle header, learning objective banner, introduction, architecture diagram, key concepts grid (3 columns), workflow steps (4 columns), real-world example, takeaways, interview questions, illustration prompts, footer.

---

#### architecture.svg (conditional — requires Mermaid CLI)

Generated by running:
```
mmdc -i <folder>/architecture.mmd -o <folder>/architecture.svg -b white
```

Mermaid CLI is resolved in this priority order (from `local_builder.py`):
1. `shutil.which("mmdc")` — global installation.
2. `ROOT/node_modules/.bin/mmdc.cmd` or `ROOT/node_modules/.bin/mmdc` — local npm installation.
3. `npx mmdc` — if `npx` is on PATH.

After the subprocess, `build()` validates the output:
- File must exist on disk.
- File size must be greater than zero.
- File bytes must contain `b"<svg"`.

If validation fails, `rendered.architecture_svg` is `false` and a warning is added.

---

#### infographic.png and infographic.pdf (conditional — requires Playwright)

Generated by running `render.js` as a subprocess:
```
node render.js <folder>/index.html <folder>/infographic.png <folder>/infographic.pdf
```

Both conditions must be true for this to run:
- `shutil.which("node")` finds Node.js on PATH.
- `ROOT/node_modules/playwright/` exists.

`render.js` launches Chromium headless at 1600 × 900 px, loads `index.html` via `file://` URL, waits for `networkidle`, then:
- Takes a full-page PNG screenshot → `infographic.png`.
- Exports a 16in × 9in PDF with background graphics, zero margins → `infographic.pdf`.

The subprocess has a 180-second timeout. A non-zero exit code sets `rendered.png_pdf = false` and adds a warning; the build continues.

---

## 9. Output Storage

### Output directory

The root output directory is `output/` relative to `local_builder.py`:
```python
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
```

On startup, `OUT.mkdir(exist_ok=True)` ensures the directory exists.

### Folder naming convention

Each `/build` request creates a new subdirectory:
```
output/<slug(topic)>-<YYYYMMDD-HHMMSS>/
```

The `slug()` function:
```python
def slug(s):
    return re.sub(r"[^a-zA-Z0-9]+", "-", str(s)).strip("-").lower()[:70] or "topic"
```

- Replaces all non-alphanumeric characters with hyphens.
- Strips leading/trailing hyphens.
- Converts to lowercase.
- Truncates to 70 characters.
- Falls back to `"topic"` if the result is empty.

**Example:** `"RAG Architecture"` → `"rag-architecture"` → folder `rag-architecture-20261211-143022`

### Full folder layout

```
output/
└── rag-architecture-20261211-143022/
    ├── assets/                     (always created — empty directory)
    ├── learning_content.json       (always written)
    ├── architecture.mmd            (always written)
    ├── explanations.md             (always written)
    ├── illustration_prompts.md     (always written)
    ├── index.html                  (always written)
    ├── architecture.svg            (written if Mermaid CLI succeeds)
    ├── infographic.png             (written if Playwright succeeds)
    └── infographic.pdf             (written if Playwright succeeds)
```

### Storage notes

- The `output/` directory is listed in `.gitignore` and is not version-controlled.
- Each request creates a new folder; nothing is overwritten between requests.
- If two requests for the same topic run within the same second, they receive different folders because the timestamp includes seconds (`HHMMSS`).
- There is no clean-up, archiving, or size-limit mechanism in the current implementation.
- The `folder` path returned in the `/build` response is the absolute path to the generated folder. The `files` array lists filenames only (not full paths).

---

## 10. Error Responses

### Error at node 1 — invalid HTTP method or wrong path

n8n returns its own HTTP error response when the webhook receives a method it does not handle (e.g., GET to the webhook path), or when the webhook path does not match. The exact shape of this response is an n8n internal response and is not defined in `workflow.json`.

> **Undocumented:** The exact JSON error body returned by n8n for a 404 or method-not-allowed response on the webhook URL is not visible in the VLAS source files. To verify, test the endpoint directly: `Invoke-RestMethod -Uri "http://localhost:5678/webhook-test/visual-learning-studio" -Method Get`.

---

### Error at node 2 — Ollama unreachable or model not found

If Ollama is not running or returns an error, n8n's httpRequest node throws an execution error. The n8n webhook response to the caller in this case is an HTTP execution error.

> **Undocumented:** The exact JSON envelope n8n uses when a node throws an unhandled HTTP error is determined by n8n's internal error formatting, not by VLAS source code. To identify this response shape, trigger the error deliberately (e.g., stop Ollama) and inspect the response.

Common Ollama error scenarios:

| Scenario | Likely n8n error message |
|---|---|
| Ollama not running | `Connection refused` / `ECONNREFUSED 127.0.0.1:11434` |
| Model not pulled | Ollama returns `{"error": "model 'qwen3:4b' not found..."}` |
| Ollama timeout (> 300 s) | n8n HTTP node timeout error |

---

### Error at node 3 — validation failure

Node 3 throws a JavaScript `Error` with a descriptive message. This surfaces as an n8n execution error. The pipeline stops here; the Python builder is not called.

**Possible error messages (from `workflow.json` node 3 `jsCode`):**

```
"Ollama response missing. Check Ollama and model availability."
"Ollama returned invalid JSON: <JSON.parse error>"
"Missing fields: title, subtitle"           ← example with two missing fields
"key_concepts must be an array."
"workflow_steps must be an array."
"takeaways must be an array."
"interview_questions must be an array."
"illustration_prompts must be an array."
```

> **Undocumented:** The exact outer HTTP response envelope that n8n sends to the webhook caller when a code node throws is determined by n8n's execution error handling, not by VLAS code. The error message text above will appear inside n8n's error wrapper.

---

### Error at node 4 / Python builder — /build failure

If `local_builder.py` raises an exception inside `build()`, `do_POST` catches it and returns:

```http
HTTP 400 Bad Request
Content-Type: application/json

{
  "status": "error",
  "error": "<exception message>"
}
```

Since node 4 receives this HTTP 400, n8n may treat it as a node error and wrap it. The 400 response body above is what `local_builder.py` sends; whether n8n relays the HTTP 400 body verbatim or wraps it depends on n8n's httpRequest node error handling.

> **Undocumented:** Whether n8n's httpRequest v4.2 node passes through a 400 response body or throws its own error is not determinable from VLAS source files alone. To verify, test with an intentionally malformed `/build` payload.

---

### Error at the Python builder — body size exceeded

```http
HTTP 400 Bad Request

{
  "status": "error",
  "error": "Body must be 1 byte to 2 MB"
}
```

Source (`local_builder.py`, `do_POST`):
```python
n = int(self.headers.get("Content-Length", "0"))
if n < 1 or n > 2000000:
    raise ValueError("Body must be 1 byte to 2 MB")
```

---

### Error at the Python builder — missing topic or content

```http
HTTP 400 Bad Request

{
  "status": "error",
  "error": "Request must include topic and content object"
}
```

---

### Error at the Python builder — missing content fields

```http
HTTP 400 Bad Request

{
  "status": "error",
  "error": "Missing fields: mermaid_diagram, illustration_prompts"
}
```

The list of field names varies depending on which fields are absent.

---

### Warning-only outcome (non-error, but degraded output)

When Mermaid CLI or Playwright is unavailable or fails, `build()` returns HTTP 200 with:

```json
{
  "status": "completed_with_warnings",
  "folder": "...",
  "files": ["learning_content.json", "explanations.md", "architecture.mmd", "illustration_prompts.md", "index.html"],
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

This is not an error — the five core output files are always written. `completed_with_warnings` indicates partial rendering only.

Possible warning strings (from `local_builder.py`):

| Warning | Cause |
|---|---|
| `"mmdc not installed; source .mmd saved"` | All three Mermaid CLI resolution tiers failed |
| `"Mermaid error (npx): <stderr excerpt>"` | npx mmdc ran but returned non-zero exit (last 350 chars of stderr) |
| `"Mermaid error: <stderr excerpt>"` | mmdc (global or local) returned non-zero exit |
| `"SVG generation produced invalid output"` | mmdc exited 0 but output file is missing, empty, or lacks `<svg` |
| `"npx mmdc failed: <exception>"` | Python exception during npx invocation |
| `"mmdc failed: <exception>"` | Python exception during mmdc invocation |
| `"Playwright error: <stderr excerpt>"` | render.js returned non-zero exit |
| `"render.js failed: <exception>"` | Python exception during render.js subprocess |
| `"Playwright produced invalid output"` | render.js exited 0 but PNG or PDF is missing or empty |

---

## 11. End-to-End Sequence Diagram

The diagram shows the full request lifecycle, including optional rendering paths and error branches.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client<br/>(curl / PowerShell / Postman)
    participant WH as n8n Node 1<br/>Topic Webhook :5678
    participant OL as n8n Node 2<br/>Generate Content — Ollama
    participant OLS as Ollama Service<br/>:11434 /api/generate
    participant VAL as n8n Node 3<br/>Parse and Validate JSON
    participant BLD as n8n Node 4<br/>Build Local Learning Package
    participant PY as Python Local Builder<br/>:8765 /build
    participant MMDC as Mermaid CLI<br/>(subprocess)
    participant RJS as render.js<br/>(Playwright subprocess)
    participant FS as output/ directory

    C->>WH: POST /webhook-test/visual-learning-studio<br/>{"topic":"RAG Architecture","level":"Beginner to Intermediate",<br/>"language":"English","output":"Educational Infographic",<br/>"aspect_ratio":"16:9","model":"qwen3:4b"}
    Note over WH: responseMode=lastNode<br/>HTTP connection held open

    WH->>OL: $json.body passed downstream
    OL->>OLS: POST /api/generate<br/>{model:"qwen3:4b", prompt:"...", format:"json",<br/>stream:false, options:{temperature:0.25}}
    Note over OLS: LLM inference<br/>30–120 s typical

    alt Ollama unreachable or model missing
        OLS-->>OL: Connection error / model error
        OL-->>WH: n8n execution error
        WH-->>C: HTTP error response
    else Ollama responds
        OLS-->>OL: {response: "{...JSON string...}", done:true, ...}
    end

    OL->>VAL: Ollama HTTP response object
    Note over VAL: JSON.parse(response)<br/>11 required fields checked<br/>5 array fields checked

    alt Validation fails
        VAL-->>WH: throw Error("Missing fields: ..." or "must be an array")
        WH-->>C: n8n execution error
    else Validation passes
        VAL->>BLD: {topic, level, language, output, aspect_ratio, content:{...}}
    end

    BLD->>PY: POST /build<br/>{topic, level, language, output, aspect_ratio, content:{...}}
    Note over PY: Validate payload<br/>Create timestamped output folder

    alt Body invalid or missing fields
        PY-->>BLD: HTTP 400 {"status":"error","error":"..."}
        BLD-->>WH: relay 400 or node error
        WH-->>C: error response
    else Payload valid
        PY->>FS: Write learning_content.json
        PY->>FS: Write architecture.mmd
        PY->>FS: Write explanations.md
        PY->>FS: Write illustration_prompts.md

        PY->>MMDC: subprocess: mmdc -i architecture.mmd -o architecture.svg -b white
        alt mmdc succeeds and SVG valid
            MMDC-->>PY: Exit 0
            PY->>FS: Write architecture.svg
        else mmdc unavailable or fails
            MMDC-->>PY: Not found / non-zero exit
            Note over PY: Warning added; .mmd preserved
        end

        PY->>FS: Write index.html (SVG img or pre-fallback)

        PY->>RJS: subprocess: node render.js index.html infographic.png infographic.pdf
        alt Playwright available and render succeeds
            RJS-->>PY: Exit 0
            PY->>FS: Write infographic.png, infographic.pdf
        else Playwright not installed or render fails
            RJS-->>PY: Not invoked / Exit 1
            Note over PY: Warning added
        end

        PY-->>BLD: HTTP 200<br/>{"status":"completed[_with_warnings]","folder":"...","files":[...],"rendered":{...},"warnings":[...]}
        BLD-->>WH: relay builder response
        WH-->>C: HTTP 200 {"status":"completed[_with_warnings]","folder":"...","files":[...],"rendered":{...},"warnings":[...]}
    end
```

---

## 12. API Endpoint Reference

### Summary table

| Component | Method | Endpoint | Purpose |
|---|---|---|---|
| n8n webhook | `POST` | `http://localhost:5678/webhook-test/visual-learning-studio` | Submit a request (test mode) |
| n8n webhook | `POST` | `http://localhost:5678/webhook/visual-learning-studio` | Submit a request (production mode — requires workflow activation) |
| Python builder | `GET` | `http://127.0.0.1:8765/health` | Verify builder is running |
| Python builder | `POST` | `http://127.0.0.1:8765/build` | Generate output documents (called by n8n, not directly by the user) |
| Ollama | `POST` | `http://127.0.0.1:11434/api/generate` | LLM inference (called by n8n, not directly by the user) |

### n8n webhook — POST /webhook-test/visual-learning-studio

**Called by:** User / client  
**Returns:** Python builder's JSON response (relayed by n8n via `responseMode: lastNode`)

**Request:**
```
POST http://localhost:5678/webhook-test/visual-learning-studio
Content-Type: application/json

{
  "topic": "string (required)",
  "level": "string (optional)",
  "language": "string (optional)",
  "output": "string (optional)",
  "aspect_ratio": "string (optional)",
  "model": "string (optional)"
}
```

**Success response (HTTP 200):**
```json
{
  "status": "completed",
  "folder": "absolute path to output folder",
  "files": ["learning_content.json", "explanations.md", "architecture.mmd",
            "illustration_prompts.md", "index.html"],
  "rendered": {
    "architecture_svg": false,
    "png_pdf": false
  },
  "warnings": ["..."]
}
```

**Error response:** n8n execution error format (undocumented — see [Section 10](#10-error-responses))

**Timing:** 30 s – 210 s end-to-end, dominated by Ollama inference

---

### Python builder — GET /health

**Called by:** Developer (startup verification)  
**Returns:** Service status and output directory path

**Response (HTTP 200):**
```json
{
  "status": "ok",
  "service": "vlas-builder",
  "output": "J:\\...\\Visual-Learning-Automation-Studio-MVP\\output"
}
```

---

### Python builder — POST /build

**Called by:** n8n node 4 (not intended for direct user calls)  
**Body size limit:** 1 byte to 2 MB

**Request body:** See [Section 6 — POST /build](#post-build) for full schema.

**Response (HTTP 200 — success):**
```json
{
  "status": "completed",
  "folder": "absolute path",
  "files": ["list of generated filenames"],
  "rendered": {"architecture_svg": true, "png_pdf": true},
  "warnings": []
}
```

**Response (HTTP 400 — error):**
```json
{
  "status": "error",
  "error": "descriptive error message"
}
```

**Response (HTTP 404 — wrong path):**
```json
{"error": "Not found"}
```

---

### Ollama — POST /api/generate

**Called by:** n8n node 2 (not by VLAS user code or the Python builder)  
**URL:** `http://127.0.0.1:11434/api/generate`

**Request fields used by VLAS:**

| Field | Value |
|---|---|
| `model` | `qwen3:4b` (default) or `qwen2.5:3b` |
| `prompt` | Constructed learning-content prompt (see [Section 7](#7-ollama-request-and-response-processing)) |
| `format` | `"json"` |
| `stream` | `false` |
| `options.temperature` | `0.25` |

**Response field used by VLAS:** `response` (JSON-encoded string of the content object)

**All other Ollama response fields** (`created_at`, `context`, `total_duration`, etc.) are present in the HTTP response but are not read by any VLAS component.

> **Undocumented:** The complete Ollama `/api/generate` response schema is not part of VLAS source files. To verify the full response shape for the installed Ollama version, run: `Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:11434/api/generate" -ContentType "application/json" -Body '{"model":"qwen3:4b","prompt":"Reply: OK","format":"json","stream":false}'`.

---

*Document generated from source inspection of `workflow.json`, `local_builder.py`, and `sample_request.json` on branch `master`. All JSON examples are derived from actual source code and configuration files. Sections marked "undocumented" identify gaps that require live testing against the running services to verify.*
