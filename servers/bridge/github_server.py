"""MCP bridge server for GitHub integration.

Full read/write GitHub tools via the REST API.

Environment variables required:
  GITHUB_PAT - GitHub Personal Access Token (full scope)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.logging import configure_logging, get_logger  # noqa: E402

configure_logging()
logger = get_logger("mcp.bridge.github")

mcp = FastMCP(
    name="mcp-github-bridge",
    instructions="GitHub bridge server. Configure GITHUB_PAT in environment or .env.",
)

API_BASE = "https://api.github.com"


def _get_pat() -> str | None:
    return os.getenv("GITHUB_PAT") or os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")


def _headers() -> dict:
    pat = _get_pat()
    if not pat:
        raise RuntimeError("GITHUB_PAT / GITHUB_PERSONAL_ACCESS_TOKEN not configured")
    return {
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def _request(method: str, path: str, params: dict | None = None, json: dict | None = None) -> dict:
    url = f"{API_BASE}{path}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.request(method, url, headers=_headers(), params=params, json=json)
        if response.status_code >= 400:
            try:
                detail = response.json().get("message", response.text)
            except Exception:  # noqa: BLE001
                detail = response.text
            raise RuntimeError(f"GitHub API {response.status_code}: {detail}")
        if response.status_code == 204:
            return {}
        return response.json()


# ──────────────────────────────────────────────────────────────────────── #
# Repositories                                                              #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def github_get_repo(owner: str, repo: str) -> dict:
    """Get repository details (metadata, stars, language, default branch, etc.)."""
    try:
        return await _request("GET", f"/repos/{owner}/{repo}")
    except Exception as exc:  # noqa: BLE001
        logger.error("github_get_repo_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_list_repos(username: str = "", per_page: int = 30) -> dict:
    """List repositories. If username is empty, lists authenticated user's repos."""
    try:
        if username:
            data = await _request("GET", f"/users/{username}/repos", params={"per_page": per_page})
        else:
            data = await _request("GET", "/user/repos", params={"per_page": per_page})
        return {"status": "ok", "repos": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_list_repos_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_search_repos(query: str, per_page: int = 10) -> dict:
    """Search repositories by query (name, description, topics)."""
    try:
        data = await _request("GET", "/search/repositories", params={"q": query, "per_page": per_page})
        return {"status": "ok", "total_count": data.get("total_count", 0), "repos": data.get("items", [])}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_search_repos_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


# ──────────────────────────────────────────────────────────────────────── #
# Issues                                                                   #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def github_list_issues(owner: str, repo: str, state: str = "open", per_page: int = 30) -> dict:
    """List issues in a repository (state: open, closed, all)."""
    try:
        data = await _request(
            "GET", f"/repos/{owner}/{repo}/issues",
            params={"state": state, "per_page": per_page},
        )
        return {"status": "ok", "issues": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_list_issues_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_get_issue(owner: str, repo: str, issue_number: int) -> dict:
    """Get a single issue with its details."""
    try:
        return await _request("GET", f"/repos/{owner}/{repo}/issues/{issue_number}")
    except Exception as exc:  # noqa: BLE001
        logger.error("github_get_issue_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_create_issue(owner: str, repo: str, title: str, body: str = "", labels: list[str] | None = None) -> dict:
    """Create a new issue in a repository."""
    try:
        payload: dict = {"title": title, "body": body}
        if labels:
            payload["labels"] = labels
        return await _request("POST", f"/repos/{owner}/{repo}/issues", json=payload)
    except Exception as exc:  # noqa: BLE001
        logger.error("github_create_issue_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_comment_issue(owner: str, repo: str, issue_number: int, body: str) -> dict:
    """Add a comment to an issue or pull request."""
    try:
        return await _request("POST", f"/repos/{owner}/{repo}/issues/{issue_number}/comments", json={"body": body})
    except Exception as exc:  # noqa: BLE001
        logger.error("github_comment_issue_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_update_issue(owner: str, repo: str, issue_number: int, state: str = "", title: str = "", body: str = "") -> dict:
    """Update an issue (close it with state='closed', or change title/body)."""
    try:
        payload: dict = {}
        if state:
            payload["state"] = state
        if title:
            payload["title"] = title
        if body:
            payload["body"] = body
        return await _request("PATCH", f"/repos/{owner}/{repo}/issues/{issue_number}", json=payload)
    except Exception as exc:  # noqa: BLE001
        logger.error("github_update_issue_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


# ──────────────────────────────────────────────────────────────────────── #
# Pull Requests                                                            #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def github_list_pulls(owner: str, repo: str, state: str = "open", per_page: int = 30) -> dict:
    """List pull requests in a repository (state: open, closed, all)."""
    try:
        data = await _request(
            "GET", f"/repos/{owner}/{repo}/pulls",
            params={"state": state, "per_page": per_page},
        )
        return {"status": "ok", "pulls": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_list_pulls_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_get_pull(owner: str, repo: str, pull_number: int) -> dict:
    """Get pull request details."""
    try:
        return await _request("GET", f"/repos/{owner}/{repo}/pulls/{pull_number}")
    except Exception as exc:  # noqa: BLE001
        logger.error("github_get_pull_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_create_pull(
    owner: str, repo: str, title: str, head: str, base: str,
    body: str = "", draft: bool = False,
) -> dict:
    """Create a pull request."""
    try:
        payload = {"title": title, "head": head, "base": base, "body": body, "draft": draft}
        return await _request("POST", f"/repos/{owner}/{repo}/pulls", json=payload)
    except Exception as exc:  # noqa: BLE001
        logger.error("github_create_pull_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_merge_pull(owner: str, repo: str, pull_number: int, commit_message: str = "") -> dict:
    """Merge a pull request."""
    try:
        payload: dict = {}
        if commit_message:
            payload["commit_message"] = commit_message
        return await _request("PUT", f"/repos/{owner}/{repo}/pulls/{pull_number}/merge", json=payload)
    except Exception as exc:  # noqa: BLE001
        logger.error("github_merge_pull_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


# ──────────────────────────────────────────────────────────────────────── #
# Search (code, commits, users)                                            #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def github_search_code(query: str, per_page: int = 10) -> dict:
    """Search code across GitHub (requires proper auth scope)."""
    try:
        data = await _request("GET", "/search/code", params={"q": query, "per_page": per_page})
        return {"status": "ok", "total_count": data.get("total_count", 0), "items": data.get("items", [])}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_search_code_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_search_commits(query: str, per_page: int = 10) -> dict:
    """Search commits by message."""
    try:
        data = await _request("GET", "/search/commits", params={"q": query, "per_page": per_page})
        return {"status": "ok", "total_count": data.get("total_count", 0), "items": data.get("items", [])}
    except Exception as exc:  # noqa: BLE001
        logger.error("github_search_commits_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def github_get_user(username: str) -> dict:
    """Get a GitHub user profile."""
    try:
        return await _request("GET", f"/users/{username}")
    except Exception as exc:  # noqa: BLE001
        logger.error("github_get_user_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


if __name__ == "__main__":
    from shared.server_runner import run

    run(mcp)