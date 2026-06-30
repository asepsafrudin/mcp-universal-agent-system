# SQL MCP Server v0.2.0

**sql-mcp-server** — Model Context Protocol server untuk operasi database PostgreSQL yang komprehensif.

## Tools (15)

### Read Tools

| Tool | Deskripsi | Contoh Input |
|------|-----------|-------------|
| `query_db` | Jalankan SELECT query (params aman) | `{query: 'SELECT * FROM t WHERE id=$1', params:[1]}` |
| `list_tables` | List semua tabel & view di schema public | `{}` |
| `describe_table` | Schema kolom (nama, tipe, nullable, default) | `{table: 'documents'}` |
| `count_rows` | Hitung total baris dalam tabel | `{table: 'memories'}` |
| `search_table_data` | ILIKE search pada kolom teks | `{table: 't', column: 'name', keyword: 'laporan', limit: 10}` |
| `explain_query` | EXPLAIN ANALYZE untuk query plan & cost | `{query: 'SELECT * FROM t WHERE id=$1', params:[1]}` |

### Write / DML Tools

| Tool | Deskripsi | Contoh Input |
|------|-----------|-------------|
| `execute_sql` | INSERT / UPDATE / DELETE (requires `confirm: true`) | `{sql: 'INSERT INTO t(name) VALUES($1)', params:['x'], confirm:true}` |
| `execute_transaction` | Multi-statement atomik BEGIN..COMMIT (requires `confirm: true`) | `{statements:[{sql:'INSERT...'}, {sql:'UPDATE...'}], confirm:true}` |

### DDL Tools

| Tool | Deskripsi | Contoh Input |
|------|-----------|-------------|
| `create_table` | CREATE TABLE statement (requires `confirm: true`) | `{sql: 'CREATE TABLE IF NOT EXISTS t (id SERIAL PRIMARY KEY)', confirm:true}` |
| `alter_table` | ALTER TABLE statement (requires `confirm: true`) | `{sql: 'ALTER TABLE t ADD COLUMN age INTEGER', confirm:true}` |

### Introspection Tools

| Tool | Deskripsi | Contoh Input |
|------|-----------|-------------|
| `get_table_stats` | Ukuran tabel, live/dead rows, last vacuum & analyze | `{table: 'memories'}` |
| `get_table_indexes` | List semua index (nama, kolom, tipe, unique/PK) | `{table: 'memories'}` |
| `get_table_constraints` | List PK, FK, UNIQUE, CHECK constraints | `{table: 'memories'}` |
| `list_views` | List semua views di schema public + definisinya | `{}` |
| `get_database_list` | List semua database di server + ukurannya | `{}` |

---

## Setup

### Environment Variables

```env
PG_HOST=localhost
PG_PORT=5432
PG_DB=mcp            # nama database yang digunakan
PG_USER=your_user
PG_PASS=your_password
```

### Build

```bash
cd /home/aseps/MCP/sql-server
npm run build
```

---

## MCP Config (`blackbox_mcp_settings.json`)

```json
{
  "mcpServers": {
    "sql-mcp-server": {
      "type": "stdio",
      "command": "node",
      "args": ["/home/aseps/MCP/sql-server/build/index.js"],
      "env": {
        "PG_HOST": "localhost",
        "PG_PORT": "5432",
        "PG_DB": "mcp",
        "PG_USER": "aseps",
        "PG_PASS": "your_password"
      },
      "workingDirectory": "/home/aseps/MCP/sql-server"
    }
  }
}
```

---

## Security

### Safeguard `confirm: true`
Semua write operations (DML & DDL) memerlukan `confirm: true` sebagai parameter wajib.
Tanpa parameter ini, tool akan throw error sebelum menyentuh database.

### Identifier Sanitization
`safeIdentifier()` digunakan untuk table/column names — hanya mengizinkan karakter alphanumerik
dan underscore. Karakter lain akan throw error, mencegah SQL injection via identifier.

### Prepared Statements
Semua query dengan user input menggunakan parameterized queries (`$1, $2, ...`).

### DML Validation
`execute_sql` hanya menerima statement yang diawali `INSERT`, `UPDATE`, atau `DELETE`.
SELECT harus menggunakan `query_db`.

### DDL Whitelist
`create_table` dan `alter_table` memvalidasi prefix statement sebelum eksekusi.

---

## Development

```bash
npm run watch     # auto rebuild saat file berubah
npm run inspector # debug dengan MCP Inspector
```

---

## Changelog

### v0.2.0 (2026-06-18)
- **NEW**: 11 tools baru (DML, DDL, introspection, transaction)
- **FIX**: Bug `count_rows` — table name tidak bisa dipakai sebagai `$1` di PostgreSQL
- **IMPROVED**: `list_tables` sekarang juga menampilkan table type (BASE TABLE / VIEW)
- **SECURITY**: Tambah `safeIdentifier()` untuk mencegah SQL injection via identifier
- **SECURITY**: Validasi prefix untuk `execute_sql`, `create_table`, `alter_table`

### v0.1.0
- Initial release: `query_db`, `list_tables`, `describe_table`, `count_rows`
