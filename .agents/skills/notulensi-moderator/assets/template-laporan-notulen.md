# Template Laporan Notulen

> Salin berkas ini ke `storage/reports/notulensi/<slug>/LAPORAN.md`, lalu isi.
> Hapus blok kutipan ini sebelum diserahkan. Jangan biarkan bagian kosong:
> tulis "tidak ada" atau `[konfirmasi: ...]` (tanpa elipsis).

## 1. Ringkasan

| Butir | Keterangan |
|---|---|
| Judul notulen | |
| Hari dan tanggal | |
| Waktu | |
| Tempat | |
| Surat undangan | |
| Jumlah agenda | |
| Jumlah halaman DOCX | |
| Jumlah halaman PDF | |
| Mesin PDF | wordcraft / libreoffice / tidak dihasilkan |
| Jumlah kata | |
| Tabel | |
| Field `[konfirmasi: ...]` | |

## 2. Jejak bukti

Rincian per pernyataan ada di `bukti-fakta.md`. Ringkas di sini:

| Field / pernyataan | Berkas | Halaman/slide |
|---|---|---|
| Judul rapat | | |
| Hari dan tanggal | | |
| Waktu | | |
| Surat undangan | | |
| Ketua / Pencatat / Peserta | | |
| Acara 1 s.d. n | | |
| Kegiatan 1 s.d. n | | |

## 3. Daftar konfirmasi yang masih terbuka

| No | Field / bagian | Yang perlu dikonfirmasi |
|---|---|---|
| 1 | | |

Sebutkan juga field yang sengaja dikosongkan untuk diisi manual (mis. garis
titik-titik nama moderator).

## 4. Asumsi dan ketidaksesuaian

| No | Asumsi / ketidaksesuaian | Alasan |
|---|---|---|
| 1 | | |

Bila jadwal undangan dan slide bahan menyebut penyampai berbeda, tuliskan pada
tabel ini dan jangan mengganti nama pada dokumen.

## 5. Hasil validator

```
$ .venv/bin/python .agents/skills/notulensi-moderator/scripts/build_notulensi.py \
    --spec <spesifikasi.json> --out <notulen.docx> --pdf --pratinjau --info
✅ Format sesuai: tidak ada temuan.

$ .venv/bin/python .agents/skills/notulensi-moderator/scripts/build_notulensi.py \
    --check <notulen.docx>
✅ Format sesuai: tidak ada temuan.
```

| Pemeriksaan | Hasil |
|---|---|
| Jumlah tabel dan baris | |
| Run tebal (`<w:b/>`) | 0 |
| Elipsis `..`, `TODO`, `XXX`, `TBD` | 0 |
| Sapaan Bapak/Ibu/Saudara/Sdr. | 0 |
| Spasi ganda | 0 |
| Halaman terakhir tidak kosong | ya / tidak |
| Blok `MODERATOR` utuh satu halaman | ya / tidak |

## 6. Jalur artefak

| Artefak | Jalur |
|---|---|
| Spesifikasi JSON | |
| DOCX | |
| PDF | |
| Pratinjau PNG | |
| Catatan bukti | |
| Laporan ini | |

Catat bila hasil disalin ke folder sumber: tujuan, jumlah berkas, dan bukti
checksum (mis. "10/10 identik, 0 ditimpa").
