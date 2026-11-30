# Referensi Format — Notulen Sidang/Rapat (Format Moderator)

> **Berkas otoritatif:** `contoh format notulensi.docx` — OneDrive
> `PUU BANGDA/PUU 2026/Desember/notulensi moderator/` (author dokumen: `puu bangda`,
> terakhir dimodifikasi 24 September 2026).
> **Diekstrak:** 30 November 2026 dari `word/document.xml`, `word/styles.xml`,
> `word/numbering.xml` menggunakan `python-docx` + pembacaan XML langsung.
> **Status konversi:** DOCX contoh = 5 halaman saat dirender LibreOffice
> (bagian Kegiatan sangat panjang). Format di bawah adalah hasil ukur, bukan tafsiran.

Semua ukuran ditulis dalam **twips** (1 pt = 20 twips; 1 cm ≈ 567 twips) agar dapat
dibandingkan langsung dengan XML.

---

## 1. Halaman (Section)

| Properti | Nilai XML | Konversi |
|---|---|---|
| `w:pgSz w:w` | 11906 | 21,0 cm |
| `w:pgSz w:h` | 16838 | 29,7 cm (A4) |
| `w:pgMar w:top` | 1134 | 2,0 cm |
| `w:pgMar w:bottom` | 1701 | 3,0 cm |
| `w:pgMar w:left` | 1412 | 2,49 cm |
| `w:pgMar w:right` | 1134 | 2,0 cm |
| `w:pgMar w:header` / `w:footer` | 720 / 720 | 1,27 cm |
| `w:pgNumType w:start` | 1 | penomoran mulai halaman 1 |

Lebar area teks = 11906 − 1412 − 1134 = **9360 twips** (16,51 cm).

---

## 2. Tipografi

| Aspek | Nilai |
|---|---|
| Font | **Arial** pada seluruh run (`w:rFonts ascii/hAnsi/cs`) |
| Ukuran | **11 pt** (`w:sz=22`) — tidak ada run 12 pt di dokumen contoh |
| Tebal/miring/garis bawah | **Tidak dipakai sama sekali** (`<w:b/>` = 0 kemunculan) |
| Perataan | `justify` (`w:jc=both`), kecuali judul & blok tanda tangan = `center` |
| Bahasa | `id-ID` (`w:lang w:val="id-ID"` pada sebagian run) |
| Spasi paragraf sel identitas | sebelum & sesudah **3 pt** (`w:before/after=60`) |
| Spasi judul & heading | sebelum & sesudah **6 pt** (`w:before/after=120`) |
| Spasi paragraf sel kegiatan | tidak diset (0) |
| Spasi baris | *single* (`w:line=240 auto`), grid dokumen `w:linePitch=326` |

---

## 3. Urutan Elemen Dokumen

Hasil pembacaan urutan `w:body` pada berkas contoh:

| # | Elemen | Keterangan |
|---|---|---|
| 1 | Paragraf `NOTULEN` | center, 6 pt sebelum/sesudah, Arial 11, **tidak tebal** |
| 2 | Paragraf kosong | center, 6 pt |
| 3 | **Tabel A — Identitas** | 5 baris × 3 kolom, borderless |
| 4 | Paragraf `Pimpinan Sidang/Rapat` | justify, 6 pt, **tidak tebal** |
| 5 | **Tabel B — Pimpinan & Peserta** | 4 baris × 3 kolom, borderless |
| 6 | Paragraf kosong | pemisah |
| 7 | **Tabel C — Kegiatan Sidang/Rapat** | 1..n baris × 3 kolom, label diulang |
| 8 | **Tabel D — Tanda Tangan** | 1 baris; hanya kolom ke-3 berisi |
| 9 | Paragraf kosong penutup | 6 pt |

Semua tabel memakai `w:tblStyle w:val="TableGrid"` **tetapi** `w:tblBorders`
ditimpa menjadi `none` (sz 0) untuk keenam sisi → tampak tanpa garis.

---

## 4. Spesifikasi Tabel

### Tabel A — Identitas (5 baris)

`w:tblGrid`: `2547 / 283 / 6517` twips (4,49 cm / 0,50 cm / 11,49 cm).

| Kolom 1 (label) | Kolom 2 | Kolom 3 (nilai) |
|---|---|---|
| `Sidang/Rapat` | `:` | judul rapat |
| `Hari, Tanggal` | `:` | mis. `Selasa, 22 September 2026` |
| `Surat Undangan` | `:` | nomor & tanggal surat undangan (boleh kosong) |
| `Waktu Sidang/Rapat` | `:` | mis. `09.00 WIB s.d. 12.00 WIB` |
| `Acara` | `:` | paragraf agenda; agenda kedua dan seterusnya menjadi butir strip (`-`) |

### Tabel B — Pimpinan & Peserta (4 baris)

`w:tblGrid`: sama dengan Tabel A (`2547 / 283 / 6517`).

| Kolom 1 | Kolom 2 | Kolom 3 |
|---|---|---|
| `Ketua` | `:` | jabatan ketua sidang |
| `Sekretaris` | `:` | boleh kosong |
| `Pencatat` | `:` | nama + unit kerja pencatat |
| `Peserta Sidang/Rapat` | `:` | satu paragraf per peserta, diakhiri `;` (kecuali terakhir) |

Peserta pada contoh memakai indentasi kiri **200025 EMU ≈ 315 twips** dan penomoran
otomatis `1.`, `2.`, … .

> **Catatan penyimpangan kecil:** pada contoh, tabel identitas memakai margin sel kiri
> 0 (label mulai tepat di margin halaman), sedangkan tabel pimpinan memakai margin sel
> bawaan 108 twips. Generator memakai margin sel bawaan secara seragam agar kolom label
> seluruh tabel rata satu garis (selisih ±0,19 cm dari contoh).

### Tabel C — Kegiatan Sidang/Rapat

`w:tblGrid`: `2689 / 283 / 6375` twips (4,74 cm / 0,50 cm / 11,24 cm).
Label `Kegiatan Sidang/Rapat` **diulang pada setiap baris** (contoh: 3 baris untuk
PUG, TPID, dan LSDP). Satu baris juga sah bila pembahasan tidak terlalu panjang.

Isi kolom ke-3 adalah campuran:

1. **Paragraf naratif** — `justify`, tanpa indentasi.
2. **Sub-judul naratif** (mis. `Pembahasan Permasalahan dan Tantangan Pelaksanaan
   Program di Daerah`) — paragraf biasa, **bukan tebal**, tanpa nomor.
3. **Daftar bernomor** — `decimal` (`1.`), `lowerLetter` (`a.`), atau `bullet` (`-`)
   dengan indentasi menggantung.

### Tabel D — Tanda Tangan

`w:tblGrid`: `2689 / 283 / 6375`. Hanya kolom ke-3 berisi, semua rata tengah:

```text
(kosong)
MODERATOR
(kosong)
(kosong)
(kosong)
(kosong)
(Nama Moderator, S.H.)
```

Bila nama moderator akan diisi manual oleh end user, ganti baris terakhir dengan
garis titik U+2026, mis. `(……………………………………………………)`. Jangan memakai tiga titik ASCII
(`...`) karena memicu temuan audit elipsis, dan jangan memakai `[konfirmasi: ...]`
karena menyisakan teks meta pada dokumen yang akan ditandatangani.

---

## 5. Penomoran (Numbering)

Berkas contoh memakai `word/numbering.xml` dengan banyak `numId` terpisah agar setiap
daftar mulai dari 1. Format level yang dipakai:

| Level | Format | Teks | Indentasi (left / hanging) |
|---|---|---|---|
| 0 | `decimal` | `%1.` | 720 / 360 |
| 0 | `lowerLetter` | `%1.` | 682–720 / 360 |
| 0 | `bullet` | `-` | 720 / 360 |
| 1 | `lowerLetter` / `decimal` | `%2.` | 1440 / 360 |
| 1 | `bullet` | `-` | 1440 / 360 |
| 2 | `lowerRoman` | `%3.` | 2160 / 180 |

Generator memakai definisi setara dengan **satu `abstractNum` unik per daftar**:

| Jenis | Level 0 | Level 1 | Level 2 |
|---|---|---|---|
| `angka` | `decimal` `%1.` | `lowerLetter` `%2.` | `lowerRoman` `%3.` |
| `huruf` | `lowerLetter` `%1.` | `decimal` `%2.` | `lowerRoman` `%3.` |
| `strip` | `bullet` `-` | `bullet` `-` | `bullet` `-` |

> **Mengapa unik per daftar?** Bila dua daftar memakai `abstractNum` yang sama,
> Word/LibreOffice meneruskan penghitung (daftar kedua mulai dari `4.`). Satu
> `abstractNum` per daftar menjamin setiap daftar mulai dari `1.`/`a.`.

---

## 6. Penyimpangan pada Berkas Contoh (sengaja tidak ditiru)

| Temuan pada contoh | Kebijakan skill |
|---|---|
| `Perundang – undangan` (en dash berspasi) | dinormalisasi menjadi `Perundang-undangan` |
| `Direktorat Jendral` | dinormalisasi menjadi `Direktorat Jenderal` |
| `09. 00 WIB s.d 12.00 WIB` | dinormalisasi menjadi `09.00 WIB s.d. 12.00 WIB` |
| Banyak spasi ganda di dalam kalimat | diringkas menjadi satu spasi |
| `Surat Undangan` kosong | field opsional; validator mewajibkan Sidang, Hari, Waktu |
| Sel tanda tangan dapat pecah antar-halaman | generator menandai baris `w:cantSplit` |
| Sub-judul menempel daftar di atasnya | generator memberi jarak 6 pt sebelum sub-judul |

---

## 7. Mesin Render PDF & Pratinjau (Wordcraft → LibreOffice)

Konversi PDF memakai **Wordcraft** (`wordcraft-cli`, engine Rust) sebagai mesin utama
karena lebih cepat, ringan, dan PDF-nya lebih ramping; LibreOffice hanya fallback.

| Metrik (dokumen notulen contoh) | Wordcraft | LibreOffice |
|---|---|---|
| Waktu konversi (wall, termasuk startup) | **0,16 s** | 1,1–1,7 s |
| Waktu layout internal (`layoutMs`) | **3,9–103 ms** | — |
| Ukuran PDF | **23,5 KB** | 45,6 KB |
| Jumlah halaman terdeteksi | 2 | 2 |
| Render PNG untuk audit | `wordcraft-cli render` (~40 ms) | tidak langsung |

Resolusi biner: env `WORDCRAFT_CLI` → `storage/bin/wordcraft-cli` → `PATH`.

```bash
# Konversi + pratinjau + info paginasi (mesin otomatis)
.venv/bin/python .agents/skills/notulensi-moderator/scripts/build_notulensi.py \
  --spec spec.json --out notulen.docx --pdf --pratinjau --info

# Paksa mesin tertentu
... --pdf --pdf-engine wordcraft      # gagal = berhenti (tanpa fallback)
... --pdf --pdf-engine libreoffice    # selalu LibreOffice
```

---

## 8. Cara Memverifikasi Ulang

```bash
# Ekstraksi struktur tabel & properti paragraf dari berkas contoh
python3 - <<'PY'
from docx import Document
d = Document("contoh format notulensi.docx")
for i, t in enumerate(d.tables):
    print(i, len(t.rows), [c.width.twips for c in t.rows[0].cells])
sec = d.sections[0]
print(sec.page_width.twips, sec.page_height.twips, sec.top_margin.twips)
PY

# Validasi DOCX hasil terhadap format di atas
python3 .agents/skills/notulensi-moderator/scripts/build_notulensi.py --check hasil.docx

# Inspeksi layout & paginasi tanpa membuka Word
storage/bin/wordcraft-cli info hasil.docx
storage/bin/wordcraft-cli inspect hasil.docx
storage/bin/wordcraft-cli render hasil.docx pratinjau.png --page 1 --scale 1.4
```

---

## 9. Paginasi Antar-Mesin dan Halaman Kosong

Wordcraft dan LibreOffice dapat menghasilkan jumlah halaman berbeda **satu halaman**
pada dokumen yang padat, karena metrik barisnya berbeda tipis. Gejala yang pernah
terjadi (30 November 2026, notulen sesi Kementerian Hukum):

- Wordcraft melaporkan 4 halaman, halaman ke-4 berisi **0 karakter**;
- LibreOffice merender dokumen yang sama menjadi 3 halaman;
- penyebabnya paragraf kosong penutup (6 pt) setelah tabel tanda tangan tidak muat
  pada halaman terakhir, sehingga meluber satu baris.

Deteksi dan penanganan:

```bash
.venv/bin/python -c "import fitz;d=fitz.open('notulen.pdf');print(d.page_count, len(d[-1].get_text().strip()))"
```

1. Nilai karakter halaman terakhir harus **> 0**.
2. Bila 0, jangan menambah isi dan jangan mengubah margin/font. Padatkan satu kalimat
   yang memang berulang (mis. judul peraturan yang sudah tercantum pada daftar dasar
   hukum), lalu bangun ulang.
3. Periksa ulang bahwa halaman terakhir tetap memuat `MODERATOR` dan nama/garis
   titik-titik dalam satu halaman.

---

*Sumber tunggal format: berkas contoh di OneDrive. Bila format resmi berubah,
perbarui `scripts/build_notulensi.py` (konstanta `HALAMAN`, `LEBAR_KOLOM`, `LABEL_*`)
dan dokumen ini secara bersamaan.*
