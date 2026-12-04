# TASK-342: Registry Hunian & Mutasi Kependudukan GHS — Proposal & Uji Kasus

**Dibuat:** 2026-12-03
**Status:** BACKLOG — keputusan D1–D9 ✅ selesai; menunggu 342-B (wawancara kasus)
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
- [ ] 342-D: ~~Jawab D1–D9 (rapat RT / pemilik), catat keputusan di dokumen proposal.~~ ✅ **Selesai 3 Des 2026** — semua opsi rekomendasi (A) disetujui, dicatat di §5.1 proposal.
- [ ] 342-E: Bila F0 lulus → buka task lanjutan F1 (migrasi `hunian` + `audit_hunian.py`).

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

**Keputusan D1–D9 (3 Des 2026, semua opsi A):** cakupan minimal · tanpa surat pengantar · `jumlah_jiwa`
diturunkan dari `hunian` · backfill 16 anggota sebagai `KUAT`/`AKTIF` · `absensi` tabel terpisah ·
warga mengajukan & pengurus verifikasi · kematian = `BERAKHIR` tanpa hapus · `kategori_usia`
hitung-saat-baca · ambang absen 90 hari.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-03 | BACKLOG | agent | Task dibuat; proposal & baseline M1–M11 selesai |
| 2026-12-03 | BACKLOG | agent | D1–D9 disetujui pemilik (semua A); 342-D ditutup |
