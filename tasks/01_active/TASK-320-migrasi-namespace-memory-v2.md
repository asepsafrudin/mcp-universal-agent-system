# TASK-320: Migrasi Namespace Legacy dan `default` pada `memory_v2`

**Dibuat:** 2026-11-26
**Status:** PARTIAL 2026-11-26 — A4-1 (`default` 7 baris -> `puu:dokumen:verifikator`) SELESAI & terverifikasi; A4-2 (47 namespace legacy) menunggu peta keputusan pemilik data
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

## 3. A4-2 - MENUNGGU PETA (47 namespace legacy / 492 baris sisa)

| Grup | Namespace | Baris | Usulan |
|---|---|---|---|
| Infrastruktur | `mcp*`, `modular*`, `antigravity*`, `openhands*`, `cline-rules`, `agent_conversations`, `langgraph*`, `documentai`, `DocTR_Project`, `index-metadata-*` | 18 ns / 226 | `shared_tech` |
| Korespondensi | `korespondensi`, `korespondensi-server`, `korespondensi_server` | 3 ns / 81 | `puu:korespondensi:koordinator` |
| Domain | `bot:satria:memory` (90), `dashtu_supd_ii` (27), `uu23_lampiran_evaluasi` (9), `evaluasi_uu23` (5), `setditjen_bangda` (5), `sip_dades_bakeuda` (5), dll | 25 ns / 185 | **butuh keputusan pemilik** |

Keputusan A4-2 sengaja tidak diambil agen: penetapan `puu:{domain}:{agent}` adalah keputusan
kepemilikan data. Alat migrasi siap dieksekusi bertahap per grup (satu `--apply` per pasangan
namespace, audit + rollback sama).

## 4. Larangan yang tetap berlaku

- Tidak ada `DELETE` baris; hanya `UPDATE` namespace yang dipetakan.
- Tidak ada eksekusi tanpa snapshot segar dan tanpa jejak audit.
