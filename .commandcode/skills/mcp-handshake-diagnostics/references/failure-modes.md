# Failure Modes MCP Unified — Detail & Perbaikan

Referensi mendalam untuk [SKILL.md](../SKILL.md). Semua jalur relatif ke `/home/aseps/MCP`.

---

## 1. Discovery plugin: `relative import with no known parent package`

**Gejala (log bootstrap / journal):**
```
Error loading python plugin /home/aseps/MCP/core/mcp-unified/execution/sandbox_runner.py:
attempted relative import with no known parent package
```

**Akar:** `execution/discovery.py::self_register_python` memuat file `.py` sebagai modul
top-level (`module_name` = path relatif tanpa paket induk). File yang memakai impor relatif
(`from .middleware import ...`) gagal karena tidak punya paket induk.

**Perbaikan (contoh `execution/sandbox_runner.py`):**
```python
# sebelum
from .middleware import EnforcementMiddleware, EnforcementError
# sesudah — impor absolut, aman di jalur paket (execution.sandbox_runner) maupun top-level
from execution.middleware import EnforcementMiddleware, EnforcementError
```

Pindai tersangka: `grep -rn "^from \." --include=*.py core/mcp-unified/{plugins,execution,memory,intelligence,messaging}`.

---

## 2. Siklus `__init__.py`: `cannot import name 'X' from '<pkg>.<mod>'`

**Gejala:**
```
ImportError: cannot import name 'SQLiteGraphStore' from 'graph.store_sqlite'
(.../memory/graph/store_sqlite.py)
```

**Akar:** discovery memuat `memory/graph/store_sqlite.py` sebagai `graph.store_sqlite`. Saat file
menjalankan `from .schema import ...`, Python menginisialisasi paket induk `graph` →
`graph/__init__.py` yang melakukan impor eager `from .store_sqlite import SQLiteGraphStore`
(modul yang sedang setengah jadi) → siklus.

**Perbaikan:** jadikan `core/mcp-unified/memory/graph/__init__.py` lazy (PEP 562):
```python
from importlib import import_module

_LAZY_ATTRS = {
    "GraphNode": "schema", "SQLiteGraphStore": "store_sqlite",
    "SemanticTripleExtractor": "extractor", "GraphTraverser": "traverser",
    "HybridGraphSearcher": "hybrid_search",  # + GraphEdge, Triple, GraphPath, Subgraph -> "schema"
}
__all__ = list(_LAZY_ATTRS)

def __getattr__(name):
    mod = _LAZY_ATTRS.get(name)
    if mod is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f"{__name__}.{mod}"), name)
    globals()[name] = value
    return value
```
API publik tetap (`from memory.graph import SQLiteGraphStore` jalan).

---

## 3. Noise ASGI double-send (SSE)

**Gejala (journal `mcp-unified.service`):**
```
ERROR: Exception in ASGI application
RuntimeError: Expected ASGI message 'http.response.body', but got 'http.response.start'.
# dan/atau
RuntimeError: Unexpected ASGI message 'http.response.start' sent, after response already completed.
```

**Akar:** `SseServerTransport` sudah mengirim respons lengkap via `send`/`request._send`
(stream SSE di `connect_sse`; `202 Accepted` di `handle_post_message`). Handler lalu
`return Response()` → Starlette mengirim respons **kedua** → RuntimeError. Terjadi pada tiap
POST `/messages` dan tiap disconnect SSE.

**Perbaikan (`core/mcp-unified/mcp_server_sse.py`):** Response no-op.
```python
class ResponseAlreadySent(Response):
    async def __call__(self, scope, receive, send) -> None:
        return
```
Ganti `return Response()` → `return ResponseAlreadySent()` di `handle_sse` **dan** `handle_messages`.

---

## 4. Service duplikat / port 8000 bentrok

**Gejala:** `ERROR: [Errno 98] error while attempting to bind on address ('127.0.0.1', 8000): address already in use`.

**Akar:** dua unit `mcp-unified.service` aktif — system (`/etc/systemd/system/`, pemilik port) dan
user (`~/.config/systemd/user/`, gagal bind, menganggur).

**Perbaikan (user scope, tanpa sudo):**
```bash
systemctl --user disable --now mcp-unified.service
```
Verifikasi: `systemctl --user is-active mcp-unified.service` → `inactive`; `fuser 8000/tcp` tetap
menunjuk PID service system.

---

## 5. Drift versi `serverInfo` vs `/health`

**Gejala:** `initialize` melaporkan `1.29.0` (versi paket SDK `mcp`), `/health` melaporkan `1.0.0`.

**Akar:** `Server("mcp-unified")` tanpa `version` → SDK memakai versinya sendiri. `/health`
punya versi hardcode.

**Perbaikan:** satu sumber kebenaran `core/config.py::settings.VERSION`.
```python
# core/mcp-unified/mcp_server.py  &  core/mcp-unified/mcp_server_sse.py
from core.config import settings
mcp_server = Server("mcp-unified", version=settings.VERSION)
# mcp_server_sse.py /health:
"version": settings.VERSION,
```

---

## 6. Default DB menunjuk instance yang salah (5432 vs 5433)

**Gejala:** tanpa-env / fallback menunjuk `localhost:5432` db `mcp`, padahal DB mcp-unified ada di
`5433` db `mcp_knowledge` (user `mcp_user`). Port 5432 = container Docker `mcp-postgres`.

**Akar:** banyak blok `os.getenv("POSTGRES_PORT", "5432")` / `DB default "mcp"` / `user "aseps"` yang
usang. Mengubah **port saja** berbahaya — db `mcp` tak ada di 5433.

**Perbaikan:** selaraskan **port + db + user** sekaligus ke `5433` / `mcp_knowledge` / `mcp_user`.
Titik yang sudah diselaraskan (contoh): `core/config.py`, `services/db_logger.py`,
`knowledge/config.py`, `core/browser/srikandi/db_sync.py`, `tests/test_integration_postgres.py`,
`scripts/ingest_uu23_sheet.py`, `scripts/load_uu23_to_postgres.py`,
`integrations/telegram/services/memory_service.py`; root `scripts/*dim*`,
`scripts/sync_ltm_tasks.py`, `scripts/test_live_knowledge_database.py`,
`servers/orchestrator/workflows/tool_bindings.py`, `services/telegram-bot/services/memory_service.py`.

**Sengaja TIDAK diubah:** `scripts/mcp_health_monitor.py` (memantau 5432), `scripts/etl/db_helper.py`
(rantai fallback 5433→5432), contoh print `DATABASE_URL` di `scripts/exchange_auth_code.py` &
`scripts/reauth_google_drive.py`, `config/local/blackbox_mcp_settings.json` (klien legacy).

---

## 7. File rusak pra-eksisting: `IndentationError`

**Contoh:** `scripts/sync_ltm_tasks.py` — badan metode terbungkus string `"""` yang nyasar,
menyisakan `try:` menggantung. **Perbaikan:** rekonstruksi badan metode (dedent, tutup
`execute("""...""")` yang hilang + parameter, `return False` pada `except`). Verifikasi dengan
`py_compile` + uji metode memakai cursor/connection palsu (tanpa menulis DB).

---

## Alat diagnosa sekali-pakai

- Cek konektivitas & daftar DB/role 5433 vs 5432 (via `.venv/bin/python` + `psycopg`).
- Bootstrap langsung (lihat SKILL.md Langkah 4a) untuk melihat jumlah tool & error plugin tanpa
  menyalakan server penuh.
- Untuk SSE: instance lokal port transien (`MCP_TEST_PORT`) → hindari menyentuh service live.
