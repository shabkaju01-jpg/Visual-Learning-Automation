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

Result: **Ran 20 tests — OK (0 failures, 0 skips).**

Covers all six artifact types end to end for a fresh build:
`learning_content.json` (JSON), `architecture.mmd` (Mermaid source), `architecture.svg`
(SVG), `index.html` (HTML), `infographic.png` (PNG, magic-byte and IHDR dimension
checks), `infographic.pdf` (PDF header check), plus `build_manifest.json` field/status
validation, output-folder hex-suffix naming, mmdc-absent warning behavior, and
structured handling of a render.js failure.
Verbatim log: `.agents/tasks/phase0-corrections/test-outputs-log.txt`

### 2. Builder regression suite — `py -3.11 test_regression.py`

Result: **Ran 24 tests — OK (0 failures, 0 skips).**

Covers `/health` (200, `status`, `service`, `output`) and `/build` contracts
(200 for a valid payload, `status` starting with `completed`, response keys
`status/execution_id/folder/files/rendered/warnings/rendering_mode/missing_artifacts/
dependency_hints`), unique output folders for consecutive builds, folder-name pattern
`<slug>-<YYYYMMDD-HHMMSS>-<hex6>`, 400 validation errors with structured
`details` entries, and direct `validate_request()` unit cases (missing topic, oversized
topic, non-list key_concepts, empty title, >10 key concepts, valid payload).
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

Degraded behavior is exercised by `test_missing_asset_warning` and
`test_rendering_failure_structured_error` in the output suite, which force mmdc
absence and a render.js failure and assert warnings, missing-artifact reporting, and a
non-`completed` final status.
