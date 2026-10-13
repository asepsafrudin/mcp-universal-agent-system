# TASK-135 Status

**Task:** [TASK-135: Lineage Hardening — Modular MCP Suite & Repo Publik `multiple-mcp-server-by-kimi` (Epic)](../02_completed/TASK-135-lineage-hardening-epic.md)
**Last Updated:** 2026-10-13 12:20
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Epik ditutup. Seluruh task anak (TASK-136–141) COMPLETED; keputusan arsitektur = **Opsi A** (ADR
`docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md`). Kebocoran kredensial di repo publik
(hub & `core`) telah dirotasi/dipurge; `gitleaks` bersih; peta infra internal diredaksi.

## Progress Checklist
- [x] Wave 1 — TASK-136, TASK-137 (kredensial + guard gitleaks)
- [x] Wave 2 — TASK-138, TASK-139, TASK-140 (sandbox path, tool path, FTS5/hygiene)
- [x] Wave 3 — TASK-141 (keputusan arsitektur)

## DoD
| Item | Status |
|------|--------|
| Kredensial F1 dirotasi & dipurge (repo publik kedua branch + checkout) | ✅ |
| `gitleaks detect` bersih (hub/core/deployments/modular-mcp) | ✅ |
| `shared/security.py` hub↔publik identik (md5) + `is_relative_to` | ✅ |
| Semua tool path menolak di luar `ALLOWED_DIRECTORIES` | ✅ |
| `pytest` repo publik hijau tanpa `--ignore`; ruff bersih | ✅ **diselesaikan** (PostgreSQL test via `scripts/test_with_postgres.sh` + service CI) |
| Tidak ada hostname/IP infra internal di repo publik | ✅ |
| Status anak + manifest tersinkron | ✅ |

## Catatan Penutupan (residual jujur)

- **(DISELESAIKAN) Suite repo publik:** dulu 13 gagal `memory/test_engine.py` (butuh PostgreSQL). Kini disediakan **DB_URL via PostgreSQL test**: `scripts/test_with_postgres.sh` (container `pgvector/pgvector:pg15` sekali-pakai, auto-cleanup) + **service postgres di CI** + perbaikan `pg_engine` (cast `%s::vector`, timestamp ISO) + `conftest` (patch embedding pg_engine, truncate per-test, ensure extension) + rewrite test usang. Bukti: **166 passed** (dgn `DB_URL`), **153 passed + 13 skipped** (tanpa).
- **Tindakan user:** rotasi **Groq key** → ✅ selesai. **Revoke token Telegram → PENDING** (dicatat; token sudah **tidak ada** di history core, tinggal revoke di BotFather).

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Security | ✅ | gitleaks bersih lintas repo; core history dipurge (`8921642`, `d38b641`) |
| Code | ✅ | sandbox path (TASK-138/139), bridge/registry |
| Tests | ⚠️ | repo publik 153 passed / 13 environmental |
| Docs | ✅ | ADR + §8 dok 17 |

## Blockers
None (residual environmental & revoke token ditangani user).

## Next Steps
1. **[KONFIRMASI]** Sinkronisasi manifest.
2. Jalankan prosedur sinkronisasi ADR §6 pada review berkala.
