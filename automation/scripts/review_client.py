#!/usr/bin/env python3
"""review_client.py — Send collected artifacts to an AI reviewer and return structured JSON.

Usage:
    python review_client.py --execution-id UUID --phase PHASE_ID [--dry-run]
"""

import argparse
import json
import logging
import os
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
ARTIFACTS_DIR = AUTOMATION / ".artifacts"
LOGS_DIR = AUTOMATION / ".logs"

FIXTURE_DIR = AUTOMATION / "tests" / "fixtures"

REVIEW_SCHEMA = {
    "decision": "APPROVED or CHANGES_REQUIRED",
    "summary": "string",
    "findings": [
        {
            "severity": "CRITICAL|HIGH|MEDIUM|LOW|INFO",
            "category": "string",
            "file": "string or null",
            "line": "integer or null",
            "description": "string",
            "suggestion": "string",
        }
    ],
    "confidence": "float 0.0-1.0",
    "reviewed_at": "ISO8601",
}

SYSTEM_PROMPT = """You are a senior software engineer conducting a code review.
Analyse the provided phase specification, git diff, test results, and known issues.
Return ONLY valid JSON — no markdown, no code fences, no explanatory text — matching exactly this schema:
{
  "decision": "APPROVED" or "CHANGES_REQUIRED",
  "summary": "<one paragraph>",
  "findings": [
    {
      "severity": "CRITICAL|HIGH|MEDIUM|LOW|INFO",
      "category": "<Security|Logic|Performance|Style|Documentation|Testing|Architecture>",
      "file": "<path or null>",
      "line": <integer or null>,
      "description": "<what is wrong>",
      "suggestion": "<how to fix>"
    }
  ],
  "confidence": <0.0-1.0>,
  "reviewed_at": "<ISO8601>"
}
Use CHANGES_REQUIRED if any CRITICAL or HIGH findings exist.
Return APPROVED only when the diff is production-ready."""


def setup_logging(execution_id: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s [%(levelname)s] review_client exec={execution_id} %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )


def append_audit(entry: dict):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOGS_DIR / "audit.log", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def truncate_to_tokens(text: str, max_tokens: int = 8000) -> str:
    """Rough 4-chars-per-token truncation."""
    limit = max_tokens * 4
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n[... truncated ...]"


def strip_think_tags(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def extract_json(text: str) -> dict:
    text = strip_think_tags(text)
    # Remove markdown code fences
    text = re.sub(r"```(?:json)?", "", text).strip()
    # Find the first {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError("No JSON object found in AI response")


def load_artifacts(execution_id: str) -> dict:
    exec_dir = ARTIFACTS_DIR / execution_id
    manifest_path = exec_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"No manifest for execution_id={execution_id}. Run collect_artifacts.py first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    spec_content = ""
    spec_path = exec_dir / "phase_spec.md"
    if spec_path.exists():
        spec_content = spec_path.read_text(encoding="utf-8", errors="replace")

    diff_content = ""
    diff_path = exec_dir / "git_diff.patch"
    if diff_path.exists():
        diff_content = diff_path.read_text(encoding="utf-8", errors="replace")

    test_report = {}
    test_path = exec_dir / "test_report.json"
    if test_path.exists():
        test_report = json.loads(test_path.read_text(encoding="utf-8"))

    known_issues = ""
    issues_path = exec_dir / "known_issues.md"
    if issues_path.exists():
        known_issues = issues_path.read_text(encoding="utf-8", errors="replace")

    return {
        "manifest": manifest,
        "spec": spec_content,
        "diff": diff_content,
        "test_report": test_report,
        "known_issues": known_issues,
    }


def build_user_prompt(artifacts: dict) -> str:
    phase_id = artifacts["manifest"]["phase_id"]
    spec = artifacts["spec"] or "(Phase spec not found)"
    diff = truncate_to_tokens(artifacts["diff"] or "(No diff available)")
    test_summary = json.dumps(artifacts["test_report"], indent=2)[:2000]
    issues = artifacts["known_issues"] or "(No known issues)"

    return f"""## Phase Review Request: {phase_id}

### Phase Specification
{spec}

### Git Diff (truncated to 8000 tokens)
```
{diff}
```

### Test Report Summary
```json
{test_summary}
```

### Known Issues
{issues}

Please review the above and return a JSON review object."""


def call_ai(user_prompt: str, provider_config: dict) -> str:
    base_url = provider_config["base_url"].rstrip("/")
    api_key = provider_config.get("api_key", "")
    model = provider_config["model"]

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
    }
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    url = f"{base_url}/v1/chat/completions"
    delays = [2, 4, 8]
    last_exc = None

    for attempt, delay in enumerate(delays, 1):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < len(delays):
                logging.warning("HTTP %s on attempt %d, retrying in %ds", exc.code, attempt, delay)
                time.sleep(delay)
                last_exc = exc
            else:
                raise
        except Exception as exc:
            last_exc = exc
            if attempt < len(delays):
                logging.warning("Error on attempt %d: %s, retrying in %ds", attempt, exc, delay)
                time.sleep(delay)
            else:
                raise

    raise last_exc


def fixture_response() -> dict:
    fixture_path = FIXTURE_DIR / "sample_review_response.json"
    if fixture_path.exists():
        return json.loads(fixture_path.read_text(encoding="utf-8"))
    # Minimal fallback
    return {
        "decision": "CHANGES_REQUIRED",
        "summary": "Dry-run fixture response.",
        "findings": [
            {
                "severity": "HIGH",
                "category": "Testing",
                "file": "automation/scripts/review_client.py",
                "line": None,
                "description": "Dry-run placeholder finding.",
                "suggestion": "Replace with real AI review.",
            }
        ],
        "confidence": 1.0,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }


def main():
    parser = argparse.ArgumentParser(description="Request AI code review for a phase execution.")
    parser.add_argument("--execution-id", required=True, dest="execution_id")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    setup_logging(args.execution_id)

    exec_dir = ARTIFACTS_DIR / args.execution_id
    result_path = exec_dir / "review_result.json"

    # Idempotency
    if result_path.exists():
        logging.info("Idempotency skip: review already completed for execution_id=%s", args.execution_id)
        print(result_path.read_text(encoding="utf-8"))
        return

    exec_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        logging.info("Dry-run mode: returning fixture response")
        review_data = fixture_response()
        raw_response = json.dumps(review_data)
    else:
        artifacts = load_artifacts(args.execution_id)
        user_prompt = build_user_prompt(artifacts)

        provider = os.environ.get("REVIEW_AI_PROVIDER", "openai")
        base_url = os.environ.get("REVIEW_AI_BASE_URL", "https://api.openai.com")
        api_key = os.environ.get("REVIEW_AI_API_KEY", "")
        model = os.environ.get("REVIEW_AI_MODEL", "gpt-4o")

        provider_config = {"provider": provider, "base_url": base_url, "api_key": api_key, "model": model}
        logging.info("Calling AI provider=%s model=%s", provider, model)

        raw_response = call_ai(user_prompt, provider_config)
        (exec_dir / "review_raw.txt").write_text(raw_response, encoding="utf-8")

        review_data = extract_json(raw_response)

    # Ensure required fields
    review_data.setdefault("reviewed_at", datetime.now(timezone.utc).isoformat())
    review_data.setdefault("confidence", 0.5)

    result_path.write_text(json.dumps(review_data, indent=2, ensure_ascii=False), encoding="utf-8")

    append_audit({
        "event": "review_completed",
        "execution_id": args.execution_id,
        "phase_id": args.phase,
        "decision": review_data.get("decision"),
        "findings_count": len(review_data.get("findings", [])),
        "dry_run": args.dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    logging.info("Review complete: decision=%s findings=%d", review_data.get("decision"), len(review_data.get("findings", [])))
    print(json.dumps(review_data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
