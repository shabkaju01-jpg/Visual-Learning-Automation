#!/usr/bin/env python3
"""github_client.py — GitHub integration for VLAS review automation.

Provides: create_pr, add_review_comment, get_pr_status.
Never merges automatically.
Logs all API calls to automation/.logs/github_YYYYMMDD.log.
"""

import json
import logging
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AUTOMATION = ROOT / "automation"
LOGS_DIR = AUTOMATION / ".logs"

GITHUB_API_BASE = "https://api.github.com"


def setup_github_logger() -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"github_{datetime.now().strftime('%Y%m%d')}.log"
    logger = logging.getLogger("github_client")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_file, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
        logger.addHandler(logging.StreamHandler(sys.stdout))
    return logger


def _get_config():
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPO", "")
    base_branch = os.environ.get("GITHUB_BASE_BRANCH", "main")
    return token, repo, base_branch


def _api_request(method: str, path: str, payload: dict | None, token: str, logger: logging.Logger) -> dict:
    url = f"{GITHUB_API_BASE}{path}"
    body = json.dumps(payload).encode("utf-8") if payload else None
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "VLAS-Review-Automation/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    logger.info("API %s %s payload_keys=%s", method, url, list(payload.keys()) if payload else [])

    with urllib.request.urlopen(req, timeout=30) as resp:
        response_data = json.loads(resp.read().decode("utf-8"))
        logger.info("Response %s from %s: %s", resp.status, url, str(response_data)[:200])
        return response_data


def _dry_run_result(operation: str, **kwargs) -> dict:
    return {
        "dry_run": True,
        "operation": operation,
        "message": "GITHUB_TOKEN not set — operating in dry-run mode. No GitHub API calls made.",
        **kwargs,
    }


def create_pr(phase_id: str, branch: str, title: str, body: str) -> dict:
    logger = setup_github_logger()
    token, repo, base_branch = _get_config()

    if not token:
        result = _dry_run_result("create_pr", phase_id=phase_id, branch=branch, title=title)
        logger.info("DRY-RUN create_pr: phase=%s branch=%s", phase_id, branch)
        return result

    if not repo:
        return {"error": "GITHUB_REPO env var not set (expected format: owner/repo)"}

    payload = {
        "title": title,
        "body": body,
        "head": branch,
        "base": base_branch,
        "draft": False,
    }

    try:
        response = _api_request("POST", f"/repos/{repo}/pulls", payload, token, logger)
        return {
            "pr_number": response.get("number"),
            "pr_url": response.get("html_url"),
            "state": response.get("state"),
            "phase_id": phase_id,
        }
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        logger.error("create_pr HTTPError %s: %s", exc.code, body_text)
        return {"error": f"HTTP {exc.code}: {body_text[:300]}"}
    except Exception as exc:
        logger.error("create_pr error: %s", exc)
        return {"error": str(exc)}


def add_review_comment(pr_number: int, body: str) -> dict:
    logger = setup_github_logger()
    token, repo, _ = _get_config()

    if not token:
        result = _dry_run_result("add_review_comment", pr_number=pr_number)
        logger.info("DRY-RUN add_review_comment: pr=%s", pr_number)
        return result

    if not repo:
        return {"error": "GITHUB_REPO env var not set"}

    payload = {"body": body}
    try:
        response = _api_request("POST", f"/repos/{repo}/issues/{pr_number}/comments", payload, token, logger)
        return {
            "comment_id": response.get("id"),
            "comment_url": response.get("html_url"),
            "pr_number": pr_number,
        }
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        logger.error("add_review_comment HTTPError %s: %s", exc.code, body_text)
        return {"error": f"HTTP {exc.code}: {body_text[:300]}"}
    except Exception as exc:
        logger.error("add_review_comment error: %s", exc)
        return {"error": str(exc)}


def get_pr_status(pr_number: int) -> dict:
    logger = setup_github_logger()
    token, repo, _ = _get_config()

    if not token:
        result = _dry_run_result("get_pr_status", pr_number=pr_number)
        logger.info("DRY-RUN get_pr_status: pr=%s", pr_number)
        return result

    if not repo:
        return {"error": "GITHUB_REPO env var not set"}

    try:
        response = _api_request("GET", f"/repos/{repo}/pulls/{pr_number}", None, token, logger)
        return {
            "pr_number": pr_number,
            "state": response.get("state"),
            "mergeable": response.get("mergeable"),
            "mergeable_state": response.get("mergeable_state"),
            "title": response.get("title"),
            "url": response.get("html_url"),
        }
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        logger.error("get_pr_status HTTPError %s: %s", exc.code, body_text)
        return {"error": f"HTTP {exc.code}: {body_text[:300]}"}
    except Exception as exc:
        logger.error("get_pr_status error: %s", exc)
        return {"error": str(exc)}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="GitHub client for VLAS review automation.")
    sub = parser.add_subparsers(dest="command")

    pr_p = sub.add_parser("create-pr")
    pr_p.add_argument("--phase", required=True)
    pr_p.add_argument("--branch", required=True)
    pr_p.add_argument("--title", required=True)
    pr_p.add_argument("--body", default="")

    comment_p = sub.add_parser("add-comment")
    comment_p.add_argument("--pr", type=int, required=True)
    comment_p.add_argument("--body", required=True)

    status_p = sub.add_parser("pr-status")
    status_p.add_argument("--pr", type=int, required=True)

    args = parser.parse_args()

    if args.command == "create-pr":
        print(json.dumps(create_pr(args.phase, args.branch, args.title, args.body), indent=2))
    elif args.command == "add-comment":
        print(json.dumps(add_review_comment(args.pr, args.body), indent=2))
    elif args.command == "pr-status":
        print(json.dumps(get_pr_status(args.pr), indent=2))
    else:
        parser.print_help()
