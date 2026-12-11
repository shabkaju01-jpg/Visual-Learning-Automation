# VLAS Review Automation — Security

## Secrets management

**All credentials are environment variables only.**

No secret value may appear in:
- `automation_config.yaml`
- Any workflow JSON file (`dev_review_automation.workflow.json`, `test_fixtures.workflow.json`)
- Any Python script
- Any committed file in the repository

The only files that should contain real secrets are `.env` (at the repo root) and the host OS environment. Both are gitignored.

## .env gitignore verification

The root `.gitignore` must include:
```
.env
automation/.logs/
automation/.artifacts/
automation/.phase_status/
```

Verify with:
```powershell
Select-String "^\.env" .gitignore
```

## Required vs optional environment variables

| Variable | Required for | Default | Description |
|---|---|---|---|
| `REVIEW_AI_API_KEY` | Live AI review | — | API key for the AI provider. Leave empty for local providers (Ollama, LM Studio). |
| `REVIEW_AI_BASE_URL` | Live AI review | `https://api.openai.com` | Base URL of the OpenAI-compatible endpoint. |
| `REVIEW_AI_MODEL` | Live AI review | `gpt-4o` | Model identifier. |
| `REVIEW_AI_PROVIDER` | Logging only | `openai` | Provider name, used in log messages. |
| `REVIEW_LIVE_MODE` | Live AI review | `0` | Set to `1` to call the real API. Default is dry-run. |
| `GITHUB_TOKEN` | GitHub PR creation | — | Personal access token with `repo` scope. |
| `GITHUB_REPO` | GitHub PR creation | — | `owner/repo` format. |
| `GITHUB_BASE_BRANCH` | GitHub PR creation | `main` | Target branch for PRs. |

## Graceful degradation

| Missing secret | Behaviour |
|---|---|
| `REVIEW_AI_API_KEY` | If `REVIEW_LIVE_MODE=0` (default), the fixture response is used and no API call is made. If `REVIEW_LIVE_MODE=1` with an empty key, the OpenAI API will return a 401 and the script will log the error and exit with code 1. |
| `GITHUB_TOKEN` | All `github_client.py` functions return `{"dry_run": true, "message": "GITHUB_TOKEN not set..."}`. No GitHub API calls are made. |
| `REVIEW_AI_BASE_URL` | Defaults to `https://api.openai.com`. |
| `REVIEW_AI_MODEL` | Defaults to `gpt-4o`. |

## Network exposure

- The Python builder listens on `127.0.0.1:8765` (loopback only). It is not exposed to the network.
- n8n listens on `localhost:5678`. Do not expose it publicly without authentication.
- Webhook URLs in the n8n workflow JSON use `localhost` and `127.0.0.1` only.

## Audit trail

Every state transition is appended to `automation/.logs/audit.log` as a JSON line. The file is append-only. Do not delete it. It is gitignored so it stays local to the machine.

## API key rotation

1. Generate a new key at your AI provider.
2. Update `.env` with the new value.
3. Restart the builder (`python local_builder.py`).
4. No code changes are needed.

## GitHub token scope

The `GITHUB_TOKEN` requires only the `repo` scope (read + write to repository contents, issues, and pull requests). Do not use a token with `admin:org` or `delete_repo` scope.
