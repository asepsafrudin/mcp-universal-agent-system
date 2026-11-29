# Taksonomi Uraian Tugas SIKERJA (Pedoman Konteks)

**Versi:** 1.0.0 · **Disetujui:** 2026-11-29 · **Manifest mesin:** `config/sikerja/taksonomi-skp.json`

Dokumen ini adalah padanan manusia dari manifest JSON. Sumber kebenaran teks opsi tetap
`DAFTAR_TUGAS` pada `workspace/sikerja_kemendagri/groq_logbook_processor.py`; manifest
**tidak boleh** mengubah teks, hanya memberi makna, cakupan, dan kata kunci.

---

## 1. Tabel 8 opsi (teks resmi + perluasan makna)

| No | Uraian Tugas (resmi) | Kategori taksonomi | Cakupan utama | Kata kunci |
|---:|---|---|---|---|
| 1 | Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan | Tata Usaha / Korespondensi | surat masuk, undangan, ND, disposisi, arsip digital | periksa; agenda; simpan; arsip; disposisi |
| 2 | Menyusun laporan operasional yang meliputi kinerja, pengeluaran, dan pencapaian tujuan | Penyusunan Laporan | laporan periodik, LAKIP/LKj, realisasi anggaran, ND laporan | susun laporan; kinerja; anggaran; capaian |
| 3 | Mengumpulkan, menganalisis, dan mengevaluasi data pelayanan operasional sesuai prosedur untuk menyusun laporan | Analisis & Evaluasi Data | data capaian layanan, hasil rapat kerja, evaluasi program | kumpul; analisis; evaluasi; validasi |
| 4 | Meminta data dan informasi terkait program/rencana dan kegiatan | Koordinasi & Permintaan Data | surat permintaan data, klarifikasi, konfirmasi jadwal | minta data; klarifikasi; konfirmasi |
| 5 | Menentukan teknis penyusunan laporan pelaksanaan tugas | Perencanaan Teknis Laporan | rapat teknis, outline, template, arahan teknis | tentukan teknis; sistematika; outline |
| 6 | Melakukan tata kelola layanan teknis sesuai dengan prosedur dan ketentuan yang berlaku | Layanan Teknis / Fasilitasi | fasilitasi rembuk, pendampingan, layanan konsultasi | tata kelola; layanan teknis; SOP; fasilitasi |
| 7 | Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan | Tugas Kedinasan Tambahan (Tertulis) | surat tugas, surat keluar, ND penugasan, penyampaian dokumen | tugas tambahan; surat tugas; penugasan |
| 8 | Melaksanakan tugas kedinasan lain sesuai perintah pimpinan | Tugas Kedinasan Tambahan (Lisan) | perintah lisan, tugas mendadak, representasi tanpa naskah | lisan; perintah pimpinan; insidental |

## 2. Aturan penentuan (urutan prioritas)

1. **Jenis naskah** → opsi default (`undangan`/`surat_masuk` → 1; `laporan_rapat` → 2; `surat` → 7).
2. **Bukti kehadiran** (daftar hadir / laporan) → boleh naik ke opsi 3.
3. **Kata kunci isi** → hanya untuk override yang terdaftar (`rembuk`/`fasilitasi`/`pendampingan` → 6).
4. Opsi 4, 5, 8 **wajib bukti eksplisit**; bila tidak ada → jangan dipakai.

## 3. Konvensi yang perlu diingat (bukan teks resmi)

- Opsi 7 pada dropdown memuat "…baik secara tertulis maupun lisan". Pembedaan **7 = tertulis**
  dan **8 = lisan** adalah konvensi kerja pemilik data, bukan kutipan dropdown.
- Opsi 2 mulai dipakai **November 2026** (penyusunan laporan dihitung sebagai pekerjaan).
  Pada September–Oktober 2026 opsi ini tidak dipakai — jangan dianggap anomali.
- Praktik historis: **2 baris per hari kerja** (PAGI 08:00–12:00, SIANG 13:00–16:00),
  tanpa akhir pekan. Jam acara tidak dipakai mentah; acara di-*slot* ke blok.

## 4. Uji yang menjaga taksonomi

`tests/test_sikerja_taksonomi.py` menegakkan:

1. Setiap `teks_kanonik` **identik** dengan `DAFTAR_TUGAS` (mencegah drift).
2. Setiap `no` 1–8 ada tepat satu kali.
3. Setiap `jenis_naskah` di `pemetaan_default` menunjuk opsi yang ada.
4. Opsi pada `override` ada dalam daftar.
5. `maks_baris_per_hari` = 2 dan blok kerja berakhir 16:00.

## 5. Rujukan

- `storage/reports/sikerja-november-2026-rekonsiliasi.md` — hasil penerapan pada data November.
- `.agents/skills/sikerja-automation/SKILL.md` — SOP pipeline.
- `workspace/sikerja_kemendagri/core/skp.py` — pencocokan fail-closed saat injeksi.

---

## 6. Mekanisme pipeline yang memakai taksonomi (2026-11-29)

| Mekanisme | Berkas kontrol | Perilaku |
|---|---|---|
| `pemetaan_default` | `taksonomi-skp.json` | `undangan`/`surat_masuk` → opsi 1 · `laporan_rapat` → 2 · `surat` → 7 |
| `override` | idem | `rembuk`/`pendampingan teknis` → 6; hanya untuk jenis naskah terdaftar |
| Blok kerja | `aturan.blok_kerja` | 2 baris/hari kerja: PAGI 08.00–12.00, SIANG 13.00–16.00 |
| `dokumentasi_saja` | `pilihan-slot.json` | Undangan yang **tidak dihadiri**: 1 baris, opsi 1, tanggal dokumen |
| `jam_per_hari` | `pilihan-slot.json` | Override jam per hari (mis. Lampiran II jadwal: 25 Nov 13.00, 26 Nov 08.00) |
| `tambahan_acara` | `pilihan-slot.json` | Kegiatan dari keputusan pemilik data (`lokasi: keputusan pemilik data`) |
| `pilihan` | `pilihan-slot.json` | Memenangkan blok yang diperebutkan; penanda berupa potongan uraian (tahan-ID) |
| Status draf | otomatis | Nomor memuat `XXX` → `status_dokumen=draf`; E menulis "berdasarkan dokumen draf", lampiran tidak diambil |
| Substansi | otomatis | Klausa `Dalam rangka`/`Sehubungan dengan`/`Menindaklanjuti` dari body surat; berhenti di penanda penutup; dipotong pada batas kata |
| Tanpa slot | `tanpa-slot.json` | Kelebihan kegiatan **dipisahkan**, tidak dibuang diam-diam |

**Urutan penentuan kolom A:** jenis naskah → override terdaftar → (fallback) opsi 7.
Kolom E = template opsi + `sebagai {peran}` (bila ditetapkan) + rujukan nomor/unit.

## 7. Override saat dropdown memuat opsi kembar (2026-11-29)

**Fakta lapangan:** dropdown `#urtug` pada form *Tambah Data Kinerja* memuat **9 opsi**, dan
dua di antaranya bertekst **100% identik** (hanya berbeda nomor tampilan):

| Nomor | `value` | Teks |
|---:|---|---|
| 2 | `757022` | Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan |
| 8 | `757016` | (teks sama persis) |

Tidak ada `optgroup`, tidak ada AJAX saat `change`, dan tidak ada field pembeda — jadi portal
**tidak menyediakan** informasi untuk memilih di antara keduanya. Akibatnya `choose_option`
menolak memilih (skor seri 0.9831 vs 0.9831 < `MIN_MARGIN` 0.02) dan baris berstatus
`SKIP_UNMAPPED`.

**Keputusan pemilik data (2026-11-29): pakai `value=757022`**, dicatat di manifest:

```json
"pemetaan_uraian_tugas": {
  "peta": [
    { "teks_uraian": "Memeriksa, mengagendakan, …", "value": "757022", "value_kembar": "757016" }
  ]
}
```

**Cara kerja:** `core.skp.load_peta_uraian()` membaca blok itu (di-cache per `mtime`), lalu
`choose_option(uraian, options, min_score, peta=None)` memakai `peta` bila `None`.
Bila teks uraian cocok tetapi `value` hasil keputusan **tidak ada** di dropdown, pemilihan tetap
**gagal keras** (`UnmappedTaskError`) — tidak ada fallback ke opsi lain.

Dijaga oleh 4 tes di `tests/test_sikerja_core_match_state_skp.py`:
override menang saat opsi kembar · `value` hilang tetap fail-closed · peta kosong tetap ambigu ·
peta manifest resmi konsisten dengan teks kanonik.

> Catatan: penyelesaian paling bersih jangka panjang adalah menghapus duplikat baris uraian di
> portal (butuh hak administrator). Selama belum bisa, override ini yang menjaga determinisme.

