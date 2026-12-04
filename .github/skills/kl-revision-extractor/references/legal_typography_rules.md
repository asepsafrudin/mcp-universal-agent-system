# Kaidah Tipografi & Semantik Visual Draf RUU Revisi UU 23/2014

Pedoman teknis bagi parser dan agent dalam memetakan format tipografi visual PDF ke sintaks Markdown/HTML:

## 1. Aturan Deteksi Warna Font (PyMuPDF RGB Threshold)

Pada dokumen legal drafting K/L, warna merah digunakan sebagai penanda naskah usulan baru (*amendment proposals*).

- **Toleransi RGB untuk Warna Merah:**
  ```python
  def is_red_color(rgb_int_or_tuple):
      # Format integer 0xRRGGBB atau tuple (r, g, b) float 0.0-1.0
      r, g, b = parse_rgb(rgb_int_or_tuple)
      # Merah dominan: Red > 0.65 dan Green < 0.35 dan Blue < 0.35
      return r > 0.65 and g < 0.35 and b < 0.35
  ```
- **Tag Output Markdown:**
  `<span style="color:red">teks usulan</span>`

## 2. Aturan Teks Dicoret (Strikethrough / Deletion)

Klausul eksisting UU 23/2014 yang dicoret melambangkan penarikan kewenangan atau penghapusan norma.
- **Deteksi:** Garis horizontal (*drawings line rect*) yang memotong koordinat `y` garis teks, atau flag font strikethrough.
- **Tag Output Markdown:**
  `~~teks dicoret~~`

## 3. Aturan Fusi Token Terfragmentasi (De-fragmentation)

Kolom tabel yang sempit sering memecah kata majemuk atau frasa per baris.
- **Pola Koreksi:**
  - Jika kata berakhir tanda hubung `-` di ujung baris: satukan kata tanpa tanda hubung jika merupakan pemenggalan suku kata (`Undang-` + `Undang` tetap `Undang-Undang`, namun `pembe-` + `rian` menjadi `pemberian`).
  - Baris pendek dalam sel yang sama yang tidak diakhiri tanda baca digabungkan dengan spasi tunggal.
