# TASK-157 Runtime Context Snapshot

**Generated:** 2026-10-05 (Cline IDE Agent)

## Target Files

| File | Role |
|------|------|
| `core/mcp-unified/integrations/whatsapp/tools.py` | 5 tool WA existing (`whatsapp_*`) — **tambah `read_activity_log`** |
| `core/mcp-unified/core/bootstrap.py` (§5c) | Registrasi manual `registry.register` — **tambah tool baru** |
| `core/mcp-unified/integrations/whatsapp/interaction_logger.py` | Sumber JSONL + `load_recent_interactions(days)` |
| `core/mcp-unified/integrations/whatsapp/whitelist_guard.py` | `is_admin_user(phone)` untuk otorisasi |
| `core/mcp-unified/integrations/whatsapp/pii_sanitizer.py` | Pola masking (rujukan konsistensi) |
| `tests/test_satria_read_activity_log.py` | Test baru (isolated log dir) |

## Env Knobs (baru, semua optional)

```
SATRIA_LOG_RETENTION_DAYS: 90 (default; cleanup file interactions_*.jsonl lebih tua)
SATRIA_INTERACTIONS_DIR: override dir log (untuk test)
```

## Tool Signature (rencana)

```
read_activity_log(ctx, caller_phone, days=7, intent=None, limit=50, include_content=False) -> str (JSON)
```

- `caller_phone` wajib & harus lolos `is_admin_user`, else `{"success": False, "error": "unauthorized"}`.
- Output agregat: total_interactions, by_intent, by_day, avg/p95 response_time_ms, tool_usage, top_hours.
- `include_content=true` → sertakan sampel `input_text` (sudah disanitasi saat tulis) — tetap tanpa nomor penuh.

## Constraints

- Jangan ubah signature 5 tool WA existing.
- Jangan pecah `load_recent_interactions` (dipakai jalur lain); baca via instans dengan `log_dir` override untuk test.
