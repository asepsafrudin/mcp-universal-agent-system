# TASK-344: Fase 1 Knowledge Index — Kontrak Namespace Korpus

**Dibuat:** 2026-12-03
**Status:** BERJALAN — point 2 (kontrak namespace) SELESAI; point 1 (korpus prioritas) menunggu keputusan
**Priority:** HIGH (tata kelola RAG + isolasi domain)
**Assignee:** Cline (implementasi) + aseps (keputusan korpus)
**Terkait:** TASK-343, `docs/09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md`

---

## 1. Latar

Setelah Fase 0 (TASK-343) menutup kebocoran secret dan silent embedding failure, indeksasi
belum boleh dijalankan massal karena belum ada kontrak penamaan korpus. Tanpa kontrak,
`project` bebas berisiko mencampur domain (dokumentasi platform vs aplikasi `workspace/` vs
arsip legacy) dan menghilangkan isolasi pencarian.

Pengguna meminta Fase 1 dimulai dari **point 2 (namespace)**, dan pemilihan korpus (point 1)
harus sinergi dengan Proposal 25 (konsolidasi repo & SSOT).

## 2. Keputusan desain

| Aspek | Keputusan | Alasan |
|---|---|---|
| Sumber kebenaran | `config/knowledge-namespaces.json` | Selaras Proposal 25 §4: manifest = kebenaran mesin, dokumen menautkan |
| Grammar | `puu:{domain}:{agent}`, `ghs:{domain}:{agent}`, `shared_{scope}`, `test_*` | Identik dengan `servers/memory/namespace.py` — satu konvensi untuk memori & korpus |
| Klasifikasi | `scope` = platform/domain/archive + `status` kosakata Fase 2 | Batas platform vs domain `workspace/` diambil dari inventaris Proposal 25 |
| Penegakan | `servers/knowledge/namespace.py` + `knowledge_index`/`knowledge_reindex` | Aturan di kode, bukan prosa yang mudah basi |
| Batas root | Namespace terdaftar → `root` wajib di dalam root manifest | Mencegah namespace sah dipakai mengindeks direktori lain |
| Escape hatch | `KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT=1` | Darurat saja, wajib dicatat di laporan |

## 3. Korpus terdaftar (16)

- **Platform (9):** `shared_docs_platform` → `docs`, `shared_tech_servers` → `servers`,
  `shared_tech_shared` → `core/shared`, `shared_tech_scripts` → `scripts`,
  `shared_skills_agents` → `.agents/skills`, `shared_tasks_registry` → `tasks`,
  `shared_config_contracts` → `config`, `shared_infra_platform` → `infrastructure`,
  `shared_deploy_platform` → `deployments`.
- **Domain `workspace/` (6):** `puu:dashtu:app`, `puu:sipdades:app`,
  `puu:evaluasi-uu23:toolkit`, `ghs:keuangan:app`, `puu:korespondensi:app`,
  `puu:satria:bot`.
- **Arsip (1):** `shared_archive_legacy` → `storage/archive/legacy_modular_mcp`
  (status `kandidat-arsip`, READ-ONLY/non-normatif).

## 4. Checklist

- [x] Manifest `config/knowledge-namespaces.json` (16 korpus, 9 field wajib/entri)
- [x] Modul penegak `servers/knowledge/namespace.py` (grammar, registri, batas root, cache mtime)
- [x] Integrasi tool: `knowledge_index` & `knowledge_reindex` (kode `INVALID_PROJECT`, `UNREGISTERED_PROJECT`, `ROOT_OUTSIDE_NAMESPACE`)
- [x] Root default diambil dari manifest (agent tidak perlu mengulang path)
- [x] Uji `servers/tests/test_knowledge_namespace.py` (13 uji) + penyesuaian uji hardening
- [x] Doktrin `docs/04-operations/12-namespace-korpus-knowledge.md`
- [x] Sinergi SSOT: row baru di Proposal 25 §4 + catatan cakupan turunan §9 + Tier 2 di `docs/README.md`
- [ ] **Point 1:** keputusan korpus prioritas (usulan: `shared_docs_platform` lebih dulu)
- [ ] Indeksasi bertahap per korpus dengan gate `files_errors == 0` dan `verification.complete == true`
- [ ] Laporan hasil indeksasi (jumlah chunk, waktu, ukuran DB) ke `storage/reports/`

## 5. Bukti verifikasi (3 Des 2026)

```
pytest servers/tests/test_knowledge_namespace.py test_knowledge_index_hardening.py
       test_knowledge_schema_migration.py test_namespace_isolation.py   → 63 passed
ruff check servers/knowledge/                                           → clean
make gate                                                               → (diisi saat penutupan fase)
```

## 6. Catatan risiko

- Namespace kini **wajib**; pemanggil lama dengan nama bebas (`uji`, `demo`) akan ditolak.
  Ini disengaja (isolasi domain), tetapi perlu diumumkan di laporan agar tidak dianggap regresi.
- `scope: archive` tetap dapat diindeks; hasil pencariannya **tidak normatif** dan tidak boleh
  dijadikan dasar keputusan teknis.
