# Phase 0 — Implementation Review (Corrections)

Scope reviewed: `git diff a623a6f...HEAD` on `phase/0-corrections` — `local_builder.py`, `test_outputs.py`, `test_regression.py`, the five documents under `docs/`, `docs/phase0/test_execution_report.md`, and removal of the stale tracked `__pycache__/local_builder.cpython-312.pyc`. The development-review automation (`automation/`, `workflow.json`, `render.js`) is unchanged apart from being exercised by the full-cycle test.

## What changed in the builder (`local_builder.py`)

- **Validation gate first** (`validate_request()`, `_ValidationError`, `_str`/`_list`/`_bad_str` helpers): every required field is type-checked, length-capped, and rejected when blank after stripping, including nested `content.key_concepts[*]` and `content.workflow_steps[*]` members and individual `takeaways`/`interview_questions`/`illustration_prompts` items. Optional fields keep looser rules (`content.key_concepts[*].example` type-checked only; `level` optional). `build()` raises before any filesystem work, and the `/build` handler converts the exception into a structured 400 with `details`.
- **Per-artifact outcome tracking** (`build()`): `architecture.svg`, `infographic.png`, and `infographic.pdf` each get an independent boolean and error string. `files` membership, `missing_artifacts`, `rendering_mode` (conjunction over `svg_ok`/`png_ok`/`pdf_ok` → `full` / `degraded` / `source_only`), and manifest entries are all derived from those per-artifact outcomes, so response, manifest, and disk cannot contradict each other in partial-render situations.
- **Rendering tool resolution** (`_resolve_mmdc()`, `_resolve_playwright()`, `_mmdc_env()`): the project-local `node_modules/.bin/mmdc` is preferred over a stale global install; Playwright resolution requires the local `node_modules/playwright`; `_mmdc_env()` points Puppeteer at the newest Playwright-managed Chromium unless the user pinned `PUPPETEER_EXECUTABLE_PATH`, which is what makes SVG rendering work on this machine. Extracting these as module-level functions created the seams the forced-degraded tests patch.
- **SVG gate** (`_validate_svg()`): existence, non-zero size, `<svg` root presence, and closing/self-closing marker checks; invalid files are deleted and excluded rather than reported produced. The check is byte-substring based rather than a full XML parse (known issue KI-1); the test suite applies the stronger `xml.etree.ElementTree.fromstring` parse.
- **Manifest** (`_artifact_entry()`, manifest construction in `build()`): `ok` requires an existing non-zero-size file; zero-byte files become `failed` with the caller's error or a generated "exists but is empty (0 bytes)" message; absent artifacts without an error are `skipped`. The manifest records execution id, topic, UTC timestamp, rendering mode, per-artifact entries, warnings, and a top-level `errors` array built from failed rendered entries. The self-referencing `build_manifest.json` size entry is converged by rewriting until the serialized length matches the on-disk size.
- **Status semantics**: `completed` only in full mode; `completed_with_warnings` whenever warnings exist or the mode is `degraded`/`source_only`. A hint backstop guarantees an install suggestion for every class of missing artifact even when the tool was found but failed (wording limitation tracked as KI-2).
- **Endpoint surface unchanged**: `/health`, `/build`, `/review/collect`, `/review/analyze` keep their prior request/response contracts, loopback binding, body-size caps, and dry-run gating (`REVIEW_LIVE_MODE`).

## What changed in the tests

- `test_outputs.py`: `TestBuildArtifactsAndManifest` performs a fresh in-process build and asserts all six artifact types plus the manifest contract; `TestOutputFiles` scans the output tree (preferring the folder just produced); failure-injection tests (`test_missing_asset_warning`, `test_rendering_failure_structured_error`) assert the full degraded contract; `TestForcedDegradedModes` patches `local_builder._resolve_mmdc`/`_resolve_playwright` (and, for the partial-render case, the `subprocess.run` used for `render.js`) and redirects `ROOT`/`OUT` into a temp directory, restoring everything in `finally`, so the `source_only` and partial-PNG/PDF contracts are asserted deterministically on a fully provisioned machine without touching the real output tree.
- `test_regression.py`: `/health` and `/build` contract tests (previously absent), whitespace-validation 400s over HTTP, `validate_request()` unit cases including nested members, unique-folder assertions, and `TestReviewEndpoints` smoke tests for the preserved review handlers.
- No existing test was weakened: the pre-suite output-folder tests remain, and every previously warning-only assertion was strengthened to assert the full response/manifest contract.

## What changed in the docs (Fix 8)

`docs/README.md` gained the Rendering Modes section and the current response schema, and its Known Limitations were rewritten to match the real behavior (including the substring SVG gate and dependency-hint wording). `docs/01`–`docs/05` were refreshed to commit `b4172e4`, with `docs/05_DOCUMENTATION_VALIDATION.md` re-validated at PASS 90 / WARN 5 / FAIL 0. `docs/phase0/test_execution_report.md` now enumerates per-test coverage and matches the run counts in the logs (22/33/18).

## Independent review verdict

The external review of commit `b4172e4` (`.agents/tasks/phase0-corrections/review.json`, reviewDoc `.agents/tasks/phase0-corrections/review.md`) returned **APPROVED**. All seven prior findings were confirmed resolved and pinned by tests; the three remaining observations are minor and non-blocking, and they are carried in `known_issues.md` as KI-1 (substring SVG validation), KI-2 (dependency hints conflating missing with failing tools), and KI-3 (endpoint smoke-test fixture residue). No blocking finding is open.

## Risks and residual exposure

- The builder remains single-threaded (`http.server.HTTPServer`); concurrent builds queue (KI-6).
- Rendering subprocesses have no retry; failures degrade the build mode instead of failing the request, which is the documented intended behavior (KI-5).
- The three minor review observations above are accepted for this phase with documented workarounds (the test suite's XML parse, per-artifact manifest errors, and manual cleanup of fixture directories).
- Generated `output/` folders are gitignored; evidence for this phase is the committed test report and the verbatim logs under `.agents/tasks/phase0-corrections/`, not committed artifacts.
