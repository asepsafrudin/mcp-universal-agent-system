---
name: ula-operations
description: >-
  Standar Operasional Prosedur (SOP) operasional Unit Layanan Administrasi
  (ULA) Ditjen Bina Bangda: registrasi intake non-SRIKANDI, ekstraksi metadata
  PDF, monitoring SLA 3 hari, reminder terkontrol HITL, dan rekapitulasi harian.
---

# SOP Operasional Petugas ULA Ditjen Bina Bangda

Panduan kerja bagi AI Agent dan Pegawai Loket ULA dalam menjalankan tata kelola administrasi persuratan dan disposisi berdampingan dengan sistem SRIKANDI.

---

## 1. Alur Penerimaan Surat Masuk Non-SRIKANDI (Intake)

Saat ada naskah fisik diserahkan di loket atau dikirimkan via kurir/WhatsApp:

1. **Pemeriksaan Dokumen Fisik / PDF**:
   - Jika berkas PDF tersedia (hasil scan loket / file kiriman), simpan di `storage/ula_discovery/attachments/`.
2. **Eksekusi Perkakas `ula_register_intake`**:
   - Panggil `ula_register_intake` dengan parameter:
     - `kanal_asal`: `FISIK_LOKET`, `KURIR`, atau `WHATSAPP`
     - `pengirim`: nama instansi pengirim (dapat diisi `-` jika lampiran PDF memuat kop surat resmi)
     - `perihal`: isi ringkas surat (dapat diisi `-` jika lampiran PDF memuat perihal jelas)
     - `lampiran_path`: jalur absolut berkas PDF
     - `unit_tujuan`: unit kerja di Ditjen Bina Bangda (misal `DIT_SUPD_II` atau `SUBDIT_PUU`)
3. **Penyampaian Nomor Resi**:
   - Berikan Nomor Resi Sementara kepada pembawa berkas / kurir sebagai bukti tanda terima sah ULA.

---

## 2. Pemeriksaan Pra-Kirim Naskah (Validasi Klasifikasi)

Sebelum naskah dinas diteruskan ke pimpinan atau diunggah ke SRIKANDI:

1. Panggil `ula_check_klasifikasi_dan_pra_kirim` dengan:
   - `jenis_naskah`: `SURAT_DINAS` atau `NOTA_DINAS`
   - `kode_klasifikasi`: kode arsip (Permendagri 83/2022)
   - `daftar_lampiran`: berkas lampiran yang wajib disertakan
2. Jika ditemukan anomali (`checklist_lolos: false`), laporkan ke unit pengolah untuk perbaikan sebelum diunggah ke SRIKANDI guna menghindari penolakan (*retur*).

---

## 3. Pemantauan SLA Disposisi & Pengingat Terkontrol (HITL)

1. **Pemantauan Rutin**:
   - Panggil `ula_track_disposisi_sla(status_sla="MENDEKATI_SLA")` atau `status_sla="LEWAT_SLA"`.
   - Standar SLA tindak lanjut disposisi adalah **3 hari kerja (72 jam)**.
2. **Penyusunan Pengingat**:
   - Panggil `ula_dispatch_sla_reminder` dengan `approved_by_operator=False` untuk menghasilkan draf pengingat.
3. **Persetujuan Manusia (HITL Invariant)**:
   - Tampilkan draf pesan pengingat kepada operator / pimpinan ULA.
   - Panggil ulang dengan `approved_by_operator=True` HANYA setelah mendapatkan persetujuan eksplisit.

---

## 4. Rekapitulasi Harian Operasional ULA

Pada akhir jam kerja atau saat pimpinan meminta laporan:
1. Panggil `ula_generate_daily_rekap(format_keluaran="MARKDOWN")`.
2. Sajikan tabel ringkasan angka berkas masuk, berkas pending sync SRIKANDI, dan kepatuhan SLA unit.
