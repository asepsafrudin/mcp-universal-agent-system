# 15-mcp-ula-srikandi-disposisi-roadmap — Roadmap Otomasi Input SRIKANDI & Cetak Lembar Disposisi

> **Dokumen Rancangan Arsitektur Masa Depan (ADR / Proposal)**  
> **Status**: Draf Terbuka / Rencana Implementasi Masa Depan  
> **Komponen Terkait**: `servers/ula`, `servers/office`, `core/mcp-unified/core/browser/srikandi/`, `storage/ula_discovery/`  
> **Tanggal**: 17 November 2026  

---

## 1. Latar Belakang & Urgensi

Berdasarkan hasil penemuan SOP lapangan di Unit Layanan Administrasi (ULA) Ditjen Bina Pembangunan Daerah ([`workspace/ula-sop-discovery`](file:///home/aseps/MCP/workspace/ula-sop-discovery)), terdapat dua titik perlambatan manual yang memerlukan otomasi cerdas:

1. **Jeda Waktu Input Berkas Non-SRIKANDI ke SRIKANDI**:  
   Surat yang tiba melalui loket fisik, kurir pos, atau WhatsApp langsung diberikan tanda terima/resi sementara oleh petugas ULA (`ula_register_intake`). Namun, petugas loket harus mengetik ulang seluruh metadata tersebut (nomor, pengirim, tanggal, isi ringkas) ke aplikasi web SRIKANDI.
2. **Pencetakan Lembar Disposisi Fisik/Digital**:  
   Ketika surat masuk memerlukan arahan fisik pimpinan (Dirjen/Sesditjen/Direktur), petugas mencetak "Lembar Disposisi" manual dengan mengetik ulang identitas surat dan menempelkannya pada map berkas.

---

## 2. Batas Tanggung Jawab Arsitektural (*Separation of Concerns*)

Pertanyaan kunci arsitektur: **"Apakah fitur ini ranah `servers/office` atau `servers/ula`?"**

### 2.1 Otomasi Input ke SRIKANDI ➔ **Murni Ranah `servers/ula`**
- **Mengapa bukan `servers/office`**: `servers/office` didesain murni sebagai pustaka dokumen perkantoran (DOCX, XLSX, PDF) tanpa dependensi ke sistem persuratan eksternal atau sesi browser.
- **Mengapa di `servers/ula`**: ULA adalah pemilik alur kerja (*business workflow owner*) untuk penerimaan dan penyaluran naskah. Perubahan status tiket dari `PENDING_SRIKANDI_UPLOAD` menjadi `SYNCED_TO_SRIKANDI` adalah siklus hidup tiket intake ULA.
- **Mekanisme Eksekusi**: `servers/ula` memanfaatkan crawler/session manager yang sudah ada di `core/mcp-unified/core/browser/srikandi/auth_manager.py` untuk menginjeksi data registrasi naskah masuk.

### 2.2 Otomasi Cetak Lembar Disposisi ➔ **Pola Komposisi (`servers/ula` ➔ `servers/office`)**
Lembar Disposisi menggabungkan dua kebutuhan yang berbeda:
1. **Data & Alur Bisnis (Milik `servers/ula`)**:
   - Siapa pengirim surat, nomor agenda ULA/SRIKANDI, tanggal naskah, dan derajat urgensi.
   - Pilihan checklist arahan pejabat (misal: *"Tindak lanjuti sesuai ketentuan"*, *"Siapkan bahan telaah/tanggapan"*, *"Koordinasikan dengan subdit terkait"*).
   - Daftar tujuan disposisi (Direktorat SUPD I s/d IV, Sekretariat, atau Subdit teknis).
2. **Format & Rendering Visual (Milik `servers/office`)**:
   - Struktur layout dokumen resmi (Kop Surat Kementerian, tabel checklist arahan, kotak paraf pimpinan, margin standar A4/F4).
   - Penggantian tag template DOCX dan konversi ke PDF siap cetak.

```
┌─────────────────────────────────────────────────────────────┐
│                       Klien / Agen AI                       │
└──────────────────────────────┬──────────────────────────────┘
                               │ Panggil ula_generate_lembar_disposisi
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                    SERVERS/ULA (Port 8018)                  │
│  • Mengambil tiket intake / data surat dari SQLite          │
│  • Menyusun payload struktur disposisi & checklist arahan   │
│  • Menentukan template resmi yang sesuai                    │
└──────────────────────────────┬──────────────────────────────┘
                               │ Delegasi payload render
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                   SERVERS/OFFICE (Port 8017)                │
│  • render_docx_template (isi variabel tabel & checklist)    │
│  • convert_to_pdf (menghasilkan PDF presisi siap cetak)     │
│  • Tanda tangan unduhan aman (HMAC signer)                  │
└──────────────────────────────┬──────────────────────────────┘
                               │ Berkas PDF siap cetak
                               ▼
┌─────────────────────────────────────────────────────────────┐
│           storage/naskah_dinas_output/lembar_disposisi_*.pdf │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Spesifikasi Rancangan Perkakas Masa Depan

### 3.1 Perkakas Otomasi SRIKANDI (`servers/ula`)

#### `ula_sync_to_srikandi`
- **Tujuan**: Mendaftarkan data tiket intake non-SRIKANDI ke aplikasi SRIKANDI secara otomatis.
- **Parameter**:
  - `intake_id` (string, wajib): ID tiket intake yang masih berstatus `PENDING_SRIKANDI_UPLOAD`.
  - `akun_operator` (string, opsional): Profil akun operator loket yang digunakan untuk login ke SRIKANDI.
  - `mode_eksekusi` (string, default: `DRAFT_ONLY`):
    - `DRAFT_ONLY`: Mengisi formulir hingga draf surat masuk tanpa submit final (wajib verifikasi manusia).
    - `SUBMIT_FINAL`: Mengirimkan data hingga mendapatkan Nomor Agenda resmi SRIKANDI.
- **Keluaran**:
  - `status`: `SUCCESS` / `PENDING_VERIFIKASI` / `FAILED`.
  - `nomor_agenda_srikandi`: Nomor agenda resmi nasional.
  - `screenshot_bukti_path`: Tangkapan layar bukti pengisian formulir di SRIKANDI.

---

### 3.2 Perkakas Lembar Disposisi (`servers/ula` & `servers/office`)

#### A. Sisi `servers/ula`: `ula_generate_lembar_disposisi`
- **Tujuan**: Menghimpun seluruh atribut surat dan arahan pimpinan untuk dibuatkan berkas fisik lembar disposisi.
- **Parameter**:
  - `intake_or_agenda_id` (string, wajib): Rujukan tiket intake atau nomor agenda surat.
  - `pejabat_pendisposisi` (string, wajib): `DIRJEN_BINA_BANGDA`, `SESDITJEN`, atau `DIREKTUR_SUPD_II`.
  - `tujuan_unit` (array string, wajib): Daftar kode unit tujuan (misal: `["SUBDIT_PUU", "SUPD_II"]`).
  - `arahan_disposisi` (array string, opsional): Pilihan checklist arahan standar (misal: `["Tindak lanjuti", "Hadir mewakili", "Siapkan tanggapan tertulis"]`).
  - `catatan_khusus` (string, opsional): Teks bebas catatan arahan langsung pimpinan.
  - `tingkat_keamanan` (string, default: `BIASA`): `BIASA`, `RAHASIA`, `SANGAT_RAHASIA`.
  - `batas_waktu_tindak_lanjut` (string, opsional): Tanggal atau batas SLA tindak lanjut.
- **Alur Internal**:
  1. Ambil rekaman dari database `ula_intake_records`.
  2. Susun kamus variabel disposisi:
     ```json
     {
       "nomor_agenda": "042/AGD/XI/2026",
       "tanggal_terima": "17 November 2026",
       "nomor_surat": "050.13/1234/Bappeda",
       "pengirim": "Bappeda Provinsi Jawa Barat",
       "perihal": "Permohonan Asistensi Ranperda",
       "checklist_arahan": ["Tindak lanjuti", "Koordinasikan"],
       "tujuan_disposisi": ["Direktorat SUPD II", "Subdit PUU"],
       "catatan": "Pelajari klausul pasal 14 terkait kewenangan provinsi."
     }
     ```
  3. Panggil fungsi render `servers/office` dan simpan hasil PDF ke `storage/ula_discovery/attachments/` atau `storage/naskah_dinas_output/`.

#### B. Sisi `servers/office`: Template `lembar_disposisi_bangda.docx`
- Ditempatkan di: `storage/admin_data/templates/lembar_disposisi_bangda.docx`
- Memuat tag jinja2 / docx-template resmi sesuai Permendagri Tata Naskah Dinas:
  - `{{ nomor_agenda }}`
  - `{{ tanggal_terima }}`
  - `{{ pengirim }}`
  - `{{ perihal }}`
  - Looping kotak centang unit tujuan `{{ tujuan_disposisi }}`
  - Looping kotak centang arahan `{{ checklist_arahan }}`
  - Kolom paraf & tanda tangan pimpinan

---

## 4. Keamanan & Kebijakan Human-in-the-Loop (HITL)

1. **Prinsip Draf Terlebih Dahulu (*Draft-First Principle*)**:
   Otomasi pengisian ke SRIKANDI tidak boleh melakukan *final submit* secara otonom tanpa adanya persetujuan operator loket, untuk mencegah salah kamar distribusi surat.
2. **Isolasi Kredensial**:
   Kredensial akun SRIKANDI disimpan terenkripsi di `storage/admin_data/srikandi_accounts.json` dan tidak pernah diekspos melalui argumen perkakas MCP.
3. **Penyimpanan Berkas Terisolasi (*Storage Isolation*)**:
   Seluruh berkas lembar disposisi yang dihasilkan disimpan di direktori `storage/` dan dapat diunduh melalui endpoint terproteksi HMAC di `servers/office` (`/files/{filename}?exp=...&sig=...`).

---

## 5. Rencana Tahapan Implementasi

| Fase | Target Pekerjaan | Komponen |
| :--- | :--- | :--- |
| **Fase 3 (Masa Depan)** | Pembuatan template resmi `lembar_disposisi_bangda.docx` dan integrasi fungsi render disposisi via `servers/ula` memanggil `servers/office`. | `servers/ula`, `servers/office` |
| **Fase 4 (Masa Depan)** | Implementasi `ula_sync_to_srikandi` memanfaatkan Playwright runner terpusat untuk bridging otomatis data intake ke SRIKANDI. | `servers/ula`, `core/browser/srikandi` |
