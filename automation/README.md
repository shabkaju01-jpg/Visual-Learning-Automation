# VLAS Review Automation

Automates the development review cycle for the Visual Learning Automation Studio:  
**Kiro → n8n → AI Review → Findings → GitHub PR**.

## Overview

When you finish implementing a phase, run one command. The automation collects the git diff, phase spec, and test results; sends them to an AI reviewer; applies conservative decision rules; and either hands you a correction task or prepares a GitHub PR. All in dry-run mode by default — no API keys required to get started.

## Quick Start

```powershell
# 1. Run the full end-to-end dry-run test (no API keys needed)
python automation\tests\test_full_cycle.py

# 2. Signal a phase is ready for review
python automation\scripts\phase_complete.py --phase phase-01 --status ready_for_review

# 3. After correcting findings, revalidate
python automation\scripts\phase_complete.py --phase phase-01 --status corrections_complete
python automation\scripts\revalidation.py --phase phase-01
```

## Directory Layout

```
automation/
  scripts/           Python scripts (phase_complete, collect_artifacts, review_engine, …)
  workflows/         n8n workflow JSON files
  config/            Configuration files and env template
  tests/             Unit tests and full-cycle integration test
    fixtures/        Sample data for dry-run testing
  docs/              Setup, architecture, failure recovery, security guides
  README.md          This file
```

## Dry-Run Cycle

All scripts accept `--dry-run`. In dry-run mode:
- `phase_complete.py` skips the webhook POST.
- `review_client.py` returns the fixture from `tests/fixtures/sample_review_response.json`.
- `github_client.py` returns a dry-run result when `GITHUB_TOKEN` is unset.

The full cycle test (`test_full_cycle.py`) runs the entire pipeline in dry-run mode and verifies all outcomes.

## Enable Live Mode

1. Copy `automation/config/.env.example` to `.env` at the repo root.
2. Set `REVIEW_AI_API_KEY`, `REVIEW_AI_BASE_URL`, `REVIEW_AI_MODEL`.
3. Set `REVIEW_LIVE_MODE=1`.
4. Restart the builder.

## Documentation

- [Setup Guide](docs/AUTOMATION_SETUP.md)
- [Architecture](docs/AUTOMATION_ARCHITECTURE.md)
- [Failure Recovery](docs/FAILURE_RECOVERY.md)
- [Security](docs/SECURITY.md)
