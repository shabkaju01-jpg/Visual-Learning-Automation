# VLAS Review Automation — Failure Recovery

## n8n is down

**Symptom:** `phase_complete.py` reports "Webhook delivery failed."

**Recovery:**
1. The phase status file was already written to `automation/.phase_status/PHASE_ID.json`.
2. Start n8n, then re-run `phase_complete.py` with the same arguments. The idempotency check skips re-writing the file only if the same commit+status is already recorded — to force re-trigger, delete the status file first:
   ```powershell
   Remove-Item automation\.phase_status\PHASE_ID.json
   python automation\scripts\phase_complete.py --phase PHASE_ID --status ready_for_review
   ```
3. Alternatively, POST the payload manually:
   ```powershell
   $body = Get-Content automation\.phase_status\PHASE_ID.json
   Invoke-RestMethod -Method POST -Uri http://localhost:5678/webhook/vlas-review-trigger -Body $body -ContentType application/json
   ```

## Ollama / AI provider times out

**Symptom:** `review_client.py` logs "Error on attempt 3" and exits with code 1.

**Recovery:**
1. Check Ollama: `Invoke-RestMethod http://127.0.0.1:11434/api/tags`
2. If Ollama is overloaded, wait and re-run `review_client.py` directly:
   ```powershell
   python automation\scripts\review_client.py --execution-id EXEC_ID --phase PHASE_ID
   ```
   The script is idempotent: if `review_result.json` already exists, it skips the API call.
3. Switch to dry-run to unblock the pipeline:
   ```powershell
   python automation\scripts\review_client.py --execution-id EXEC_ID --phase PHASE_ID --dry-run
   ```
   Then run `review_engine.py` manually to produce a decision.

## AI returns non-JSON

**Symptom:** `review_client.py` logs "No JSON object found in AI response".

**Recovery:**
1. The raw response is saved to `automation/.artifacts/EXEC_ID/review_raw.txt`.
2. Inspect the file to see what the model returned.
3. If the model is wrapping JSON in prose, consider a smaller/cleaner model.
4. Manual override: write a corrected `review_result.json` to `automation/.artifacts/EXEC_ID/` and run `review_engine.py --execution-id EXEC_ID --phase PHASE_ID`.

## Builder returns HTTP 400

**Symptom:** n8n's Collect Artifacts or AI Review node shows a 400 error.

**Recovery:**
1. Check the builder is running: `Invoke-RestMethod http://127.0.0.1:8765/health`
2. Check the builder log for the error message.
3. Test the endpoint directly:
   ```powershell
   $body = '{"phase_id":"phase-01","execution_id":"your-exec-id"}'
   Invoke-RestMethod -Method POST -Uri http://127.0.0.1:8765/review/collect -Body $body -ContentType application/json
   ```
4. Common causes: missing `execution_id` in payload, artifacts directory not writable.

## GitHub token missing or invalid

**Symptom:** `github_client.py create-pr` returns `{"dry_run": true, ...}`.

**Recovery:**
- If dry-run is intentional, nothing to do.
- To create a real PR: set `GITHUB_TOKEN` in `.env`, source the env, and re-run.
- If the token is expired: generate a new PAT at https://github.com/settings/tokens with `repo` scope.

## Artifact collection fails

**Symptom:** `collect_artifacts.py` exits with code 1 or manifest shows all artifacts as `not_found`.

**Recovery:**
- `collect_artifacts.py` never raises on missing artifacts; it records `not_found`. An exit code 1 means a filesystem permission error or the scripts directory is missing.
- Check the daily log: `automation/.logs/YYYYMMDD.log`.
- Run with verbose output: `python automation\scripts\collect_artifacts.py --phase X --execution-id Y 2>&1`.

## Re-trigger a stuck execution

An execution is stuck if it has a manifest but no `decision.json`.

```powershell
# 1. Check what exists
Get-ChildItem automation\.artifacts\EXEC_ID\

# 2. If review_result.json is missing, re-run review client
python automation\scripts\review_client.py --execution-id EXEC_ID --phase PHASE_ID --dry-run

# 3. Run review engine to produce decision
python automation\scripts\review_engine.py --execution-id EXEC_ID --phase PHASE_ID
```

## Manually advance past a failed review

If you need to override the review decision (e.g. for a hotfix):

1. Write a manual decision file:
   ```powershell
   $decision = @{
     execution_id = "manual-override"
     phase_id = "phase-01"
     decision = "APPROVED"
     ai_decision = "MANUAL"
     findings_summary = @{ critical = 0; high = 0; medium = 0; warning = 0; total = 0 }
     blocker_count = 0
     flags = @("MANUAL_OVERRIDE")
     timestamp = (Get-Date -Format "o")
   } | ConvertTo-Json
   $decision | Out-File automation\.phase_status\phase-01_approved.json -Encoding UTF8
   ```
2. Add an audit log entry explaining the override.
3. Document the reason in the PR description.
