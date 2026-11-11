# TASK-301: Integrasi SATRIA WhatsApp Concierge untuk Permohonan Berkas PDF Sumber & Whitelist Administrator

**Dibuat:** 2026-10-28  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  
**Akun Administrator:** `+6285717223889` (Asep Safrudin, S.Kom - SUPER_ADMIN)

---

## 1. Latar Belakang & Rasional

Menindaklanjuti penyelesaian **TASK-300** (Kedaulatan Penyimpanan Server Lokal & Sanitasi PII), pengguna/analis yang memerlukan salinan naskah fisik bertanda tangan basah (PDF sumber asli) memerlukan mekanisme pengajuan yang aman, berintegritas hukum, dan tidak merepotkan (*zero-friction*).

Memaksa aparatur birokrasi mengisi formulir web eksternal seringkali lambat dan kurang praktis. Oleh karena itu, diputuskan untuk memanfaatkan **SATRIA (Sistem Analisis Tata Kelola, Regulasi, & Insan Aparatur)** pada antarmuka **WhatsApp Gateway (Baileys Engine)** sebagai **Intelligent Archive Concierge**.

### Perlakuan Khusus Akun Administrator:
- Nomor Administrator **`085717223889` (`+6285717223889` / `asep_safrudin`)** memiliki status `SUPER_ADMIN` pada `config/legal_bot_whitelist.json`.
- Akun Administrator **WAJIB di-whitelist penuh**: bypass tahapan verifikasi OTP/persetujuan manual, dan langsung memperoleh hak **In-App Canvas Preview** untuk menelaah naskah PDF asli secara langsung di panel Canvas/Portal tanpa opsi unduh publik eksplisit, serta memiliki wewenang menyetujui (*one-click approval*) permohonan preview dari pengguna non-whitelist.

---

## 2. Rencana Implementasi Bertahap

### Fase 1: Konfigurasi Whitelist & Hak Akses Administrator
- Pastikan modul akses SATRIA (`integrations/whatsapp/whitelist_guard.py` dan `config/legal_bot_whitelist.json`) memuat permission baru: `pdf_archive_canvas_preview` dan `pdf_archive_approve_request`.
- Setel akun `085717223889` sebagai penerima notifikasi disposisi otomatis apabila ada permohonan naskah dari pengguna luar yang memerlukan persetujuan manual (*Human-in-the-Loop*).

### Fase 2: Perancangan Percakapan Interaktif SATRIA Bot
- Buat *Intent Handler* baru pada SATRIA WhatsApp Bot: `intent_pdf_archive_request`.
- Dukung deep-linking WhatsApp dari portal:
  `https://wa.me/628xxx?text=Halo%20SATRIA,%20saya%20ingin%20preview%20PDF%20sumber%20kode:%20{slug}`
- Jika pemohon adalah Administrator (`085717223889`):
  - Langsung respon sapaan VIP/Admin.
  - Berikan tautan sekali-pakai (*one-time token canvas link*) untuk membuka penampil naskah di Canvas (`/preview/canvas/{slug}?auth=admin_token`).
  - Tidak ada tombol unduh eksplisit (*view-only / print-disabled Canvas mode*).
- Jika pemohon adalah pengguna lain:
  - Pandu verifikasi NIP + Email kedinasan (.go.id).
  - Mintakan persetujuan Pakta Integritas Kepatuhan UU PDP No. 27/2022 (cukup balas: `SETUJU`).
  - Kirimkan notifikasi persetujuan preview ke Administrator `085717223889`.

### Fase 3: Engine Canvas Viewer Terproteksi (*Secure View-Only Canvas*)
- Siapkan komponen Canvas Viewer berbasis PDF.js atau modul per-halaman canvas yang menonaktifkan klik kanan, download button, dan print dialog.
- Bubuhi tanda air dinamis transparan (*Dynamic Watermark Overlay*) pada tampilan Canvas:  
  `"PREVIEW TERBATAS KEMENDAGRI — {NAMA} / {NIP} — {WAKTU}"`.

### Fase 4: Integrasi Tombol WhatsApp pada Halaman Pembaca Dokumen
- Tambahkan komponen tombol aksi elegan pada template `/dokumen/{slug}.html`:
  `[💬 Minta Akses Preview Asli via WhatsApp SATRIA]`
- Tautkan dengan URL `wa.me` yang memuat slug dokumen secara otomatis.

### Fase 5: Pengujian & Audit Trail
- Uji alur percakapan dengan akun Administrator `085717223889` (verifikasi instant canvas link).
- Uji alur percakapan dengan nomor non-admin (verifikasi alur verifikasi & OTP/notifikasi admin).
- Pastikan setiap pembukaan preview tercatat ke database audit `storage/admin_data/satria_access.db`.

---

## 3. Acceptance Criteria

- [x] Akun `085717223889` terdaftar dalam whitelist dengan status `SUPER_ADMIN` dan izin `pdf_archive_canvas_preview` aktif.
- [x] Handler SATRIA WhatsApp mengenali permohonan preview naskah berbasis kode `slug`.
- [x] Administrator `085717223889` mendapatkan link Canvas Preview instan tanpa hambatan OTP.
- [x] Canvas Viewer beroperasi dalam mode terproteksi (*view-only*, tanpa opsi unduh eksplisit).
- [x] Pengguna ASN non-admin dipandu melalui alur identifikasi dan pakta integritas UU PDP No. 27/2022.
- [x] Tombol permohonan preview via WhatsApp tersemat rapi di halaman pembaca `/dokumen/{slug}.html`.
- [x] Seluruh riwayat pembukaan preview tercatat di log audit.

---

## 4. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-28 | ACTIVE | agent | TASK-301 diinisiasi atas arahan pemilik, mengaktifkan whitelist untuk akun administrator 085717223889 |
| 2026-10-28 | COMPLETED | agent | Implementasi penuh Fase 1–5: Whitelist & izin `pdf_archive_canvas_preview`/`pdf_archive_approve_request` untuk `085717223889`, handler `intent_pdf_archive_request` di `pdf_archive_concierge.py`, engine `/preview/canvas/{slug}` (`canvas_preview.py`), tombol WhatsApp SATRIA pada 43 berkas `/dokumen/{slug}.html`, populasi 43 PDF di `storage/sumber_pdf/`, dan suite pengujian `tests/test_task301_satria_pdf_concierge.py` (15/15 PASS) |
