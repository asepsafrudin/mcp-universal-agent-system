# Format Nota Dinas Laporan (terukur)

Sumber acuan: `contoh format laporan kegiatan.docx` (OneDrive PUU Bangda) dan hasil
pengukuran XML pada 3 Desember 2026. Semua nilai di bawah adalah hasil ukur, bukan
perkiraan.

## Halaman

| Properti | Nilai |
|---|---|
| Ukuran | A4, 21,0 × 29,7 cm (EMU 7.560.310 × 10.692.130) |
| Margin kiri | 2,5 cm (900.430 EMU) |
| Margin kanan | 2,0 cm (720.090 EMU) |
| Margin atas | 2,0 cm (720.090 EMU) |
| Margin bawah | 1,5 cm (540.385 EMU) |
| Header/footer | kosong, tanpa kop |

## Tipografi

| Elemen | Nilai |
|---|---|
| Font seluruh teks | Arial |
| Ukuran isi | 12 pt |
| Judul `NOTA DINAS` | Arial 12 pt, rata tengah, tidak tebal |
| Spasi paragraf | 6 pt sebelum dan sesudah |
| Perataan isi | justify |
| Teks tebal | tidak dipakai sama sekali |
| Nomor dan tanggal pada tabel | Courier New (mempertahankan template) |

## Tabel identitas

Delapan baris, tiga kolom, borderless, rata tengah halaman.

| Baris | Kolom 1 | Kolom 2 | Kolom 3 |
|---|---|---|---|
| 1 | Kepada | : | Yth. … |
| 2 | Dari | : | jabatan penyusun |
| 3 | Tembusan | : | … |
| 4 | Nomor | : | kode/……/PUU |
| 5 | Tanggal | : | tanggal laporan |
| 6 | Sifat | : | Segera |
| 7 | Lampiran | : | - |
| 8 | Hal | : | Laporan … |

Lebar kolom (EMU): 1.248.410 / 187.325 / 4.607.560.

## Penomoran

| Tingkat | numId template | Format | Contoh |
|---|---|---|---|
| Butir utama | 26 | decimal `%1.` | `1.`, `2.` |
| Sub-butir huruf | 30 | lowerLetter `%1.` | `a.`, `b.` |
| Sub-butir kurung | 33 | decimal `%1)` | `1)`, `2)` |

Aturan:
- Butir utama berlanjut lintas blok.
- Sub-butir kurung **mulai ulang dari 1** pada setiap kelompok berurutan.
- Untuk memulai ulang, buat `w:num` baru yang merujuk abstractNum 22 dengan
  `w:lvlOverride/w:startOverride val="1"`.

## Blok tanda tangan

Urutan: `jabatan,` → tiga baris kosong → nama → pangkat → NIP.
Nama berada pada indentasi kiri 4 inci (3.657.600 EMU). Nama, pangkat, dan NIP
diisi dari master metadata pejabat; bila belum tersedia, gunakan `…`.

## Struktur badan

1. Lima paragraf kosong di awal (mempertahankan posisi template).
2. Judul `NOTA DINAS`.
3. Tabel identitas.
4. Satu paragraf kosong.
5. Paragraf pembuka.
6. Blok isi.
7. Dua paragraf kosong.
8. Paragraf penutup.
9. Blok tanda tangan.

## Larangan

- Jangan menambah kop, nomor surat pada badan, tembusan di luar tabel, atau lampiran
  yang tidak ada.
- Jangan memakai `...` (tiga titik ASCII) untuk tanda tangan; gunakan `…` (U+2026).
- Jangan memakai `TODO`, `TBD`, `XXX`, atau `Lorem ipsum`.
- Jangan mengubah ukuran halaman, margin, atau jumlah tabel.
- Jangan menebalkan judul atau label.
