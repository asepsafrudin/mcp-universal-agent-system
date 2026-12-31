"""CLI & runner query database terparameter (Zero Raw-SQL, read-only, --json)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_KNOWLEDGE_DB = str(_REPO_ROOT / "storage/admin_data/knowledge_v2.db")

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(select|insert|update|delete|drop|alter|truncate|union|pragma|attach)\b|;|--",
    re.IGNORECASE,
)


class StructuredQueryFilter(BaseModel):
    """Filter ter-whitelist untuk query terparameter."""

    model_config = ConfigDict(extra="forbid")

    project: str | None = Field(default=None, max_length=120)
    status: str | None = Field(default=None, max_length=40)
    arah: Literal["masuk", "keluar"] | None = None
    tanggal_dari: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    tanggal_sampai: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("project", "status")
    @classmethod
    def _reject_sql_tokens(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        if _FORBIDDEN_SQL_RE.search(cleaned):
            raise ValueError("Filter mengandung kata kunci atau karakter SQL terlarang.")
        return cleaned


class StructuredQueryInput(BaseModel):
    """Kontrak input ketat untuk query terstruktur (tanpa raw SQL)."""

    model_config = ConfigDict(extra="forbid")

    domain: Literal[
        "knowledge",
        "korespondensi_privat",
        "produk_hukum",
        "struktur_tim",
        "peraturan_scraped",
    ] = "knowledge"
    agregasi: Literal["daftar", "hitung_per_kategori", "ringkasan_periode"] = "daftar"
    kata_kunci: str = Field(default="", max_length=200)
    filter: StructuredQueryFilter = Field(default_factory=StructuredQueryFilter)
    limit: int = Field(default=8, ge=1, le=20)
    offset: int = Field(default=0, ge=0, le=5000)


def _rerank_rows_if_enabled(
    query: str,
    rows: list[dict[str, Any]],
    limit: int,
) -> tuple[list[dict[str, Any]], bool]:
    if not query.strip() or len(rows) <= 1:
        return rows[:limit], False
    try:
        if str(_REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(_REPO_ROOT))
        from shared.embedding_client import SIDECAR_ENABLED, rerank_documents

        if not SIDECAR_ENABLED:
            return rows[:limit], False
        docs = [str(r.get("snippet") or r.get("perihal") or "")[:1500] for r in rows]
        ranked = rerank_documents(query, docs, top_n=limit, fallback_on_error=True)
        if not ranked or all(float(x.get("relevance_score", 0.0)) == 0.0 for x in ranked):
            return rows[:limit], False
        reordered: list[dict[str, Any]] = []
        for entry in ranked:
            idx = entry.get("index")
            if isinstance(idx, int) and 0 <= idx < len(rows):
                item = dict(rows[idx])
                item["rerank_score"] = round(float(entry.get("relevance_score", 0.0)), 6)
                reordered.append(item)
        return (reordered[:limit], True) if reordered else (rows[:limit], False)
    except Exception:  # noqa: BLE001
        return rows[:limit], False


def query_knowledge_readonly(
    req: StructuredQueryInput,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Jalankan template query read-only ke SQLite knowledge_v2.db."""
    resolved_path = Path(
        db_path or os.getenv("KNOWLEDGE_DB_PATH") or _DEFAULT_KNOWLEDGE_DB
    ).resolve()
    if not resolved_path.is_file():
        return {
            "ok": True,
            "domain": "knowledge",
            "agregasi": req.agregasi,
            "read_only": True,
            "total": 0,
            "rows": [],
            "note": "Database knowledge belum tersedia.",
        }

    clauses: list[str] = []
    params: list[Any] = []
    if req.filter.project:
        clauses.append("project = ?")
        params.append(req.filter.project)
    if req.filter.tanggal_dari:
        clauses.append("substr(created_at, 1, 10) >= ?")
        params.append(req.filter.tanggal_dari)
    if req.filter.tanggal_sampai:
        clauses.append("substr(created_at, 1, 10) <= ?")
        params.append(req.filter.tanggal_sampai)
    terms = [t for t in req.kata_kunci.strip().split() if len(t) >= 2]
    for term in terms[:6]:
        clauses.append("(content LIKE ? OR file_path LIKE ?)")
        like = f"%{term}%"
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = sqlite3.connect(f"file:{resolved_path}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        if req.agregasi == "hitung_per_kategori":
            sql = (
                "SELECT project AS kategori, COUNT(*) AS jumlah_chunk, "
                "COUNT(DISTINCT file_path) AS jumlah_berkas "
                f"FROM knowledge_chunks {where_sql} "
                "GROUP BY project ORDER BY jumlah_chunk DESC LIMIT ?"
            )
            rows = [dict(r) for r in conn.execute(sql, (*params, req.limit)).fetchall()]
            return {
                "ok": True,
                "domain": "knowledge",
                "agregasi": req.agregasi,
                "read_only": True,
                "total": len(rows),
                "rows": rows,
            }

        if req.agregasi == "ringkasan_periode":
            sql = (
                "SELECT substr(created_at, 1, 10) AS tanggal, COUNT(*) AS jumlah_chunk, "
                "COUNT(DISTINCT project) AS jumlah_proyek "
                f"FROM knowledge_chunks {where_sql} "
                "GROUP BY tanggal ORDER BY tanggal DESC LIMIT ?"
            )
            rows = [dict(r) for r in conn.execute(sql, (*params, req.limit)).fetchall()]
            return {
                "ok": True,
                "domain": "knowledge",
                "agregasi": req.agregasi,
                "read_only": True,
                "total": len(rows),
                "rows": rows,
            }

        fetch_limit = min(req.limit * 3, 60) if req.kata_kunci.strip() else req.limit
        sql = (
            "SELECT project, file_path, chunk_index, "
            "substr(content, 1, 450) AS snippet, char_count, created_at "
            f"FROM knowledge_chunks {where_sql} "
            "ORDER BY id DESC LIMIT ?"
        )
        raw_rows = [dict(r) for r in conn.execute(sql, (*params, fetch_limit)).fetchall()]
    finally:
        conn.close()

    rows, reranked = _rerank_rows_if_enabled(req.kata_kunci, raw_rows, req.limit)
    return {
        "ok": True,
        "domain": "knowledge",
        "agregasi": "daftar",
        "read_only": True,
        "reranked": reranked,
        "total": len(rows),
        "rows": rows,
    }


def query_correspondence_readonly(
    req: StructuredQueryInput,
    tenant_id: str,
    user_id: str,
    *,
    pg_dsn: str = "",
    in_memory_store: Any | None = None,
) -> dict[str, Any]:
    """Jalankan template query read-only terisolasi per (tenant_id, user_id)."""
    if pg_dsn:
        import psycopg

        clauses = ["tenant_id = %s", "user_id = %s"]
        params: list[Any] = [tenant_id, user_id]
        if req.filter.status:
            clauses.append("status = %s")
            params.append(req.filter.status)
        if req.filter.arah:
            clauses.append("arah = %s")
            params.append(req.filter.arah)
        if req.filter.tanggal_dari:
            clauses.append("updated_at::date >= %s::date")
            params.append(req.filter.tanggal_dari)
        if req.filter.tanggal_sampai:
            clauses.append("updated_at::date <= %s::date")
            params.append(req.filter.tanggal_sampai)
        kw = req.kata_kunci.strip()
        if kw:
            clauses.append(
                "(nomor_surat ILIKE %s OR perihal ILIKE %s "
                "OR pihak_terkait ILIKE %s OR catatan_progres ILIKE %s)"
            )
            like = f"%{kw}%"
            params.extend([like, like, like, like])

        where_sql = " AND ".join(clauses)
        with psycopg.connect(pg_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL statement_timeout = '5000ms'")
                if req.agregasi == "hitung_per_kategori":
                    cur.execute(
                        "SELECT status AS kategori, COUNT(*) AS jumlah "
                        f"FROM satria_private_correspondence WHERE {where_sql} "
                        "GROUP BY status ORDER BY jumlah DESC LIMIT %s",
                        (*params, req.limit),
                    )
                    cols = [d.name for d in cur.description]
                    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
                elif req.agregasi == "ringkasan_periode":
                    cur.execute(
                        "SELECT updated_at::date::text AS tanggal, COUNT(*) AS jumlah "
                        f"FROM satria_private_correspondence WHERE {where_sql} "
                        "GROUP BY tanggal ORDER BY tanggal DESC LIMIT %s",
                        (*params, req.limit),
                    )
                    cols = [d.name for d in cur.description]
                    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
                else:
                    cur.execute(
                        "SELECT record_id, nomor_surat, perihal, pihak_terkait, arah, "
                        "status, substr(catatan_progres, 1, 240) AS catatan_progres, "
                        "updated_at::text AS updated_at "
                        f"FROM satria_private_correspondence WHERE {where_sql} "
                        "ORDER BY updated_at DESC LIMIT %s",
                        (*params, req.limit),
                    )
                    cols = [d.name for d in cur.description]
                    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        return {
            "ok": True,
            "domain": "korespondensi_privat",
            "agregasi": req.agregasi,
            "read_only": True,
            "total": len(rows),
            "rows": rows,
        }

    records = (
        in_memory_store.search(tenant_id, user_id, query=req.kata_kunci)
        if in_memory_store is not None
        else []
    )
    filtered = []
    for rec in records:
        if req.filter.status and rec.status.value != req.filter.status:
            continue
        if req.filter.arah and rec.arah.value != req.filter.arah:
            continue
        date_part = str(rec.updated_at)[:10]
        if req.filter.tanggal_dari and date_part < req.filter.tanggal_dari:
            continue
        if req.filter.tanggal_sampai and date_part > req.filter.tanggal_sampai:
            continue
        filtered.append(rec)

    if req.agregasi == "hitung_per_kategori":
        counts = Counter(r.status.value for r in filtered)
        rows = [
            {"kategori": k, "jumlah": v}
            for k, v in counts.most_common(req.limit)
        ]
    elif req.agregasi == "ringkasan_periode":
        counts = Counter(str(r.updated_at)[:10] for r in filtered)
        rows = [
            {"tanggal": k, "jumlah": v}
            for k, v in sorted(counts.items(), reverse=True)[: req.limit]
        ]
    else:
        rows = [r.model_dump() for r in filtered[: req.limit]]

    return {
        "ok": True,
        "domain": "korespondensi_privat",
        "agregasi": req.agregasi,
        "read_only": True,
        "total": len(rows),
        "rows": rows,
    }


_DEFAULT_ALLOWED_LOCAL_DBS: dict[str, str] = {
    "knowledge_v2": "storage/admin_data/knowledge_v2.db",
    "policy_inventory_master": "storage/admin_data/policy_inventory_master.db",
    "surat_menteri": "storage/admin_data/surat_menteri.db",
    "srikandi_korespondensi": "storage/admin_data/srikandi_korespondensi.db",
}
_DEFAULT_BLOCKED_COLUMNS: frozenset[str] = frozenset(
    {"embedding", "password", "password_hash", "token", "cookie", "secret", "nip"}
)
_SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


class LocalDbFilter(BaseModel):
    """Filter terstruktur untuk query SQLite lokal tanpa raw SQL."""

    model_config = ConfigDict(extra="forbid")

    col: str = Field(min_length=1, max_length=64)
    op: Literal["=", "!=", ">", "<", ">=", "<=", "LIKE", "IN", "IS_NULL", "IS_NOT_NULL"] = "="
    val: Any = None


class LocalDbQueryInput(BaseModel):
    """Kontrak input query terstruktur pada database SQLite lokal (read-only)."""

    model_config = ConfigDict(extra="forbid")

    db_alias: str = Field(min_length=1, max_length=64)
    table: str = Field(min_length=1, max_length=64)
    columns: list[str] = Field(default_factory=list, max_length=25)
    filters: list[LocalDbFilter] = Field(default_factory=list, max_length=10)
    order_by: str | None = Field(default=None, max_length=64)
    order_dir: Literal["ASC", "DESC"] = "DESC"
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)


class LocalDbAggregateInput(BaseModel):
    """Kontrak input agregasi COUNT/GROUP BY pada database SQLite lokal (read-only)."""

    model_config = ConfigDict(extra="forbid")

    db_alias: str = Field(min_length=1, max_length=64)
    table: str = Field(min_length=1, max_length=64)
    agg_func: Literal["COUNT", "COUNT_DISTINCT"] = "COUNT"
    agg_column: str | None = Field(default=None, max_length=64)
    group_by: str | None = Field(default=None, max_length=64)
    filters: list[LocalDbFilter] = Field(default_factory=list, max_length=10)
    limit: int = Field(default=20, ge=1, le=100)


def _resolve_allowed_db(
    db_alias: str,
    allowed_dbs: dict[str, str] | None = None,
) -> Path:
    registry = allowed_dbs or _DEFAULT_ALLOWED_LOCAL_DBS
    rel_or_abs = registry.get(db_alias)
    if not rel_or_abs:
        raise ValueError(f"Database '{db_alias}' tidak terdaftar di whitelist read-only.")
    p = Path(rel_or_abs)
    resolved = (p if p.is_absolute() else (_REPO_ROOT / p)).resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Berkas database tidak ditemukan: {resolved}")
    return resolved


def _open_sqlite_ro(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def _get_table_columns(
    conn: sqlite3.Connection,
    table: str,
    blocked_columns: frozenset[str],
) -> list[dict[str, Any]]:
    if not _SAFE_IDENT_RE.match(table):
        raise ValueError(f"Nama tabel tidak valid: {table}")
    existing = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }
    if table not in existing:
        raise ValueError(f"Tabel '{table}' tidak ditemukan.")
    cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [
        {"name": str(c[1]), "type": str(c[2] or ""), "pk": bool(c[5])}
        for c in cols
        if str(c[1]).lower() not in blocked_columns
    ]


def _validate_column(
    col: str,
    allowed_col_names: set[str],
    blocked_columns: frozenset[str],
) -> str:
    if not _SAFE_IDENT_RE.match(col):
        raise ValueError(f"Nama kolom tidak valid: {col}")
    if col.lower() in blocked_columns:
        raise ValueError(f"Kolom '{col}' diblokir karena kebijakan keamanan/PII.")
    if col not in allowed_col_names:
        raise ValueError(f"Kolom '{col}' tidak ada di tabel target.")
    return col


def _build_where_clause(
    filters: list[LocalDbFilter],
    allowed_col_names: set[str],
    blocked_columns: frozenset[str],
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    for f in filters:
        col = _validate_column(f.col, allowed_col_names, blocked_columns)
        if f.op == "IS_NULL":
            clauses.append(f'"{col}" IS NULL')
        elif f.op == "IS_NOT_NULL":
            clauses.append(f'"{col}" IS NOT NULL')
        elif f.op == "IN":
            if not isinstance(f.val, list) or not f.val or len(f.val) > 50:
                raise ValueError(f"Filter IN untuk '{col}' wajib berupa list 1..50 elemen.")
            placeholders = ", ".join("?" for _ in f.val)
            clauses.append(f'"{col}" IN ({placeholders})')
            params.extend(f.val)
        else:
            clauses.append(f'"{col}" {f.op} ?')
            params.append(f.val)
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


def inspect_local_db_schema(
    db_alias: str,
    table: str | None = None,
    *,
    allowed_dbs: dict[str, str] | None = None,
    blocked_columns: frozenset[str] = _DEFAULT_BLOCKED_COLUMNS,
) -> dict[str, Any]:
    """Inspeksi daftar tabel dan kolom non-sensitif pada database SQLite lokal."""
    db_path = _resolve_allowed_db(db_alias, allowed_dbs)
    conn = _open_sqlite_ro(db_path)
    try:
        all_tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '%vec%'"
            ).fetchall()
        ]
        target_tables = [table] if table else all_tables
        schema: dict[str, list[dict[str, Any]]] = {}
        for t in target_tables:
            schema[t] = _get_table_columns(conn, t, blocked_columns)
        return {
            "ok": True,
            "db_alias": db_alias,
            "read_only": True,
            "tables": list(schema.keys()),
            "schema": schema,
        }
    finally:
        conn.close()


def query_local_db_structured(
    req: LocalDbQueryInput,
    *,
    allowed_dbs: dict[str, str] | None = None,
    blocked_columns: frozenset[str] = _DEFAULT_BLOCKED_COLUMNS,
) -> dict[str, Any]:
    """Jalankan query terparameter (Zero Raw-SQL) pada database SQLite lokal."""
    db_path = _resolve_allowed_db(req.db_alias, allowed_dbs)
    conn = _open_sqlite_ro(db_path)
    try:
        col_meta = _get_table_columns(conn, req.table, blocked_columns)
        allowed_col_names = {c["name"] for c in col_meta}
        select_cols = (
            [_validate_column(c, allowed_col_names, blocked_columns) for c in req.columns]
            if req.columns
            else [c["name"] for c in col_meta]
        )
        if not select_cols:
            raise ValueError("Tidak ada kolom yang diizinkan untuk dipilih.")
        cols_sql = ", ".join(f'"{c}"' for c in select_cols)
        where_sql, params = _build_where_clause(req.filters, allowed_col_names, blocked_columns)
        order_sql = ""
        if req.order_by:
            ocol = _validate_column(req.order_by, allowed_col_names, blocked_columns)
            order_sql = f'ORDER BY "{ocol}" {req.order_dir}'

        sql = f'SELECT {cols_sql} FROM "{req.table}" {where_sql} {order_sql} LIMIT ? OFFSET ?'
        rows = [dict(r) for r in conn.execute(sql, (*params, req.limit, req.offset)).fetchall()]
        return {
            "ok": True,
            "db_alias": req.db_alias,
            "table": req.table,
            "read_only": True,
            "offset": req.offset,
            "total": len(rows),
            "rows": rows,
        }
    finally:
        conn.close()


def aggregate_local_db(
    req: LocalDbAggregateInput,
    *,
    allowed_dbs: dict[str, str] | None = None,
    blocked_columns: frozenset[str] = _DEFAULT_BLOCKED_COLUMNS,
) -> dict[str, Any]:
    """Jalankan agregasi COUNT / GROUP BY terparameter pada database SQLite lokal."""
    db_path = _resolve_allowed_db(req.db_alias, allowed_dbs)
    conn = _open_sqlite_ro(db_path)
    try:
        col_meta = _get_table_columns(conn, req.table, blocked_columns)
        allowed_col_names = {c["name"] for c in col_meta}
        if req.agg_func == "COUNT_DISTINCT":
            if not req.agg_column:
                raise ValueError("agg_column wajib diisi untuk COUNT_DISTINCT.")
            acol = _validate_column(req.agg_column, allowed_col_names, blocked_columns)
            agg_expr = f'COUNT(DISTINCT "{acol}") AS jumlah'
        else:
            agg_expr = "COUNT(*) AS jumlah"

        where_sql, params = _build_where_clause(req.filters, allowed_col_names, blocked_columns)
        if req.group_by:
            gcol = _validate_column(req.group_by, allowed_col_names, blocked_columns)
            sql = (
                f'SELECT "{gcol}" AS grup, {agg_expr} FROM "{req.table}" '
                f'{where_sql} GROUP BY "{gcol}" ORDER BY jumlah DESC LIMIT ?'
            )
        else:
            sql = f'SELECT {agg_expr} FROM "{req.table}" {where_sql} LIMIT ?'
        rows = [dict(r) for r in conn.execute(sql, (*params, req.limit)).fetchall()]
        return {
            "ok": True,
            "db_alias": req.db_alias,
            "table": req.table,
            "read_only": True,
            "total": len(rows),
            "rows": rows,
        }
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CLI query terparameter read-only (--json).")
    parser.add_argument(
        "--domain",
        choices=[
            "knowledge",
            "korespondensi_privat",
            "produk_hukum",
            "struktur_tim",
            "peraturan_scraped",
        ],
        default="knowledge",
    )
    parser.add_argument("--agregasi", choices=["daftar", "hitung_per_kategori", "ringkasan_periode"], default="daftar")
    parser.add_argument("--kata-kunci", default="")
    parser.add_argument("--project", default=None)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--json", action="store_true", dest="as_json", default=True)
    args = parser.parse_args(argv)

    req = StructuredQueryInput(
        domain=args.domain,
        agregasi=args.agregasi,
        kata_kunci=args.kata_kunci,
        filter=StructuredQueryFilter(project=args.project),
        limit=args.limit,
    )
    if req.domain == "knowledge":
        out = query_knowledge_readonly(req)
    elif req.domain == "produk_hukum":
        from produk_hukum_index import query_produk_hukum

        out = query_produk_hukum(req)
    elif req.domain == "struktur_tim":
        from struktur_tim_index import query_struktur_tim

        out = query_struktur_tim(req)
    elif req.domain == "peraturan_scraped":
        from peraturan_scraped_index import query_peraturan_scraped

        out = query_peraturan_scraped(req)
    else:
        out = {"ok": False, "error": "korespondensi_privat memerlukan konteks tenant_id/user_id dari satria-mcp."}
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
