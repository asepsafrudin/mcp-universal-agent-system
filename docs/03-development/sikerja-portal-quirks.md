# Kuirks Portal SIKERJA yang Wajib Diingat (temuan 2026-11-29)

**Konteks:** injeksi laporan November 2026 (34 baris) ke `https://sikerja.kemendagri.go.id`.
Semua temuan di bawah **diverifikasi langsung** ke portal, bukan asumsi.

---

## 1. Dropdown "Uraian Tugas" memuat opsi kembar

`<select id="urtug">` pada form *Tambah Data Kinerja* berisi **9 opsi** (+ placeholder).
Dua di antaranya bertekst **100% identik**, hanya beda nomor tampilan dan ID:

| Nomor | `value` | Teks |
|---:|---|---|
| 2 | `757022` | Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan |
| 8 | `757016` | (teks sama persis) |

- Tidak ada `optgroup`, tidak ada AJAX saat `change`, tidak ada field pembeda → **portal tidak
  menyediakan informasi untuk memilih**; ini duplikasi data induk di sisi SIKERJA.
- **Keputusan pemilik data: pakai `757022`**, dicatat di
  `config/sikerja/taksonomi-skp.json` → `pemetaan_uraian_tugas.peta`.
- Pengait runtime: `core.skp.load_peta_uraian()` + `choose_option(..., peta=...)`.
  Bila `value` hasil keputusan tidak ada di dropdown → tetap `UnmappedTaskError` (fail-closed).
- Dampak bila belum ditangani: skor seri 0.9831 vs 0.9831 (margin < `MIN_MARGIN` 0.02) →
  seluruh baris "Memeriksa, mengagendakan…" berstatus `SKIP_UNMAPPED`.

## 2. Endpoint simpan yang sebenarnya

Tombol **Simpan** (`#btn_save`) mengirim:

```
POST https://sikerja.kemendagri.go.id/transaksi/add_pekerjaan_without_file/
     data: data_sender{urtug, flag_urtug, tgl_mulai_raw, tgl_selesai_raw,
                       jam_mulai, jam_selesai, ket_pekerjaan, kuantitas}
     respons: JSON, obj.status == 1 → diterima
```

- Kode lama hanya menunggu `POST /transaksi/home2/add` → **tidak pernah cocok** → tunggu 60 s →
  status `FAILED` padahal data **sudah tersimpan**.
- Perbaikan: `core/portal.py` → `SAVE_PATHS` (dua endpoint) + dukungan `status` bertipe **int**
  pada `classify_save_response`.
- Catatan: setelah respons sukses, portal memanggil `POST /transaksi/refresh_data/0/counter_proses`
  dan berpindah tampilan ke tab *Tahap Belum diperiksa* (bukan form kosong).

## 3. Apostrof `'` pada keterangan memicu HTTP 500

- Baris yang memuat apostrof (`Jum'at`) **gagal 2×** dengan `HTTP 500`, sementara slot tanggalnya
  kosong (bukan konflik duplikat). Baris yang memuat kutip ganda `"` **berhasil**.
- Kesimpulan: server tidak meng-escape apostrof pada `ket_pekerjaan` → error SQL.
- **Aturan: jangan pernah mengirim apostrof `'` di kolom keterangan.** Gunakan `Jumat`
  (atau kutip tipografis `’` bila harus tampil).
- Karena `workspace/sikerja_kemendagri/data/` **di-gitignore**, perbaikan manual pada
  `data/november.json` **tidak** terbawa commit. **Saat meregenerasi dataset** lewat
  `scripts/sikerja/build_laporan_dataset.py`, wajib menormalkan apostrof sebelum injeksi
  (perbaikan 2026-11-29: `Jum'at → Jumat`, `jum'at → jumat` pada baris 20-11-2026).

## 4. Konsekuensi desain yang sudah benar (jangan diubah)

| Perilaku | Alasan |
|---|---|
| `SKIP_UNMAPPED` saat ambigu | lebih baik tidak mengirim daripada salah atribusi |
| `INJECTED` bukan sukses | sukses hanya bila terbukti lewat sapuan ulang (`VERIFIED`) |
| `--retry-unverified 0` bawaan | mencegah loop injeksi |
| Daemon fraktur `missing` dihitung sekali | daftar tidak berubah di tengah loop |

## 5. Bukti

- `storage/reports/sikerja-november-2026-injeksi.md` (§1–§10) — kronologi & hasil akhir.
- `storage/reports/sikerja-november-2026-dropdown-uraian.json` — isi dropdown + skor.
- `storage/reports/sikerja-dropdown-pembeda.json` — uji tanpa pembeda (optgroup/AJAX).
- `storage/reports/sikerja-portal-20nov.json` — bukti slot 20 Nov kosong.
- Log: `logs/sikerja/live-20261129T2040.log`, `live2-*`, `live3-bar25.log`, `live4-bar25-fixed.log`.
