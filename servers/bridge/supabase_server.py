"""MCP bridge server for Supabase integration.

Full read/write Supabase tools via PostgREST (CRUD) and Management API (DDL).

Environment variables required:
  SUPABASE_URL - Project URL (e.g. https://xyz.supabase.co)
  SUPABASE_KEY - Service role key (for PostgREST)
  SUPABASE_TOKEN - Personal access token (for Management API / DDL)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import os
import httpx
from fastmcp import FastMCP

from shared.logging import configure_logging, get_logger

configure_logging()
logger = get_logger("mcp.bridge.supabase")

mcp = FastMCP(
    name="mcp-supabase-bridge",
    instructions="Supabase bridge server. Configure SUPABASE_URL, SUPABASE_KEY, SUPABASE_TOKEN in environment or .env.",
)

MGMT_API = "https://api.supabase.com"


def _get_url() -> str | None:
    return os.getenv("SUPABASE_URL") or os.getenv("SB_URL")


def _get_key() -> str | None:
    return os.getenv("SUPABASE_KEY") or os.getenv("SB_KEY")


def _get_token() -> str | None:
    return os.getenv("SUPABASE_TOKEN") or os.getenv("SB_TOKEN")


def _project_ref() -> str | None:
    url = _get_url()
    if not url:
        return None
    # Extract project ref from URL: https://<ref>.supabase.co
    host = url.replace("https://", "").replace("http://", "").split("/")[0]
    return host.split(".")[0]


def _rest_headers() -> dict:
    key = _get_key()
    if not key:
        raise RuntimeError("SUPABASE_KEY / SB_KEY not configured")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def _mgmt_headers() -> dict:
    token = _get_token()
    if not token:
        raise RuntimeError("SUPABASE_TOKEN / SB_TOKEN not configured")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


async def _rest_request(method: str, path: str, params: dict | None = None, json: dict | None = None) -> dict:
    url = f"{_get_url()}{path}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.request(method, url, headers=_rest_headers(), params=params, json=json)
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase REST {response.status_code}: {response.text}")
        if response.status_code == 204:
            return {}
        return response.json()


async def _mgmt_request(method: str, path: str, json: dict | None = None) -> dict:
    url = f"{MGMT_API}{path}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.request(method, url, headers=_mgmt_headers(), json=json)
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase Management {response.status_code}: {response.text}")
        if response.status_code == 204:
            return {}
        return response.json()


# ──────────────────────────────────────────────────────────────────────── #
# PostgREST: CRUD operations                                                #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def supabase_select(table: str, columns: str = "*", query: str = "", limit: int = 100) -> dict:
    """Read rows from a table via PostgREST. 'query' is the PostgREST filter (e.g. 'id=eq.1&status=eq.active')."""
    try:
        params: dict = {"select": columns, "limit": limit}
        # Parse simple query string filter
        if query:
            for pair in query.split("&"):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    params[k] = v
        data = await _rest_request("GET", f"/rest/v1/{table}", params=params)
        return {"status": "ok", "rows": data if isinstance(data, list) else [data]}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_select_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_insert(table: str, row: dict) -> dict:
    """Insert a single row into a table."""
    try:
        result = await _rest_request("POST", f"/rest/v1/{table}", json=row)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_insert_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_insert_many(table: str, rows: list[dict]) -> dict:
    """Insert multiple rows into a table."""
    try:
        result = await _rest_request("POST", f"/rest/v1/{table}", json=rows)
        return {"status": "ok", "count": len(result) if isinstance(result, list) else 1, "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_insert_many_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_update(table: str, query: str, updates: dict) -> dict:
    """Update rows matching PostgREST filter. Example query: 'id=eq.5'."""
    try:
        params: dict = {}
        for pair in query.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                params[k] = v
        result = await _rest_request("PATCH", f"/rest/v1/{table}", params=params, json=updates)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_update_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_delete(table: str, query: str) -> dict:
    """Delete rows matching PostgREST filter. Example query: 'id=eq.5'. Use 'id=not.is.null' with caution."""
    try:
        params: dict = {}
        for pair in query.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                params[k] = v
        result = await _rest_request("DELETE", f"/rest/v1/{table}", params=params)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_delete_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_rpc(function: str, params: dict | None = None) -> dict:
    """Call a Postgres function (RPC) via PostgREST."""
    try:
        result = await _rest_request("POST", f"/rest/v1/rpc/{function}", json=params or {})
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_rpc_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


# ──────────────────────────────────────────────────────────────────────── #
# Management API: DDL & project operations                                  #
# ──────────────────────────────────────────────────────────────────────── #

@mcp.tool()
async def supabase_list_tables() -> dict:
    """List all tables in the Supabase project (via Management API)."""
    try:
        ref = _project_ref()
        if not ref:
            return {"status": "error", "error": "SUPABASE_URL not configured"}
        data = await _mgmt_request("GET", f"/v1/projects/{ref}/database/tables")
        return {"status": "ok", "tables": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_list_tables_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_create_table(table: str, columns: list[dict]) -> dict:
    """Create a new table. 'columns' is a list of {name, type, nullable, default} dicts."""
    try:
        ref = _project_ref()
        if not ref:
            return {"status": "error", "error": "SUPABASE_URL not configured"}
        payload = {"name": table, "columns": columns}
        data = await _mgmt_request("POST", f"/v1/projects/{ref}/database/tables", json=payload)
        return {"status": "ok", "data": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_create_table_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_run_sql(query: str) -> dict:
    """Run a raw SQL query via the Supabase Management API (DDL/DML)."""
    try:
        ref = _project_ref()
        if not ref:
            return {"status": "error", "error": "SUPABASE_URL not configured"}
        data = await _mgmt_request("POST", f"/v1/projects/{ref}/database/query", json={"query": query})
        return {"status": "ok", "data": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_run_sql_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


@mcp.tool()
async def supabase_get_project() -> dict:
    """Get Supabase project details (region, status, database info)."""
    try:
        ref = _project_ref()
        if not ref:
            return {"status": "error", "error": "SUPABASE_URL not configured"}
        data = await _mgmt_request("GET", f"/v1/projects/{ref}")
        return {"status": "ok", "project": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_get_project_failed", error=str(exc))
        return {"status": "error", "error": str(exc)}


if __name__ == "__main__":
    from shared.server_runner import run

    run(mcp)
