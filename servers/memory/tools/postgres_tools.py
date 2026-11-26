"""MCP tools for read-only PostgreSQL access and MemForge LTM."""
from __future__ import annotations

import asyncio
from datetime import date, datetime
from decimal import Decimal
import json
import logging
import math
import os
import re
import uuid
from typing import Any, Dict

import httpx
import psycopg2
from psycopg2 import sql

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import scrub_sensitive_data

logger = logging.getLogger(__name__)

_LTM_NAMESPACE = "shared_tech"
_MEMORY_TYPES = {"episodic", "semantic", "procedural"}
_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
_SECRET_RE = re.compile(
    r"(password|passwd|secret|token|credential|api.?key|private.?key|embedding)", re.I
)
# PII: cocokkan sebagai segmen utuh agar `namespace`/`tenant_id` tidak ikut tertolak.
_PII_RE = re.compile(
    r"(?:^|_)(email|phone|whatsapp|canonical_user_id|ethics|name|nik|alamat|jabatan|"
    r"birth|tanggal_lahir)(?:$|_)",
    re.I,
)


def _is_sensitive(identifier: str) -> bool:
    """True bila nama tabel/kolom mengandung kredensial atau PII."""
    return bool(_SECRET_RE.search(identifier) or _PII_RE.search(identifier))
# Tabel identitas/RBAC tidak boleh dibaca lewat db_select: gunakan tool domain.
_DENIED_TABLES = frozenset({"member_profiles"})
# Tabel ber-tenant wajib menyertakan filter kunci isolasi.
_TENANT_FILTER_REQUIRED: dict[str, str] = {
    "memories": "namespace",
    "satria_private_correspondence": "tenant_id",
    "satria_user_profiles": "tenant_id",
}
_MAX_SELECT_ROWS = 50
_MAX_SELECT_COLUMNS = 20
_MAX_RESPONSE_BYTES = 100_000
_EMBEDDING_DIMENSIONS = 384
_EMBEDDING_MODEL = "all-minilm"


def _database_dsn() -> str:
    from scripts.load_env import load_env

    load_env(verbose=False)
    if os.getenv("MCP_MEMORY_POSTGRES_ENABLED", "").lower() not in {"1", "true", "yes"}:
        raise RuntimeError("PostgreSQL MCP access is disabled; enable it in the MCP server environment.")
    dsn = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
    if not dsn:
        raise RuntimeError("POSTGRES_URL or DATABASE_URL was not found by the workspace env loader.")
    return dsn


def _connect(*, readonly: bool = True):
    conn = psycopg2.connect(_database_dsn(), connect_timeout=5, application_name="mcp-memory-server")
    conn.set_session(readonly=readonly, autocommit=False)
    return conn


def _embedding_url() -> str:
    from scripts.load_env import load_env

    load_env(verbose=False)
    return (os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")


async def _embed(text: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"{_embedding_url()}/api/embeddings",
            json={"model": _EMBEDDING_MODEL, "prompt": text[:1500]},
        )
        response.raise_for_status()
    vector = response.json().get("embedding")
    if not isinstance(vector, list) or len(vector) != _EMBEDDING_DIMENSIONS:
        raise RuntimeError(
            f"Embedding model returned an invalid vector; expected {_EMBEDDING_DIMENSIONS} dimensions."
        )
    values = [float(value) for value in vector]
    if not all(math.isfinite(value) for value in values):
        raise RuntimeError("Embedding model returned non-finite vector values.")
    return "[" + ",".join(str(value) for value in values) + "]"


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, memoryview)):
        return "[binary value omitted]"
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _public_tables(cur) -> list[str]:
    cur.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        ORDER BY table_name
        """
    )
    return [row[0] for row in cur.fetchall()]


def _table_columns(cur, table: str) -> list[tuple[str, str, str]]:
    if not isinstance(table, str) or not _IDENTIFIER_RE.fullmatch(table):
        raise ValueError("Invalid table identifier.")
    if table in _DENIED_TABLES:
        raise ValueError(f"Table '{table}' is not exposed through db_select.")
    if _is_sensitive(table):
        raise ValueError("Access to credential-bearing tables is not exposed.")
    cur.execute(
        """
        SELECT column_name, udt_name, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
        """,
        (table,),
    )
    columns = cur.fetchall()
    if not columns:
        raise ValueError(f"Public table '{table}' does not exist or is not accessible.")
    return columns


def _postgres_error(exc: Exception) -> ToolResult:
    message = scrub_sensitive_data(f"{type(exc).__name__}: {exc}")
    logger.error("PostgreSQL MCP operation failed: %s", message)
    return ToolResult.failure(message, "POSTGRES_ERROR")




def _set_memory_namespace(cur, namespace: str) -> None:
    """Set GUC transaksi untuk kebijakan RLS public.memories (S3-1)."""
    cur.execute("SELECT set_config('app.namespace', %s, true)", (namespace,))


def _ltm_search(vector: str, limit: int) -> dict:
    conn = _connect(readonly=True)
    try:
        with conn.cursor() as cur:
            _set_memory_namespace(cur, _LTM_NAMESPACE)
            cur.execute(
                """
                SELECT id::text, key, content, importance, memory_type,
                       (embedding <=> %s::vector) AS distance
                FROM public.memories
                WHERE namespace = %s AND embedding IS NOT NULL
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (vector, _LTM_NAMESPACE, vector, limit),
            )
            rows = cur.fetchall()
            names = [item[0] for item in cur.description]
        result = [{name: _json_value(value) for name, value in zip(names, row)} for row in rows]
        return {"namespace": _LTM_NAMESPACE, "strategy": "pgvector", "count": len(result), "memories": result}
    finally:
        conn.rollback()
        conn.close()


def _ltm_stats() -> dict:
    conn = _connect(readonly=True)
    try:
        with conn.cursor() as cur:
            _set_memory_namespace(cur, _LTM_NAMESPACE)
            cur.execute(
                """
                SELECT COUNT(*), AVG(importance), MAX(updated_at)
                FROM public.memories
                WHERE namespace = %s
                """,
                (_LTM_NAMESPACE,),
            )
            total, average, updated = cur.fetchone()
            cur.execute(
                """
                SELECT COALESCE(memory_type, 'episodic'), COUNT(*)
                FROM public.memories
                WHERE namespace = %s
                GROUP BY memory_type
                ORDER BY memory_type
                """,
                (_LTM_NAMESPACE,),
            )
            by_type = {kind: count for kind, count in cur.fetchall()}
        return {
            "namespace": _LTM_NAMESPACE,
            "total_memories": total,
            "average_importance": float(average) if average is not None else None,
            "last_updated": updated.isoformat() if updated else None,
            "by_type": by_type,
        }
    finally:
        conn.rollback()
        conn.close()


def _ltm_save(content: str, vector: str, importance: float, memory_type: str) -> dict:
    key = f"copilot_{uuid.uuid4().hex}"
    metadata = json.dumps(
        {"source": "copilot-mcp", "embedding_model": _EMBEDDING_MODEL},
        ensure_ascii=False,
    )
    conn = _connect(readonly=False)
    try:
        with conn:
            with conn.cursor() as cur:
                _set_memory_namespace(cur, _LTM_NAMESPACE)
                cur.execute(
                    """
                    INSERT INTO public.memories
                        (namespace, key, content, metadata, embedding, importance, memory_type, agent_id, updated_at)
                    VALUES (%s, %s, %s, %s::jsonb, %s::vector, %s, %s, %s, NOW())
                    RETURNING id::text
                    """,
                    (
                        _LTM_NAMESPACE,
                        key,
                        content,
                        metadata,
                        vector,
                        importance,
                        memory_type,
                        "copilot",
                    ),
                )
                memory_id = cur.fetchone()[0]
        return {"status": "stored", "memory_id": memory_id, "namespace": _LTM_NAMESPACE, "key": key}
    finally:
        conn.close()


def _list_tables() -> dict:
    conn = _connect(readonly=True)
    try:
        with conn.cursor() as cur:
            tables = _public_tables(cur)
        return {"schema": "public", "count": len(tables), "tables": tables}
    finally:
        conn.rollback()
        conn.close()


def _describe_table(table: str) -> dict:
    conn = _connect(readonly=True)
    try:
        with conn.cursor() as cur:
            columns = _table_columns(cur, table)
        return {
            "schema": "public",
            "table": table,
            "columns": [
                {"name": name, "type": data_type, "nullable": nullable == "YES"}
                for name, data_type, nullable in columns
            ],
        }
    finally:
        conn.rollback()
        conn.close()


def _select_rows(table: str, columns: list[str], filters: dict, limit: int) -> dict:
    conn = _connect(readonly=True)
    try:
        with conn.cursor() as cur:
            available = {name for name, _, _ in _table_columns(cur, table)}
            required_filter = _TENANT_FILTER_REQUIRED.get(table)
            if required_filter:
                if not isinstance(filters, dict) or required_filter not in filters:
                    raise ValueError(
                        f"Table '{table}' requires an explicit '{required_filter}' filter."
                    )
                if table == "memories":
                    requested = str(filters['namespace'])
                    allowed_raw = os.getenv(
                        "MEMORY_DB_SELECT_NAMESPACES", "shared_tech"
                    )
                    allowed = {item.strip() for item in allowed_raw.split(",") if item.strip()}
                    if requested not in allowed:
                        raise ValueError(
                            f"Namespace '{requested}' tidak diizinkan untuk db_select "
                            f"(allowlist: {sorted(allowed)})."
                        )
                    _set_memory_namespace(cur, requested)
                elif required_filter == "tenant_id":
                    cur.execute(
                        "SELECT set_config('app.tenant_id', %s, true)",
                        (str(filters["tenant_id"]),),
                    )
            if not isinstance(columns, list) or not columns or len(columns) > _MAX_SELECT_COLUMNS:
                raise ValueError(f"Specify between 1 and {_MAX_SELECT_COLUMNS} columns.")
            if any(not isinstance(column, str) or column == "*" for column in columns):
                raise ValueError("Wildcard or invalid columns are not allowed; specify column names.")
            if len(set(columns)) != len(columns):
                raise ValueError("Duplicate column names are not allowed.")
            invalid = [column for column in columns if column not in available or _is_sensitive(column)]
            if invalid:
                raise ValueError(f"Unknown or restricted column(s): {', '.join(invalid)}")
            if not isinstance(filters, dict) or len(filters) > _MAX_SELECT_COLUMNS:
                raise ValueError(f"Filters must be an object with at most {_MAX_SELECT_COLUMNS} entries.")
            if any(
                not isinstance(column, str)
                or column not in available
                or _is_sensitive(column)
                or isinstance(value, (dict, list, tuple))
                for column, value in filters.items()
            ):
                raise ValueError("Filters must use accessible column names and scalar values.")
            if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= _MAX_SELECT_ROWS:
                raise ValueError(f"limit must be an integer from 1 to {_MAX_SELECT_ROWS}.")

            selected = sql.SQL(", ").join(sql.Identifier(column) for column in columns)
            clauses = []
            params = []
            for column, value in filters.items():
                if value is None:
                    clauses.append(sql.SQL("{} IS NULL").format(sql.Identifier(column)))
                else:
                    clauses.append(sql.SQL("{} = %s").format(sql.Identifier(column)))
                    params.append(value)
            statement = sql.SQL("SELECT {} FROM {}").format(
                selected, sql.Identifier("public", table)
            )
            if clauses:
                statement += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(clauses)
            statement += sql.SQL(" LIMIT %s")
            params.append(limit)
            cur.execute(statement, params)
            names = [item[0] for item in cur.description]
            rows = [
                {name: _json_value(value) for name, value in zip(names, row)}
                for row in cur.fetchall()
            ]
        result = {"table": table, "count": len(rows), "limit": limit, "rows": rows}
        if len(json.dumps(result, ensure_ascii=False).encode("utf-8")) > _MAX_RESPONSE_BYTES:
            raise ValueError(
                "Result exceeds 100 KB; reduce the limit or select fewer/narrower columns."
            )
        return result
    finally:
        conn.rollback()
        conn.close()


class _PostgresTool(BaseTool):
    async def _read(self, function, *args) -> ToolResult:
        try:
            return ToolResult.success(await asyncio.to_thread(function, *args))
        except Exception as exc:
            return _postgres_error(exc)


@register_tool
class LtmSearchTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ltm_search",
            description="Search PostgreSQL pgvector LTM in the coding-agent namespace shared_tech.",
            parameters=[
                ToolParameter("query", "string", "Natural-language search query", required=True),
                ToolParameter("limit", "integer", "Maximum results (1-10)", required=False, default=5),
            ],
            returns="Namespace-scoped LTM matches ranked by pgvector distance.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = payload.get("query")
        limit = payload.get("limit", 5)
        if not isinstance(query, str) or not query.strip():
            return ToolResult.failure("query must be a non-empty string.", "INVALID_QUERY")
        if len(query) > 2000:
            return ToolResult.failure("query exceeds 2000 characters.", "INVALID_QUERY")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10:
            return ToolResult.failure("limit must be an integer from 1 to 10.", "INVALID_LIMIT")
        try:
            vector = await _embed(query)
        except Exception as exc:
            return _postgres_error(exc)
        return await self._read(_ltm_search, vector, limit)


@register_tool
class LtmStatsTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ltm_stats",
            description="Read PostgreSQL MemForge LTM statistics for shared_tech only.",
            parameters=[],
            returns="Memory count, average importance, last update and counts by memory type.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return await self._read(_ltm_stats)


@register_tool
class LtmSaveTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ltm_save",
            description="Insert a new memory into PostgreSQL pgvector LTM namespace shared_tech. Does not update or delete existing memories.",
            parameters=[
                ToolParameter("content", "string", "Concise memory content (1-2000 characters)", required=True),
                ToolParameter("importance", "number", "Importance from 0.0 to 1.0", required=False, default=0.5),
                ToolParameter("memory_type", "string", "episodic, semantic or procedural", required=False, default="semantic"),
            ],
            returns="Inserted memory ID and namespace.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        content = payload.get("content")
        importance = payload.get("importance", 0.5)
        memory_type = payload.get("memory_type", "semantic")
        if not isinstance(content, str) or not content.strip() or len(content) > 2000:
            return ToolResult.failure("content must contain 1-2000 characters.", "INVALID_CONTENT")
        if isinstance(importance, bool) or not isinstance(importance, (int, float)) or not 0 <= importance <= 1:
            return ToolResult.failure("importance must be a number from 0.0 to 1.0.", "INVALID_IMPORTANCE")
        if memory_type not in _MEMORY_TYPES:
            return ToolResult.failure("memory_type must be episodic, semantic or procedural.", "INVALID_MEMORY_TYPE")
        try:
            vector = await _embed(content)
        except Exception as exc:
            return _postgres_error(exc)
        try:
            result = await asyncio.to_thread(
                _ltm_save, content.strip(), vector, float(importance), memory_type
            )
            return ToolResult.success(result)
        except Exception as exc:
            return _postgres_error(exc)


@register_tool
class DbListTablesTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="db_list_tables",
            description="List accessible base tables in PostgreSQL public schema.",
            parameters=[],
            returns="Names of accessible public tables.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return await self._read(_list_tables)


@register_tool
class DbDescribeTableTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="db_describe_table",
            description="Describe columns of one public PostgreSQL table; inspect before reading rows.",
            parameters=[
                ToolParameter("table", "string", "Public table name", required=True),
            ],
            returns="Column names, PostgreSQL types and nullability.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        table = payload.get("table")
        if not isinstance(table, str):
            return ToolResult.failure("table must be a string.", "INVALID_TABLE")
        return await self._read(_describe_table, table)


@register_tool
class DbSelectTool(_PostgresTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="db_select",
            description="Read selected columns from a public PostgreSQL table using equality filters only; read-only, max 50 rows.",
            parameters=[
                ToolParameter("table", "string", "Public table name", required=True),
                ToolParameter("columns", "array", "Explicit column names; wildcard is not allowed", required=True),
                ToolParameter("filters", "object", "Optional equality filters as a JSON object", required=False, default={}),
                ToolParameter("limit", "integer", "Maximum rows (1-50)", required=False, default=20),
            ],
            returns="Selected rows from a read-only PostgreSQL transaction.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        table = payload.get("table")
        columns = payload.get("columns")
        filters = payload.get("filters", {})
        limit = payload.get("limit", 20)
        if not isinstance(table, str) or not isinstance(columns, list):
            return ToolResult.failure("table and columns are required.", "INVALID_QUERY")
        if any(not isinstance(column, str) or column == "*" for column in columns):
            return ToolResult.failure("Specify column names; wildcard is not allowed.", "INVALID_COLUMNS")
        if not isinstance(filters, dict):
            return ToolResult.failure("filters must be a JSON object.", "INVALID_FILTERS")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= _MAX_SELECT_ROWS:
            return ToolResult.failure(f"limit must be an integer from 1 to {_MAX_SELECT_ROWS}.", "INVALID_LIMIT")
        return await self._read(_select_rows, table, columns, filters, limit)
