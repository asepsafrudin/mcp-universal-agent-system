# TASK-156 Runtime Context Snapshot

**Generated:** 2026-10-05 (Cline IDE Agent)

## Target Files

| File | Lines | Role |
|------|-------|------|
| `core/mcp-unified/integrations/whatsapp/session_manager.py` | 150 | Session store (SQLite WAL `storage/admin_data/sessions.db`) — **target edit** |
| `core/mcp-unified/integrations/whatsapp/legal_madya_handler.py` | 3014 | Konsumen (`satria_session_manager` ~20 call sites) — **integrasi injeksi preferensi** |
| `core/mcp-unified/integrations/whatsapp/pii_sanitizer.py` | ? | Redaksi PII untuk nilai preferensi |
| `tests/test_multi_turn_and_observability.py` | ? | Baseline eksisting (live singleton) — **jangan dirusak** |
| `tests/test_satria_session_persistence.py` | baru | Test 156-E (isolated temp DB) |

## Env Knobs (baru, semua optional)

```
SATRIA_SESSION_TTL_SECONDS: 604800 (default baru >=7 hari; legacy 3600 bila diset eksplisit)
SATRIA_SESSION_DB_PATH: override path DB (untuk test)
```

## Services / DB

```
SQLite: storage/admin_data/sessions.db (WAL)
MCP SSE: http://localhost:8000 (tidak disentuh sesi ini)
```

## Constraints

- Backward compatible: perilaku lama (tanpa env) harus tetap valid; `clear_session` user-reset tetap menghapus turns.
- Preferensi hanya string pendek non-sensitif (format/gaya); validasi key allowlist.
