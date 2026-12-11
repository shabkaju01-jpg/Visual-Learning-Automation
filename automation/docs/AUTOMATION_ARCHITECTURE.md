# VLAS Review Automation — Architecture

## Full Review Cycle (Sequence Diagram)

```mermaid
sequenceDiagram
    participant Dev as Developer (Kiro)
    participant PC as phase_complete.py
    participant N8N as n8n Workflow
    participant Builder as Python Builder (8765)
    participant CA as collect_artifacts.py
    participant RC as review_client.py
    participant RE as review_engine.py
    participant AI as AI Provider
    participant GH as github_client.py

    Dev->>PC: python phase_complete.py --phase X --status ready_for_review
    PC->>PC: Write .phase_status/X.json (execution_id)
    PC->>N8N: POST /webhook/vlas-review-trigger {phase_id, execution_id}
    N8N->>Builder: POST /review/collect {phase_id, execution_id}
    Builder->>CA: subprocess call
    CA->>CA: Collect spec, diff, test report, arch changes
    CA-->>Builder: manifest JSON
    Builder-->>N8N: manifest JSON
    N8N->>Builder: POST /review/analyze {phase_id, execution_id}
    Builder->>RC: subprocess call (--dry-run or live)
    RC->>AI: POST /v1/chat/completions (if live)
    AI-->>RC: review JSON
    RC->>RE: (called by builder)
    RE->>RE: Apply decision rules
    RE-->>Builder: decision JSON
    Builder-->>N8N: {decision, blocker_count, flags}
    N8N-->>PC: {execution_id, decision, next_action}
    PC-->>Dev: Print decision + execution_id

    alt CHANGES_REQUIRED
        RE->>RE: Write .phase_status/X_correction_task.md
        Dev->>Dev: Read correction task, fix code
        Dev->>PC: phase_complete.py --status corrections_complete
        PC->>PC: Write new .phase_status/X.json
        Dev->>Dev: python revalidation.py --phase X
        Note over Dev,RE: Repeat review cycle (round 2+)
    else APPROVED
        RE->>RE: Write .phase_status/X_approved.json
        Dev->>GH: (optional) python github_client.py create-pr ...
        Note over Dev,GH: Human reviews and merges in GitHub UI
    end
```

## Component Responsibilities

| Component | File | Responsibility |
|---|---|---|
| Phase complete | `scripts/phase_complete.py` | Receives developer signal, writes phase status, triggers n8n webhook |
| Artifact collector | `scripts/collect_artifacts.py` | Gathers spec, diff, test report, arch changes, known issues |
| Review client | `scripts/review_client.py` | Sends structured prompt to AI, parses JSON response, retries on failure |
| Review engine | `scripts/review_engine.py` | Applies conservative decision rules, writes correction task or approved record |
| Revalidation | `scripts/revalidation.py` | Increments review round, re-runs collect+review, appends to history |
| GitHub client | `scripts/github_client.py` | Creates PRs and comments; dry-run when GITHUB_TOKEN absent |
| Test runner | `scripts/run_tests.py` | Discovers and runs unit tests, produces JSON report |
| n8n workflow | `workflows/dev_review_automation.workflow.json` | Orchestrates HTTP calls between builder endpoints |
| Builder (new routes) | `local_builder.py` | Exposes `/review/collect` and `/review/analyze` as HTTP endpoints |

## Phase Status State Machine

```mermaid
stateDiagram-v2
    [*] --> ready_for_review: phase_complete.py --status ready_for_review
    ready_for_review --> reviewing: n8n webhook received
    reviewing --> CHANGES_REQUIRED: AI returns CHANGES_REQUIRED or HIGH/CRITICAL findings
    reviewing --> APPROVED: AI returns APPROVED, no blockers
    CHANGES_REQUIRED --> corrections_complete: phase_complete.py --status corrections_complete
    corrections_complete --> reviewing: revalidation.py (round N+1)
    APPROVED --> [*]: Developer creates PR manually
```

## Artifact Directory Layout

```
automation/
  .artifacts/
    EXECUTION_ID/
      manifest.json          ← collection manifest
      phase_spec.md          ← phase specification
      git_diff.patch         ← git diff output
      changed_files.json     ← list of changed files
      test_report.json       ← test runner output
      arch_changes.json      ← whether arch file was touched
      known_issues.md        ← optional issues file
      review_raw.txt         ← raw AI response (live mode)
      review_result.json     ← parsed AI review
      decision.json          ← final engine decision
  .phase_status/
    PHASE_ID.json                     ← current status
    PHASE_ID_correction_task.md       ← findings for developer
    PHASE_ID_approved.json            ← approval record
    PHASE_ID_review_history.json      ← all rounds
    PHASE_ID_issues.md                ← developer-written known issues
  .logs/
    YYYYMMDD.log             ← daily log per script
    github_YYYYMMDD.log      ← GitHub API call log
    audit.log                ← append-only state transitions
```
