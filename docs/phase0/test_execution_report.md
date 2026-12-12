# Phase 0 — Test Execution Report (Corrections)

Project: Visual Learning Automation Studio (VLAS) MVP
Branch: `phase/0-corrections`
Scope: Fix 1 (test evidence incl. all six artifact types) and Fixes 2–7 verification for the local builder.

## Execution environment

| Component | Value |
| --- | --- |
| OS | Windows (worktree checkout `.worktrees/phase0-corrections`) |
| Python | 3.11.x invoked as `py -3.11` (the default `py` target 3.15 and the stale 3.12 registrations have broken stdlib installs on this machine) |
| Node.js | v22.15.1, npm 10.9.2 |
| Builder service | `python local_builder.py` listening on `http://127.0.0.1:8765` |

## Dependency restoration performed before the runs (Fix 1)

The worktree had no `node_modules`; the main checkout's `node_modules` was incomplete
(`playwright-core/lib/coreBundle` and `commander/lib` files missing), and both browser
caches lacked `icudtl.dat`, so every Chromium launch failed with
`Invalid file descriptor to ICU data received`.

Actions taken in the worktree:

1. `npm install --no-audit --no-fund` — installed `@mermaid-js/mermaid-cli` 12.2.0 and
   `playwright` 1.66.0 (24 packages).
2. Deleted the corrupt `%LOCALAPPDATA%\ms-playwright\chromium-1259` and
   `chromium_headless_shell-1259` caches, then `npx playwright install chromium`
   re-downloaded both (Chromium 160.0.8195.19 / headless shell v1259) with `icudtl.dat`
   present.
3. Deleted the corrupt `C:\Users\admin\.cache\puppeteer\chrome\win64-158.0.8127.88`
   cache, then `npx puppeteer browsers install chrome` restored it (Chrome 158.0.8127.88)
   with `icudtl.dat` present.
4. Puppeteer's own Chrome still failed to launch from Node on this machine, while the
   Playwright-managed Chromium launches correctly. `local_builder.py` now sets
   `PUPPETEER_EXECUTABLE_PATH` to the newest Playwright Chromium for mmdc subprocesses
   when the user has not pinned an executable, so SVG rendering succeeds in full mode.

## Test runs (actual results)

All commands were run once from the worktree root with the builder live on port 8765.
Verbatim stdout/stderr for each run is preserved under
`.agents/tasks/phase0-corrections/` in the main checkout.

### 1. Output artifact suite — `py -3.11 test_outputs.py`

Result: **Ran 22 tests — OK (0 failures, 0 skips).**

Covers all six artifact types end to end for a fresh build:
`learning_content.json` (JSON), `architecture.mmd` (Mermaid source), `architecture.svg`
(SVG), `index.html` (HTML), `infographic.png` (PNG, magic-byte and IHDR dimension
checks), `infographic.pdf` (PDF header check), plus `build_manifest.json` field/status
validation (including an empty `errors` array in full mode), output-folder hex-suffix
naming, and failure-injection tests. The injection tests patch the builder's tool
resolvers and/or the render subprocess, so they assert the degraded contract
deterministically:
`test_missing_asset_warning` (mmdc forced unavailable) asserts
`completed_with_warnings`, `architecture.svg` in `missing_artifacts`, an mmdc install
hint, a failed manifest entry with an error string, and that artifact listed in the
manifest `errors` array; `test_rendering_failure_structured_error` (render.js failure)
asserts the same contract for `infographic.png`/`infographic.pdf`; and
`TestForcedDegradedModes` adds two patch-driven tests that run regardless of the host
toolchain — a forced `source_only` build (no mmdc, no Playwright) asserting the full
missing-artifact/hint/failed-manifest contract for all three rendered artifacts, and a
partial-Playwright run (valid PNG, zero-byte PDF) asserting that only the PDF is
reported missing while the valid PNG stays in `files`, the PDF manifest entry is
`failed` (not `ok` with 0 bytes), and the manifest `errors` array lists exactly the
failed artifacts.
Verbatim log: `.agents/tasks/phase0-corrections/test-outputs-log.txt`

### 2. Builder regression suite — `py -3.11 test_regression.py`

Result: **Ran 33 tests — OK (0 failures, 0 skips).**

Covers `/health` (200, `status`, `service`, `output`) and `/build` contracts
(200 for a valid payload, `status` starting with `completed`, response keys
`status/execution_id/folder/files/rendered/warnings/rendering_mode/missing_artifacts/
dependency_hints`), unique output folders for consecutive builds, folder-name pattern
`<slug>-<YYYYMMDD-HHMMSS>-<hex6>`, 400 validation errors with structured
`details` entries — including whitespace-only `topic` and whitespace-only
`content.title` over HTTP — and direct `validate_request()` unit cases (missing topic,
oversized topic, non-list key_concepts, empty title, whitespace-only topic/title,
whitespace-only nested concept title and takeaway item, >10 key concepts, valid
payload). A new `TestReviewEndpoints` class smoke-tests the preserved `/review/collect`
and `/review/analyze` contracts: missing `phase_id`/`execution_id` returns 400 with
`{"status": "error"}`, `/review/collect` returns the collected manifest JSON
(exercised through its idempotent skip path), and `/review/analyze` returns the
dry-run decision object with `decision` ∈ {APPROVED, CHANGES_REQUIRED}.
Verbatim log: `.agents/tasks/phase0-corrections/test-regression-log.txt`

### 3. Automation review cycle — `py -3.11 automation\tests\test_full_cycle.py`

Result: **18 PASS, 0 FAIL — CYCLE TEST: ALL PASSED.**

Dry-run phase-completion detection, artifact collection fixtures, review decision
engine (CHANGES_REQUIRED with blocker, then APPROVED), correction task creation, and
two-round review history.
Verbatim log: `.agents/tasks/phase0-corrections/test-full-cycle-log.txt`

## Full-mode build evidence

The regression suite's last two builds rendered in `full` mode with distinct folders,
e.g. `output/regression-test-topic-20261212-093018-4b68c0/` and
`output/regression-test-topic-20261212-093025-8ad35c/`, each containing:

| File | Size (bytes) |
| --- | --- |
| architecture.mmd | 19 |
| architecture.svg | 196116 |
| build_manifest.json | 1198 |
| explanations.md | 418 |
| illustration_prompts.md | 75 |
| index.html | 3188 |
| infographic.pdf | 81145 |
| infographic.png | 198956 |
| learning_content.json | 894 |

The corresponding `build_manifest.json` records `rendering_mode: "full"`,
an ISO-8601 UTC timestamp, per-artifact `status/size_bytes/error` entries that are all
`ok`, and empty `warnings`/`errors`, matching the HTTP response `status: "completed"`.

Degraded behavior is asserted deterministically by `test_missing_asset_warning`,
`test_rendering_failure_structured_error`, and the two `TestForcedDegradedModes`
tests (forced `source_only`, and partial Playwright output with a zero-byte PDF) in
the output suite; these force tool-resolution/render failures and assert
`completed_with_warnings`, `missing_artifacts`, `dependency_hints`, failed manifest
entries, and the manifest `errors` array, as described in section 1.
