# TASK-342: Registry Hunian & Mutasi Kependudukan GHS — Proposal & Uji Kasus

**Dibuat:** 2026-12-03
**Status:** BERJALAN — F1 (`029`), F2 (`029b`), F3 (`029c`), F4 (`029d`), F5 (UI Frontend), & `030` Kerja Bakti ✅ selesai 7 Des 2026; tersisa penutupan 342-B (wawancara kasus 14–22)
**Priority:** MEDIUM
**Assignee:** TBD

---

## Deskripsi

Menyiapkan **proposal terukur** dan **uji kasus nyata** untuk model registry hunian &
mutasi kependudukan pada `workspace/ghs-keuangan`, diturunkan dari dokumen
`taksonomi-data-hunian-perumahan.md` v1.0 (3 Des 2026).

**Belum ada implementasi dalam task ini.** Keluaran task adalah dokumen proposal +
hasil F0 (uji kasus) yang menjadi dasar keputusan sebelum Fase 1 skema.

Latar belakang: audit 3 Des 2026 menemukan modul kependudukan GHS adalah *registri
keadaan* (satu baris = kondisi terkini), bukan *registri peristiwa*. Tabel
`mutasi_kependudukan` berisi **0 baris** dan tidak punya logika tulis/baca sama sekali.

## Acceptance Criteria

- [ ] Dokumen proposal tersedia di `workspace/ghs-keuangan/docs/proposal-mutasi-hunian-kependudukan.md`.
- [ ] Setiap metrik baseline (M1–M11) dapat direproduksi ulang dengan perintah eksplisit terhadap DB.
- [ ] Setiap tujuan (G1–G7) punya target kuantitatif dan cara ukur.
- [ ] Keputusan pemblokir D1–D9 tercantum dengan rekomendasi dan dampak bila salah.
- [ ] Uji kasus F0 berisi ≥ 20 kasus; kasus yang sudah ada di data GHS ditandai bukti (blok/KK).
- [ ] Gate F0: ≥ 90 % kasus terpetakan tanpa nilai enum baru di luar `LAINNYA`; 0 kasus yang memaksa skema berbeda.
- [ ] Tidak ada perubahan pada data produksi (`storage/ghs_keuangan.db` mtime tidak berubah).

## Subtasks

- [ ] 342-A: Audit kode & data — kumpulkan baseline M1–M11 (sudah: lihat §2 proposal).
- [ ] 342-B: Wawancara pengurus untuk mengisi kasus yang belum ada datanya (meninggal, lahir, kawin, titip rumah, ART, WNA, sengketa).
- [ ] 342-C: Lengkapi tabel uji kasus hingga ≥ 20 baris dan jalankan pemetaan pada kertas.
- [ ] 342-D: ~~Jawab D1–D9 (rapat RT / pemilik), catat keputusan di dokumen proposal.~~ ✅ **Selesai 3 Des 2026 & diselaraskan 7 Des 2026** — D1-rev A (`pemilik_non_hunian` di `user_rumah` + `hunian`) & D2–D9 dicatat di §5.1–§5.2 proposal.
- [x] 342-E: Buka dan terapkan F1 (`029_hunian_dan_mutasi.py` + `audit_hunian.py` + rekonsiliasi `B11`/`E20`/`E21`) — selesai 7 Des 2026 (`0` konflik); F2 menunggu penutupan 342-B (kasus 14–22).

## Dependensi

- Depends on: None
- Blocks: F1 skema `hunian` + `peristiwa_mutasi` (task baru, belum dibuat)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Model terlalu kompleks → pengurus sukarela tidak mengisi (dokumen §16.2) | Pilih cakupan minimal; UI hanya 4 field wajib di F1 |
| Uji kasus hanya dari satu sumber (dokumen §16.1) | Wajib tambah kasus dari wawancara pengurus (342-B) |
| Backfill 16 anggota → 16 `hunian` merusak statistik | Dry-run + diff per unit + persetujuan; gate F3 statistik identik |
| Dual source of truth status unit (`warga.status_rumah` vs `rumah_unit.status_huni`) | F1 menetapkan `rumah_unit` sebagai satu-satunya sumber; sisanya turunan |
| NIK jadi nullable → dedup pecah | Dedup pindah ke `nama+tgl_lahir`; `nik_hash` dipertahankan |

## Catatan

Dokumen proposal: `workspace/ghs-keuangan/docs/proposal-mutasi-hunian-kependudukan.md` (§5.1 = keputusan final D1–D9)
Dokumen sumber (luar repo): `C:\Users\aseps\Downloads\taksonomi-data-hunian-perumahan.md`
Diskusi konteks: sesi 3 Des 2026 (audit `mutasi_kependudukan` kosong, konflik status B11/E20/E21, `jumlah_jiwa` 76 vs 16).

**Keputusan D1–D9 (3 Des 2026, direvisi D1-rev A pada 7 Des 2026):** cakupan minimal + nilai `pemilik_non_hunian` di `user_rumah`/`hunian` · tanpa surat pengantar baru (perbaikan bug `surat.py` terpisah) · `jumlah_jiwa` diturunkan dari `hunian` · backfill 16 anggota sebagai `KUAT`/`AKTIF` · `absensi` tabel terpisah · `izin_tamu` tetap untuk kunjungan singkat pos satpam · warga mengajukan & pengurus verifikasi · kematian = `BERAKHIR` tanpa hapus · `kategori_usia` hitung-saat-baca · ambang absen 90 hari · data unit kosong/titipan berstatus `PDP-TERBATAS` (dilarang ke grup WA/publik).

**Urutan lintas proposal (7 Des 2026):** `Landing Page Sync (isolasi tes & anti-PII)` → `029 Hunian & Mutasi (F1)` → `030 Kerja Bakti`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-03 | BACKLOG | agent | Task dibuat; proposal & baseline M1–M11 selesai |
| 2026-12-03 | BACKLOG | agent | D1–D9 disetujui pemilik (semua A); 342-D ditutup |
| 2026-12-07 | SELARAS | agent | Penyelarasan makro antar proposal: D1-rev A (`pemilik_non_hunian`), urutan `Landing Page Sync` → `029` → `030`, batas `izin_tamu`, `PDP-TERBATAS`, & catatan konflik `E21 Mama Bahira` (`028`). |
| 2026-12-07 | F1_SELESAI | agent | Migrasi `029_hunian_dan_mutasi.py` & `audit_hunian.py` selesai (`0` konflik `B11`/`E20`/`E21`; `B11` = `KOSONG` + `pemilik_non_hunian` dengan iuran kas RT Rp 20rb/bln); 342-B (kasus 14–22) diselesaikan paralel sebelum F2. |
| 2026-12-07 | F2_SELESAI | agent | Migrasi `029b_peristiwa_mutasi.py`, `mutasi_hunian_service.py`, `routers/mutasi.py`, soft-cancel `kependudukan.py`, & `test_mutasi_hunian.py` selesai. |
| 2026-12-07 | F3_SELESAI | agent | Backfill `029c_backfill_hunian.py` (16 `hunian` + 16 `peristiwa_mutasi`), `kependudukan_usia.py` (D8), & peralihan statistik ke `hunian` (D3) selesai; statistik landing identik sebelum/sesudah. |
| 2026-12-07 | F4_SELESAI | agent | Migrasi `029d_temuan_dan_tugas_turunan.py`, `temuan_tugas_service.py`, `routers/temuan_hunian.py`, pemicu tugas otomatis & pemindai jatuh tempo D9, serta `test_temuan_dan_tugas_f4.py` selesai. |
| 2026-12-07 | F5_SELESAI | agent | Antarmuka F5 selesai: `KependudukanHub`, `MutasiHunianPanel`, `TemuanTugasPanel` (`#/kependudukan`), modal temuan non-PII + daftar tugas `CEK_KEAMANAN_UNIT` di `PosSatpamView` (`#/satpam`), endpoint `GET /api/mutasi/hunian` & `GET /api/hunian/unit` (`PDP-TERBATAS`), `tsc --noEmit` + `vite build`, 314 tes backend & 2 tes browser Playwright terverifikasi (desktop + mobile). |
| 2026-12-07 | LANJUTAN_030 | agent | Auto-sync `hunian` persetujuan KK (`kependudukan.py`) + backfill D15, bugfix `surat.py` (`RT01-RW05`), sub-modul Kerja Bakti `030` Fase 1–5, dan Landing Page Sync Fase 3–5 selesai; terdaftar di `config/cron-registry.json`. |
