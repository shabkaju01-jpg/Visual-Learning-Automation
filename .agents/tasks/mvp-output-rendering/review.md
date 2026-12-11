# Review: MVP Output Rendering and Export

Commit reviewed: `bb9ba56` — only commit in repo (initial state).

---

## Evidence Summary

**Outputs confirmed present** (`output/machine-learning-basics-20261211-124849/`):
All eight files exist with non-zero size. PDF starts with `%PDF`, SVG starts with `<svg`, PNG magic bytes are `\x89PNG`. File sizes: SVG ~200 KB, PNG ~200 KB, PDF ~79 KB.

**Tests**: `test_outputs.py` has exactly 9 `def test_` methods matching the commit message. Test suite passed (`Ran 9 tests in 5.840s OK` per recorded evidence).

---

## Blockers

### B1 — index.html always uses the `<pre>` fallback; the `<img src="architecture.svg">` branch is unreachable

**File/Line**: `local_builder.py` — `make_html()` call and diagram conditional at lines 11–19 (the `diagram=` assignment); `(folder/"index.html").write_text(make_html(p,folder))` precedes the mmdc block.

**Evidence**:
- `make_html(p, folder)` checks `(folder/"architecture.svg").exists()` at the time it runs.
- `index.html` is written before the mmdc subprocess block; `architecture.svg` does not yet exist.
- Confirmed in a live output: `output/machine-learning-basics-20261211-124849/index.html` contains `<pre>graph LR…</pre>` at position 2418, not `<img class="diagram" src="architecture.svg">`, even though `architecture.svg` (200 KB) is present in the same folder.

**User-visible consequence**: Opening `index.html` always shows raw Mermaid source text in a `<pre>` block instead of the rendered diagram image. The requirement "Ensure index.html can display the generated SVG" (Phase 1, requirement 6) is not met.

**Correction**: Regenerate (or patch) `index.html` after `architecture.svg` has been confirmed written. The simplest fix is to move the `index.html` write step to after the mmdc block, or to overwrite only the diagram element in the HTML after SVG generation succeeds.

---

### B2 — No npx fallback in the mmdc resolution chain

**File/Line**: `local_builder.py`, lines starting at `m=shutil.which("mmdc")`.

**Evidence**:
```
m=shutil.which("mmdc")
if not m: m=str(ROOT/"node_modules"/".bin"/"mmdc") if (...mmdc).exists() or (...mmdc.cmd).exists() else None
```
When both resolve to `None`, execution falls through to `else: r["rendered"]["architecture_svg"]=False; r["warnings"].append("mmdc not installed; source .mmd saved")`. There is no `npx mmdc` invocation anywhere in `local_builder.py` or `render.js` (confirmed with `Select-String "npx"`).

**User-visible consequence**: On a system where mmdc is not installed globally and not in `node_modules/.bin` but `npx` is available, SVG generation silently skips rather than attempting `npx mmdc`. Acceptance criterion 5 ("mmdc fallback chain is implemented (global → local node_modules → npx)") is not met.

**Correction**: Add a third branch: if both global and local resolve to `None`, set `m = ["npx", "mmdc"]` and call subprocess with that as a list (not a plain string). Guard with a check that `shutil.which("npx")` or `shutil.which("npx.cmd")` resolves before attempting.

---

## Non-blocking observations (informational only)

- **SVG validation in `local_builder.py`**: present and correct — checks existence, size > 0, and `b"<svg" in svg.read_bytes()` (line 64). ✓ AC 7 met.
- **PNG/PDF validation in `local_builder.py`**: only file-existence and `size > 0` checks (line 72). Dimension and `%PDF` header checks exist only in `test_outputs.py`. The review criteria 8 and 9 say "is in place" and both validations ARE exercised by the automated tests, so this is judged adequate for AC 8/9.
- **Playwright robustness (AC 6 PNG/PDF)**: `page.on('console')`, `page.on('pageerror')`, post-render size checks, and `.catch(e=>{…;process.exit(1)})` are all present in `render.js`. ✓
- **All eight files listed in test_all_eight_files_exist**: confirmed. ✓
- **README updated**: all eight assets listed, `python test_outputs.py` noted. ✓ AC 10 met.
- **`test_rendering_failure_structured_error`**: the `patched_run` guard `hasattr(subprocess.run, "__wrapped__")` is always `False`, so it correctly calls `orig_run(bad_cmd)`. Behavior is correct; the guard is dead code but harmless.
