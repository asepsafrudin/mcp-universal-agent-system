# TASK-139 Status

**Task:** [TASK-139: Sandbox untuk Tool yang Menerima Path Absolut Bebas](../02_completed/TASK-139-sandbox-tool-path-arbitrer.md)
**Last Updated:** 2026-10-13 12:30
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Kelima tool MCP pembaca berkas kini memvalidasi path via `SafePath` (helper TASK-138) dan menolak
path di luar `ALLOWED_DIRECTORIES`. Harvester juga melewati berkas kredensial. Diterapkan pada repo
publik `multiple-mcp-server-by-kimi` (checkout lebih baru) agar tidak meregresi fitur upstream.

## Progress Checklist
- [x] 139-A/139-B/139-C: validasi pada knowledge, skills, document (×2), vision
- [x] 139-D: skip berkas kredensial pada harvester
- [x] 139-E: audit basis pengetahuan (0 kontaminasi)

## Perubahan (repo publik, commit `bbf8092`)
| Tool | Berkas | Guardrail |
|------|--------|-----------|
| `knowledge_index`/`knowledge_reindex` | `servers/knowledge/server.py` | tolak `root` di luar allowed sebelum harvesting |
| `skill_load_registry` | `servers/skills/server.py` | tolak `registry_dir` di luar allowed |
| `vision_ocr` | `servers/bridge/vision_server.py` | tolak `image_path` sebelum baca/unggah |
| `document_extract_text`/`document_view_page` | `servers/document/server.py` | tolak `file_path` di luar allowed |
| Harvester | `servers/knowledge/harvester.py` | skip `credential/secret/token/service-account`, `*.pem`, `*.key`, dir `credentials/` |

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | 5 tool + harvester |
| Tests | ✅ | suite repo publik: 153 passed (guard 42 passed) |
| DB audit | ✅ | 0 `file_path` berindikasi kredensial |
| Governance | ✅ | helper TASK-138 dipakai; tanpa sudo |

## Bukti Verifikasi

```
$ pytest tests/servers/bridge/test_vision.py tests/servers/document tests/servers/knowledge tests/servers/skills -q
42 passed

$ pytest tests -q    # repo publik (setelah rebase ke origin/main)
13 failed, 153 passed   # semua kegagalan: tests/servers/memory/test_engine.py (PG/pre-existing)
```

## Catatan
- Kegagalan `memory/test_engine.py` bersifat **pre-existing/environmental** (migrasi upstream ke PostgreSQL), bukan akibat perubahan ini; baseline `origin/main` malah 15 gagal (2 diperbaiki di sini).
- `services/modular-mcp/` (hub) gitignored & sebagian kedaluwarsa → sumber kebenaran = repo publik.

## Blockers
None.

## Next Steps

1. **[KONFIRMASI]** Sinkronisasi manifest.
2. TASK-135 epic: sisa TASK-141 (keputusan arsitektur, butuh user).
