# VLAS Review Automation — Setup Guide

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.12+ | Standard library only; no extra packages needed |
| n8n | 1.123.106+ | Running at http://localhost:5678 |
| VLAS Python builder | — | Running at http://127.0.0.1:8765 |
| Git | any | Required for diff collection |

## Install

No Python packages beyond the standard library are required. All scripts import only `json`, `subprocess`, `urllib`, `pathlib`, `logging`, and `uuid`.

```powershell
# Verify Python
python --version   # expect 3.12.x

# From the repo root, verify the builder is responding
Invoke-RestMethod http://127.0.0.1:8765/health
```

## Configure

1. Copy the env template:
   ```powershell
   Copy-Item automation\config\.env.example .env
   ```

2. Edit `.env` and fill in your credentials. For dry-run testing, only `REVIEW_LIVE_MODE=0` (the default) is needed.

3. The tunables file `automation/config/automation_config.yaml` ships ready-to-use. Edit it only if you need to change timeouts, model names, or the builder URL.

## Import the n8n workflow

1. Open n8n at http://localhost:5678.
2. Click **Workflows → Import from file**.
3. Select `automation/workflows/dev_review_automation.workflow.json`.
4. Activate the workflow.

For dry-run testing, also import `automation/workflows/test_fixtures.workflow.json`.

## Add builder endpoints

The `/review/collect` and `/review/analyze` routes must be present in `local_builder.py`. They are added as part of this feature; verify they exist:

```powershell
Select-String "review/collect" local_builder.py
```

Restart the builder after any change to `local_builder.py`:
```powershell
python local_builder.py
```

## Test the dry-run cycle

Run the full end-to-end test (all dry-run, no network calls):

```powershell
python automation\tests\test_full_cycle.py
```

All assertions should print `PASS`. Exit code 0.

## Signal phase complete from Kiro

When a phase implementation is ready:

```powershell
python automation\scripts\phase_complete.py --phase phase-01 --status ready_for_review --notes "Initial implementation complete"
```

This writes `automation/.phase_status/phase-01.json` and POSTs to the n8n webhook. The webhook triggers artifact collection, AI review, and returns a decision.

After correcting findings:

```powershell
python automation\scripts\phase_complete.py --phase phase-01 --status corrections_complete
python automation\scripts\revalidation.py --phase phase-01
```

## Read findings and correction tasks

After a `CHANGES_REQUIRED` decision, the correction task is at:
```
automation/.phase_status/PHASE_ID_correction_task.md
```

It lists all findings grouped by severity with file, line, description, and suggestion.

## Enable live AI review

Set `REVIEW_LIVE_MODE=1` in `.env` and ensure `REVIEW_AI_API_KEY` and `REVIEW_AI_MODEL` are set. The builder's `/review/analyze` endpoint reads this variable.

## Human control gates

Three actions are always manual and can never be automated:

**Gate 1 — PR merge**
The automation creates the PR but never calls the GitHub merge API. A human must merge in the GitHub UI after reviewing the AI findings and any CI status checks.

**Gate 2 — Next phase start**
The developer must explicitly run `phase_complete.py --phase NEXT_PHASE --status ready_for_review`. No script triggers the next phase automatically.

**Gate 3 — Architectural changes**
If the diff touches `docs/02_SYSTEM_ARCHITECTURE.md`, `review_engine.py` adds an `ARCH_REVIEW_REQUIRED` flag to the decision output. The PR description will note this flag. A human must confirm the architecture change is intentional before merging.
