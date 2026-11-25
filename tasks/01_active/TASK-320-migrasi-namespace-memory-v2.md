# TASK-320: Migrasi Namespace Legacy dan `default` pada `memory_v2`

**Dibuat:** 2026-11-26
**Status:** PARTIAL 2026-11-26 — A4-1 (`default`) + A4-2 fase 1–2 (korespondensi & infra, 291 baris) SELESAI & terverifikasi; sisa 201 baris: 120 diblokir penulis kode hidup (TASK-324) + 81 baris domain menunggu peta pemilik
**Priority:** MEDIUM
**Assignee:** Cline (A4-1) + pemilik data (A4-2)
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` Sec.5 & Sec.9 (A4)

---

## 1. Masalah awal (bukti audit, read-only)

| Temuan | Nilai awal |
|---|---|
| `FORBIDDEN_NAMESPACE` | `default` = **7 baris** |
| `LEGACY_NAMESPACE` | **47 namespace** di luar konvensi (499 baris, termasuk `default`) |

## 2. A4-1 - SELESAI (7 baris `default`)

Alat: `scripts/maintenance/migrate_memory_namespace.py` (dry-run default, `--apply`, `--rollback`),
diuji `servers/tests/test_memory_namespace_migration.py` (**11 tes**).

- [x] Snapshot titik balik: `memory_v2_20261125T185950Z.db.gz` (`integrity: ok`).
- [x] Dry-run: `eligible=7`, `fts_rows=7` (konsisten), `target_existing=3`, `total=736`.
- [x] `--apply`: 7 baris dipindah pada **`memories` dan `memory_fts`** dalam satu transaksi; 7 baris jejak di `memory_namespace_migration`.
- [x] Validasi: `memories.default=0`, `memory_fts.default=0`, target `10`, total `736->736`, `integrity_check=ok`.
- [x] Bukti fungsional: `list_memories(namespace="puu:dokumen:verifikator")` = 10; `default` ditolak modul.
- [x] Audit ulang: **4 -> 3 ERROR** (`FORBIDDEN_NAMESPACE` hilang).

**Rollback (satu perintah, belum dijalankan pada produksi):**

```bash
.venv/bin/python scripts/maintenance/migrate_memory_namespace.py \
    --rollback --task-id TASK-320 --to puu:dokumen:verifikator
```

## 3. A4-2 — FASE 1 & 2 SELESAI (291 baris)

Dasar keputusan: registry kanonik `services/ai-orchestrator/memory/namespace_map.py`
(korespondensi/koordinator -> `puu:surat:koordinator`) + pemindaian rujukan kode per namespace.

| Fase | Namespace | Baris | Tujuan |
|---|---|---|---|
| 1 | `korespondensi`, `korespondensi-server`, `korespondensi_server` | 81 | `puu:surat:koordinator` (kanonik) |
| 2 | `mcp_unified`, `mcp-unified`, `mcp_unified_system`, `mcp`, `mcp_system`, `mcp-universal-agent-system`, `modular-mcp`, `modular_mcp_migration`, `multiple-mcp-server-by-kimi`, `openhands_experience`, `agent_conversations`, `cline-rules`, `langgraph-ide-integration`, `antigravity_brain`, `index-metadata-brother-scanner`, `documentai`, `DocTR_Project`, `mcp_knowledge_base`, `mcp_tasks` | 210 | `shared_tech` |

Bukti: tiap `--apply` melaporkan `total=736` stabil dan `integrity=ok`; total `memories`/`memory_fts` =
**736/736**; `shared_tech` 12 -> **222**; `puu:surat:koordinator` 0 -> **81**; tabel audit **298** baris
(7 A4-1 + 81 + 210); legacy turun 47 ns/492 baris -> **24 ns/201 baris**.
Titik balik: `memory_v2_20261125T190524Z.db.gz`. Rollback per target:
`--rollback --task-id TASK-320 --to <namespace tujuan>`.

## 3b. Sisa A4-2 (201 baris)

| Kategori | Namespace | Baris | Alasan belum dieksekusi |
|---|---|---|---|
| Diblokir penulis kode hidup | `bot:satria:memory` (90), `antigravity` (30) | 120 | `namespace_map.py` memetakan satria ke `bot:satria:memory`; `tool_bindings.py` memakai default `namespace="antigravity"`. Migrasi tanpa mengubah penulis akan memecah data -> TASK-324 |
| Domain (butuh peta pemilik) | `dashtu_supd_ii` (27), `uu23_lampiran_evaluasi` (9), `evaluasi_uu23` (5), `setditjen_bangda` (5), `sip_dades_bakeuda` (5), `legal_agent` (3), `saran-masukan-kementerian` (3), `whatsapp_bot` (3), `kebijakan_daerah` (2), `puu_bangda` (2), `saran-masukan-daerah` (2), `satria` (2), `supd_iv` (2), `test_vision` (2), `whatsapp_agent` (2), `contacts` (1), `evaluasi_regulasi` (1), `ghs_rbac` (1), `office` (1), `pertumbuhan_ekonomi` (1), `sikerja` (1), `whatsapp-bot-ai` (1) | 81 | Penetapan `puu:{domain}:{agent}` adalah keputusan kepemilikan data |

Kriteria `default`: terpenuhi (0 baris). Kriteria legacy: belum 0 (201 baris) dengan alasan tertulis.

## 4. Larangan yang tetap berlaku

- Tidak ada `DELETE` baris; hanya `UPDATE` namespace yang dipetakan.
- Tidak ada eksekusi tanpa snapshot segar dan tanpa jejak audit.
