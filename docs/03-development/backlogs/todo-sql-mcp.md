# SQL MCP Server INTEGRATED to mcp-unified ✅

> **STATUS 2026-12-08 — DIHAPUS.** Direktori `sql-server/` (`sql-mcp-server`, SDK `@modelcontextprotocol/sdk` `0.6.0`)
> sudah dikarantina pada TASK-351 batch **B2**: tidak terdaftar di `config/modular-servers.json`, tak dirujuk
> `deployments/`, dan menyumbang 3 alert Dependabot. Query DB read-only kini dilayani
> `servers/memory/tools/postgres_tools.py` (`db_list_tables`, `db_describe_table`, `db_select`); kebutuhan
> DML/DDL pakai `psql` langsung. Arsip: `storage/archive/legacy_mcp_unused_20261208/`. **Jangan menghidupkan
> ulang paket SDK lama.**

## Integration Complete

**services/sql/sql_tools.py**
- query_db(query, params=[], namespace="default")
- list_tables(namespace="default")
- describe_table(table)
- count_rows(table)

**Using internal Postgres pool (mcp DB)**

**Bootstrap**: Added to core/bootstrap.py

**Next**: Restart mcp-unified process (pgrep -f mcp_server.py ; pkill -f mcp_server.py)

**Test**:
```
use_mcp_tool server_name="mcp-unified" tool_name="list_tables" arguments="{}"
```

Node sql-server optional now (remove config if want).

Ready!
