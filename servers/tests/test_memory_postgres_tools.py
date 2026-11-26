from __future__ import annotations

import pytest

from servers.memory.tools import postgres_tools


class FakeCursor:
    def __init__(self):
        self.description = [("id",)]
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, query, params=None):
        self.executed.append((str(query), params))
        if "information_schema.columns" in str(query):
            self.description = [("column_name",), ("udt_name",), ("is_nullable",)]

    def fetchall(self):
        if self.description and self.description[0][0] == "column_name":
            return [("content", "text", "NO"), ("embedding", "vector", "YES")]
        return []

    def fetchone(self):
        return ("test-memory-id",)


class FakeConnection:
    def __init__(self):
        self.cursor_instance = FakeCursor()
        self.readonly = None
        self.closed = False

    def set_session(self, *, readonly, autocommit):
        self.readonly = readonly

    def cursor(self):
        return self.cursor_instance

    def rollback(self):
        pass

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None


def test_postgres_read_connections_are_readonly(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(postgres_tools, "_database_dsn", lambda: "test-dsn")
    monkeypatch.setattr(postgres_tools.psycopg2, "connect", lambda *_args, **_kwargs: connection)

    result = postgres_tools._connect(readonly=True)

    assert result is connection
    assert connection.readonly is True
    assert connection.closed is False


def test_db_select_rejects_embedding_column(monkeypatch):
    connection = FakeConnection()

    def connect(*, readonly=True):
        connection.set_session(readonly=readonly, autocommit=False)
        return connection

    monkeypatch.setattr(postgres_tools, "_connect", connect)

    with pytest.raises(ValueError, match="restricted"):
        postgres_tools._select_rows("memories", ["embedding"], {"namespace": "shared_tech"}, 5)

    assert connection.readonly is True
    assert connection.closed is True


@pytest.mark.asyncio
async def test_db_select_rejects_wildcard_before_connect(monkeypatch):
    def fail_if_connected(*_args, **_kwargs):
        raise AssertionError("invalid input must be rejected before connecting")

    monkeypatch.setattr(postgres_tools, "_connect", fail_if_connected)
    result = await postgres_tools.DbSelectTool().execute(
        {"table": "memories", "columns": ["*"], "filters": {}, "limit": 1}
    )

    assert result.success is False
    assert result.error_code == "INVALID_COLUMNS"


def _patch_columns(monkeypatch, columns):
    monkeypatch.setattr(postgres_tools, "_table_columns", lambda _cur, _table: columns)


def _patch_connection(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(postgres_tools, "_connect", lambda *, readonly=True: connection)
    return connection


@pytest.mark.parametrize(
    "column",
    ["email", "phone", "whatsapp_id", "name", "canonical_user_id", "ethics_notes"],
)
def test_db_select_menolak_kolom_pii(monkeypatch, column):
    _patch_connection(monkeypatch)
    _patch_columns(monkeypatch, [(column, "text", "YES")])

    with pytest.raises(ValueError, match="restricted"):
        postgres_tools._select_rows("memories", [column], {"namespace": "shared_tech"}, 5)


def test_db_select_menolak_tabel_member_profiles(monkeypatch):
    _patch_connection(monkeypatch)

    with pytest.raises(ValueError, match="not exposed"):
        postgres_tools._select_rows("member_profiles", ["email"], {}, 5)


def test_db_select_memories_wajib_filter_namespace(monkeypatch):
    _patch_connection(monkeypatch)
    _patch_columns(monkeypatch, [("namespace", "text", "YES"), ("content", "text", "YES")])

    with pytest.raises(ValueError, match="requires an explicit 'namespace' filter"):
        postgres_tools._select_rows("memories", ["content"], {}, 5)


def test_db_select_satria_wajib_filter_tenant(monkeypatch):
    _patch_connection(monkeypatch)
    _patch_columns(monkeypatch, [("tenant_id", "text", "YES"), ("perihal", "text", "YES")])

    with pytest.raises(ValueError, match="requires an explicit 'tenant_id' filter"):
        postgres_tools._select_rows(
            "satria_private_correspondence", ["perihal"], {}, 5
        )


def test_db_select_memories_dengan_namespace_lolos_dan_set_guc(monkeypatch):
    connection = _patch_connection(monkeypatch)
    _patch_columns(monkeypatch, [("namespace", "text", "YES"), ("content", "text", "YES")])

    result = postgres_tools._select_rows("memories", ["content"], {"namespace": "shared_tech"}, 5)

    assert result["count"] == 0
    executed = " ".join(str(query) for query, _params in connection.cursor_instance.executed)
    assert "set_config('app.namespace'" in executed


def test_ltm_save_inserts_only_in_shared_tech(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(postgres_tools, "_connect", lambda *, readonly=True: connection)

    result = postgres_tools._ltm_save("Concise technical memory", "[0.1,0.2]", 0.8, "semantic")

    queries = [str(query) for query, _params in connection.cursor_instance.executed]
    insert_index = next(
        index for index, query in enumerate(queries) if "INSERT INTO public.memories" in query
    )
    query, params = connection.cursor_instance.executed[insert_index]
    assert "ON CONFLICT" not in query
    assert params[0] == "shared_tech"
    assert params[2] == "Concise technical memory"
    assert result["namespace"] == "shared_tech"
    assert connection.closed is True


def test_db_select_memories_namespace_tidak_diizinkan(monkeypatch):
    _patch_connection(monkeypatch)
    _patch_columns(monkeypatch, [("namespace", "text", "YES"), ("content", "text", "YES")])

    with pytest.raises(ValueError, match="tidak diizinkan"):
        postgres_tools._select_rows(
            "memories", ["content"], {"namespace": "puu:satria:memory"}, 5
        )
