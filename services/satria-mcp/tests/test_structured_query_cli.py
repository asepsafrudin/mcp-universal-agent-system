"""Uji unit untuk CLI query database terparameter read-only & tool satria-mcp."""

from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from pathlib import Path

import pytest

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from config import load_settings  # noqa: E402
from correspondence_store import CorrespondenceDirection, InMemoryCorrespondenceStore  # noqa: E402
from dispatcher import ToolDispatcher, ToolExecutionError  # noqa: E402
from profile_store import InMemoryProfileStore  # noqa: E402
from rbac import RoleTier, UserContext  # noqa: E402
from redis_backend import AsyncInMemoryQuotaManager, InMemoryJobQueue  # noqa: E402
from structured_query_cli import (  # noqa: E402
    StructuredQueryFilter,
    StructuredQueryInput,
    query_knowledge_readonly,
)
from structured_query_cli import main as cli_main  # noqa: E402
from upstream_bridge import UpstreamBridge  # noqa: E402


def _create_sample_knowledge_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE knowledge_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project TEXT NOT NULL,
            file_path TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            char_count INTEGER DEFAULT 0,
            created_at TEXT DEFAULT '2026-12-30 10:00:00'
        )
        """
    )
    rows = [
        ("puu-uu23", "uu23.md", 0, "Pasal 12 Urusan Pemerintahan Wajib Pelayanan Dasar", 48, "2026-12-29 10:00:00"),
        ("puu-uu23", "uu23.md", 1, "Pasal 13 Pembagian urusan konkuren Pusat dan Daerah", 52, "2026-12-29 11:00:00"),
        ("srikandi", "sop.md", 0, "Tata naskah dinas elektronik pada SRIKANDI", 44, "2026-12-30 09:00:00"),
    ]
    conn.executemany(
        "INSERT INTO knowledge_chunks (project, file_path, chunk_index, content, char_count, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def test_rejects_raw_sql_and_extra_fields() -> None:
    """Filter dengan kata kunci SQL atau field asing wajib ditolak fail-closed."""
    with pytest.raises(ValueError):
        StructuredQueryInput(
            domain="knowledge",
            filter=StructuredQueryFilter(project="puu; DROP TABLE knowledge_chunks;--"),
        )
    with pytest.raises(ValueError):
        StructuredQueryInput(domain="knowledge", raw_sql="SELECT * FROM users")  # type: ignore[call-arg]


def test_query_knowledge_readonly_all_aggregations(tmp_path: Path) -> None:
    """Template daftar, hitung_per_kategori, dan ringkasan_periode bekerja read-only."""
    db_file = tmp_path / "knowledge_v2.db"
    _create_sample_knowledge_db(db_file)

    res_count = query_knowledge_readonly(
        StructuredQueryInput(domain="knowledge", agregasi="hitung_per_kategori"),
        db_path=str(db_file),
    )
    assert res_count["read_only"] is True
    assert res_count["rows"][0]["kategori"] == "puu-uu23"
    assert res_count["rows"][0]["jumlah_chunk"] == 2

    res_period = query_knowledge_readonly(
        StructuredQueryInput(domain="knowledge", agregasi="ringkasan_periode"),
        db_path=str(db_file),
    )
    assert res_period["total"] == 2

    res_list = query_knowledge_readonly(
        StructuredQueryInput(domain="knowledge", agregasi="daftar", kata_kunci="konkuren"),
        db_path=str(db_file),
    )
    assert res_list["total"] == 1
    assert "konkuren" in res_list["rows"][0]["snippet"]


def test_dispatcher_correspondence_isolation_and_sql_guard() -> None:
    """User A hanya melihat miliknya dan payload SQLi mengembalikan HTTP 422."""
    cfg = load_settings()
    corr = InMemoryCorrespondenceStore()
    corr.create("t1", "userA", "ND-01", "Raperda Pajak", "Bappeda", CorrespondenceDirection.MASUK)
    corr.create("t1", "userB", "ND-99", "Rahasia User B", "Inspektorat", CorrespondenceDirection.KELUAR)

    disp = ToolDispatcher(
        settings=cfg,
        profile_store=InMemoryProfileStore(),
        correspondence_store=corr,
        quota_manager=AsyncInMemoryQuotaManager(),
        job_queue=InMemoryJobQueue(),
        upstream=UpstreamBridge(cfg),
    )

    ctx_a = UserContext(tenant_id="t1", user_id="userA", tier=RoleTier.FREE)
    out = asyncio.run(
        disp.execute_tool(
            ctx_a,
            "kueri_korpus_terstruktur",
            {"domain": "korespondensi_privat", "agregasi": "hitung_per_kategori"},
        )
    )
    assert out["result"]["read_only"] is True
    assert out["result"]["rows"] == [{"kategori": "baru", "jumlah": 1}]

    with pytest.raises(ToolExecutionError) as exc_info:
        asyncio.run(
            disp.execute_tool(
                ctx_a,
                "kueri_korpus_terstruktur",
                {"domain": "knowledge", "filter": {"project": "SELECT * FROM pg_shadow"}},
            )
        )
    assert exc_info.value.status_code == 422


def test_cli_entrypoint_outputs_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """CLI entrypoint mengeluarkan JSON valid pada stdout."""
    db_file = tmp_path / "knowledge_v2.db"
    _create_sample_knowledge_db(db_file)
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(db_file))
    rc = cli_main(["--domain", "knowledge", "--agregasi", "hitung_per_kategori", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["rows"][0]["kategori"] == "puu-uu23"


def test_local_db_ro_typed_query_and_guards(tmp_path: Path) -> None:
    """Typed SQL query builder (inspect_schema, query_structured, aggregate) & fail-closed guards."""
    from structured_query_cli import (  # noqa: E402
        LocalDbAggregateInput,
        LocalDbFilter,
        LocalDbQueryInput,
        aggregate_local_db,
        inspect_local_db_schema,
        query_local_db_structured,
    )

    db_file = tmp_path / "sample.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE docs (id INTEGER PRIMARY KEY, tahun TEXT, judul TEXT, token TEXT)")
    conn.execute("INSERT INTO docs (tahun, judul, token) VALUES ('2026', 'Permendagri 15', 'secret-tok')")
    conn.execute("INSERT INTO docs (tahun, judul, token) VALUES ('2026', 'SE Nataru', 'secret-tok2')")
    conn.commit()
    conn.close()

    allowed = {"sample": str(db_file)}

    schema = inspect_local_db_schema("sample", allowed_dbs=allowed)
    assert schema["tables"] == ["docs"]
    col_names = [c["name"] for c in schema["schema"]["docs"]]
    assert "judul" in col_names
    assert "token" not in col_names

    qres = query_local_db_structured(
        LocalDbQueryInput(
            db_alias="sample",
            table="docs",
            columns=["tahun", "judul"],
            filters=[LocalDbFilter(col="tahun", op="=", val="2026")],
            order_by="id",
            limit=10,
        ),
        allowed_dbs=allowed,
    )
    assert qres["total"] == 2
    assert qres["rows"][0]["judul"] == "SE Nataru"

    ares = aggregate_local_db(
        LocalDbAggregateInput(db_alias="sample", table="docs", agg_func="COUNT", group_by="tahun"),
        allowed_dbs=allowed,
    )
    assert ares["rows"][0] == {"grup": "2026", "jumlah": 2}

    with pytest.raises(ValueError):
        inspect_local_db_schema("sessions", allowed_dbs=allowed)

    with pytest.raises(ValueError):
        query_local_db_structured(
            LocalDbQueryInput(db_alias="sample", table="docs", columns=["token"]),
            allowed_dbs=allowed,
        )

    with pytest.raises(ValueError):
        query_local_db_structured(
            LocalDbQueryInput(db_alias="sample", table="docs; DROP TABLE docs", columns=["judul"]),
            allowed_dbs=allowed,
        )
