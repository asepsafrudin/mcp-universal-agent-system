"""MCP bridge server for Supabase integration.

Full read/write Supabase tools via PostgREST (CRUD) and Management API (DDL).

Environment variables required:
  SUPABASE_URL - Project URL (e.g. https://xyz.supabase.co)
  SUPABASE_KEY - Service role key (for PostgREST)
  SUPABASE_TOKEN - Personal access token (for Management API / DDL)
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
from servers.security_primitives import (  # noqa: E402
    detect_destructive_sql,
    scrub_sensitive_data,
    valid_postgrest_filter,
)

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
            raise RuntimeError(scrub_sensitive_data(f"Supabase REST {response.status_code}: {response.text[:500]}"))
        if response.status_code == 204:
            return {}
        return response.json()


async def _mgmt_request(method: str, path: str, json: dict | None = None) -> dict:
    url = f"{MGMT_API}{path}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.request(method, url, headers=_mgmt_headers(), json=json)
        if response.status_code >= 400:
            raise RuntimeError(scrub_sensitive_data(f"Supabase Management {response.status_code}: {response.text[:500]}"))
        if response.status_code == 204:
            return {}
        return response.json()


async def _dry_run(table: str, params: dict, op: str) -> dict:
    """Langkah 1 gate Invariant #1: hitung baris terdampak tanpa mengubah data."""
    rows = await _rest_request("GET", f"/rest/v1/{table}", params={**params, "select": "*", "limit": 1000})
    n = len(rows) if isinstance(rows, list) else 1
    return {
        "status": "error",
        "error_code": "DESTRUCTIVE_OP_REQUIRES_CONFIRMATION",
        "error": f"Dry-run {op}: {n} baris terdampak (maks dihitung 1000). Tampilkan ke pengguna; ulangi dengan confirmed=True hanya setelah pengguna menyetujui.",
        "affected_rows": n,
    }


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
        logger.error("supabase_select_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_insert(table: str, row: dict) -> dict:
    """Insert a single row into a table."""
    try:
        result = await _rest_request("POST", f"/rest/v1/{table}", json=row)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_insert_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_insert_many(table: str, rows: list[dict]) -> dict:
    """Insert multiple rows into a table."""
    try:
        result = await _rest_request("POST", f"/rest/v1/{table}", json=rows)
        return {"status": "ok", "count": len(result) if isinstance(result, list) else 1, "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_insert_many_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_update(table: str, query: str, updates: dict, confirmed: bool = False) -> dict:
    """Update rows matching PostgREST filter (wajib filter sah). Dua langkah: tanpa confirmed=True hanya dry-run (jumlah baris terdampak)."""
    try:
        params, err = valid_postgrest_filter(query)
        if params is None:
            return {"status": "error", "error_code": err, "error": "Filter tidak sah/kosong; operasi ditolak (Invariant #1)."}
        if confirmed is not True:
            return await _dry_run(table, params, "update")
        result = await _rest_request("PATCH", f"/rest/v1/{table}", params=params, json=updates)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_update_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_delete(table: str, query: str, confirmed: bool = False) -> dict:
    """Delete rows matching PostgREST filter (wajib filter sah). Dua langkah: tanpa confirmed=True hanya dry-run; confirmed=True hanya setelah konfirmasi eksplisit pengguna."""
    try:
        params, err = valid_postgrest_filter(query)
        if params is None:
            return {"status": "error", "error_code": err, "error": "Filter tidak sah/kosong; operasi ditolak (Invariant #1)."}
        if confirmed is not True:
            return await _dry_run(table, params, "delete")
        result = await _rest_request("DELETE", f"/rest/v1/{table}", params=params)
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_delete_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_rpc(function: str, params: dict | None = None) -> dict:
    """Call a Postgres function (RPC) via PostgREST."""
    try:
        result = await _rest_request("POST", f"/rest/v1/rpc/{function}", json=params or {})
        return {"status": "ok", "data": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_rpc_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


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
        logger.error("supabase_list_tables_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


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
        logger.error("supabase_create_table_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


@mcp.tool()
async def supabase_run_sql(query: str, confirmed: bool = False) -> dict:
    """Run raw SQL via Management API. SQL destruktif (DROP/TRUNCATE/ALTER/DELETE/UPDATE tanpa WHERE) ditolak kecuali confirmed=True setelah konfirmasi eksplisit pengguna."""
    try:
        destructive, reason = detect_destructive_sql(query)
        if destructive and confirmed is not True:
            return {"status": "error", "error_code": "DESTRUCTIVE_OP_REQUIRES_CONFIRMATION",
                    "error": f"SQL destruktif terdeteksi ({reason}). Lakukan dry-run/impact analysis, tampilkan ke pengguna, lalu ulangi dengan confirmed=True setelah disetujui."}
        ref = _project_ref()
        if not ref:
            return {"status": "error", "error": "SUPABASE_URL not configured"}
        data = await _mgmt_request("POST", f"/v1/projects/{ref}/database/query", json={"query": query})
        return {"status": "ok", "data": data}
    except Exception as exc:  # noqa: BLE001
        logger.error("supabase_run_sql_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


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
        logger.error("supabase_get_project_failed", error=scrub_sensitive_data(str(exc)))
        return {"status": "error", "error": scrub_sensitive_data(str(exc))}


if __name__ == "__main__":
    from shared.server_runner import run

    run(mcp)
