# TASK-330: Temuan — Database Kanonik GHS Kosong (0 byte)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — diagnosis dikoreksi: berkas 0 byte adalah salinan orphan; DB kanonik di workspace sehat
**Priority:** MEDIUM
**Assignee:** pemilik data GHS
**Terkait:** TASK-321 (audit arsip data), `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md`

---

## 0. Koreksi diagnosis (26 November 2026)

`services/ai-orchestrator/ghs_data.py` **tidak** memakai `storage/databases/ghs_keuangan.db`,
melainkan `GHS_DB_PATH` dengan default `/home/aseps/MCP/workspace/ghs-keuangan/storage/ghs_keuangan.db`.
Berkas itu diperiksa dan **sehat**: 1.318.912 byte, **58 tabel**, 73 baris `warga`, 76 baris `users`.

Yang bermasalah hanya **salinan orphan** `storage/databases/ghs_keuangan.db` (0 byte) yang tidak
dirujuk kode mana pun; sudah diarsipkan ke
`storage/archive/legacy_data/20261126-orphan-db/ghs_keuangan_empty_orphan.db`.

**Batas kepemilikan:** proyek di `workspace/` dikerjakan sebagai unit mandiri sehingga atributnya
(termasuk basis data) mengikuti proyek dan dicatat pada `PROJECT.md` proyek tersebut; registri storage
hub sengaja tidak mencakup `workspace/`. Karena itu `workspace/ghs-keuangan/database.sqlite` (0 byte,
di root proyek) dinilai dengan konvensi proyek — bukan pelanggaran storage isolation hub — dan tidak
disentuh oleh agen.

## 1. Temuan

Saat konsolidasi TASK-321, ditemukan bahwa **database kanonik** yang dirujuk kode adalah berkas kosong:

```
storage/databases/ghs_keuangan.db   0 byte
dirujuk oleh: services/ai-orchestrator/ghs_data.py
              services/ai-orchestrator/sync_ghs_doc.py
```

Konsekuensi: fungsi GHS (profil warga/pengurus, sinkronisasi kontak) akan gagal atau
mengembalikan hasil kosong tanpa error yang jelas, karena berkasnya ada tetapi tanpa skema.

## 2. Mengapa tidak "diperbaiki" sekarang

- Skema asli dan sumber datanya (impor dari mana, kapan) tidak diketahui dari repo;
  membuat skema karangan akan menyesatkan konsumen.
- Berkas **tidak diarsipkan** (berbeda dengan `ula_register.db`) justru karena masih dirujuk kode.
- Tidak ada backup `ghs_keuangan.db` di `storage/backups/` yang dapat dipulihkan.

## 3. Langkah yang menunggu keputusan

1. Pastikan apakah GHS seharusnya memakai basis data lain (mis. `storage/admin_data/whatsapp_bot.db`
   0 byte juga, atau Postgres `satria_retail`), lalu arahkan `ghs_data.py` ke sana.
2. Bila memang berkas lokal: pulihkan dari backup sumber (Google Drive/arsip) atau jalankan ulang
   pipeline impor yang membuat skemanya.
3. Setelah data tersedia, daftarkan pemilik skema + cakupan backup pada `STORAGE_REGISTRY`.

## 4. Bukti

| Pemeriksaan | Hasil |
|---|---|
| `ls -la storage/databases/ghs_keuangan.db` | `0` byte |
| `grep -rn ghs_keuangan` | dirujuk `ghs_data.py`, `sync_ghs_doc.py` |
| `storage/backups/` | tidak ada snapshot berkas ini |
