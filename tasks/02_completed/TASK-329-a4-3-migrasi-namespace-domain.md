# TASK-329: A4-3 — Migrasi 22 Namespace Domain ke Konvensi

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — 81 baris dimigrasikan; namespace legacy menjadi 0
**Priority:** MEDIUM
**Assignee:** Cline
**Terkait:** TASK-320 (A4), TASK-324 (penulis namespace)

---

## 1. Peta yang dieksekusi

| Namespace lama | Baris | Tujuan |
|---|---|---|
| `dashtu_supd_ii` | 27 | `puu:dashtu:supd_ii` |
| `uu23_lampiran_evaluasi` | 9 | `puu:regulasi:evaluasi` |
| `evaluasi_uu23` | 5 | `puu:regulasi:evaluasi` |
| `evaluasi_regulasi` | 1 | `puu:regulasi:evaluasi` |
| `setditjen_bangda` | 5 | `puu:bangda:setditjen` |
| `supd_iv` | 2 | `puu:bangda:supd_iv` |
| `puu_bangda` | 2 | `puu:bangda:umum` |
| `sip_dades_bakeuda` | 5 | `puu:sipdades:bakeuda` |
| `legal_agent` | 3 | `puu:legal:analyst` |
| `saran-masukan-kementerian` | 3 | `puu:sarmak:kurator` |
| `saran-masukan-daerah` | 2 | `puu:sarmak:kurator` |
| `kebijakan_daerah` | 2 | `puu:regulasi:pencari` |
| `satria` | 2 | `puu:satria:memory` |
| `office` | 1 | `puu:naskah:penyusun` |
| `pertumbuhan_ekonomi` | 1 | `puu:ekonomi:analis` |
| `sikerja` | 1 | `puu:sikerja:operator` |
| `contacts` | 1 | `shared_admin` |
| `ghs_rbac` | 1 | `shared_admin` |
| `whatsapp_bot` | 3 | `shared_tech` |
| `whatsapp_agent` | 2 | `shared_tech` |
| `whatsapp-bot-ai` | 1 | `shared_tech` |
| `test_vision` | 2 | `shared_tech` |

Dasar pemetaan: nama domain/proyek pada data + registry namespace kanonik
(`puu:legal:analyst`, `puu:naskah:penyusun`, `puu:satria:memory`, `puu:regulasi:pencari`),
serta pembagian domain (regulasi/evaluasi, bangda, sarmak, sipdades, ekonomi, sikerja).
Prefix `shared_*` dipakai untuk data lintas-domain (kontak/RBAC, infrastruktur bot, sisa uji).

## 2. Eksekusi

- Snapshot titik balik: `memory_v2_20261125T194109Z.db.gz`.
- `plan` per namespace sebelum `apply` (FTS selalu sama dengan jumlah baris).
- `apply` bertahap dengan `task_id=TASK-329`; setiap panggilan memvalidasi `total=736` dan `integrity=ok`.
- Berkas legacy `data/memory.sqlite` (tanpa tabel FTS) ikut dirapikan: `bot:satria:memory` (94) → `puu:satria:memory`, `infra_test`/`test_namespace` → `shared_tech`. Alat dimodifikasi agar toleran bila `memory_fts` tidak ada (dengan tes).

## 3. Bukti

| Pemeriksaan | Hasil |
|---|---|
| Total dipindah (`memory_v2`) | **81 baris** (22 namespace) |
| `memories` / `memory_fts` | **736 / 736** |
| Namespace legacy | **0 namespace / 0 baris** |
| Tabel audit | **499 baris** (7 + 81 + 210 + 120 + 81) |
| Audit storage | **0 error**, 6 peringatan, 1 info; `--strict` exit 0 |

Rollback: `migrate_memory_namespace.py --rollback --task-id TASK-329 --to <tujuan>`.

## 4. Registry agen

`services/ai-orchestrator/memory/namespace_map.py` ditambah: `evaluasi`/`evaluator` →
`puu:regulasi:evaluasi`, `kurator`/`sarmak` → `puu:sarmak:kurator`, `analis_ekonomi` →
`puu:ekonomi:analis`. Seluruh 14 namespace unik pada registry kini berkonvensi.
