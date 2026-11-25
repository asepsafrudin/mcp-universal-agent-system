# TASK-320: Migrasi Namespace Legacy dan `default` pada `memory_v2`

**Dibuat:** 2026-11-26
**Status:** WAITING_APPROVAL — DML pada data produksi (dilarang dieksekusi tanpa persetujuan)
**Priority:** MEDIUM
**Assignee:** TBD
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §5 & §9 (A4)

---

## 1. Masalah (bukti audit, read-only)

`scripts/ops/audit_data_ownership.py` melaporkan pada `storage/admin_data/memory_v2.db`:

| Temuan | Nilai |
|---|---|
| `FORBIDDEN_NAMESPACE` | `default` = **7 baris** |
| `LEGACY_NAMESPACE` | **46 namespace** di luar konvensi `puu:*`/`shared_*` |

Contoh namespace legacy: `mcp_unified` (28), `antigravity_brain` (112), `bot:satria:memory` (90),
`korespondensi` (75), `antigravity` (30), `dashtu_supd_ii` (27), `mcp-unified` (14), dst.
Namespace yang sudah patuh: `puu:korespondensi:koordinator` (111), `puu:regulasi:pencari` (77),
`puu:naskah:penyusun` (19), `shared_tech` (12), `shared_legal` (13).

## 2. Langkah (wajib berurutan)

1. **Snapshot dulu:** `sqlite_snapshot.py --storage memory_v2` (titik balik + manifest).
2. **Inventaris + peta keputusan:** tabel `namespace_lama → namespace_baru` yang disetujui manusia.
   `default` (7 baris) tidak boleh dibiarkan tanpa pemilik — harus dipetakan ke `puu:*`/`shared_*`.
3. **Dry-run (SELECT saja):**
   ```sql
   SELECT namespace, COUNT(*) FROM memories GROUP BY namespace ORDER BY 2 DESC;
   SELECT id, substr(content,1,60) FROM memories WHERE namespace = 'default';
   ```
4. **Eksekusi bertransaksi** dengan cadangan baris ke tabel audit (`memory_namespace_migration`),
   bukan `UPDATE` langsung tanpa jejak.
5. **Validasi pascamigrasi:** jumlah total baris sebelum = sesudah; `PRAGMA integrity_check` = ok;
   `memory_fts` konsisten (`namespace` pada FTS ikut diperbarui bila ditulis ulang).
6. **Rollback:** pulihkan dari snapshot, atau `UPDATE` balik dari tabel audit.

## 3. Kriteria Selesai

- [ ] Tidak ada baris pada namespace `default`.
- [ ] Setiap namespace berada pada `puu:*` atau `shared_*` (atau daftar pengecualian tertulis).
- [ ] Jumlah baris total identik sebelum/sesudah; `integrity_check` = ok.
- [ ] Audit ulang: `FORBIDDEN_NAMESPACE` hilang, `LEGACY_NAMESPACE` turun ke 0 (atau pengecualian terdokumentasi).

## 4. Larangan

- Tidak ada `DELETE` baris; hanya `UPDATE` namespace yang dipetakan.
- Tidak ada eksekusi tanpa snapshot terverifikasi dan persetujuan tertulis.
