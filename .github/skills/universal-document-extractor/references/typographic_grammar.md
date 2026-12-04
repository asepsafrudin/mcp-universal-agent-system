# 🎨 Typographic & Visual Semantics Grammar

> **Standar Notasi Markdown untuk Preservasi Semantik Visual Dokumen Hukum, Kebijakan, dan Laporan**  
> Bagian dari: `.agents/skills/universal-document-extractor/`

---

## 1. Filosofi Semantik Visual

Dalam dokumen hukum, regulasi, dan perancangan kebijakan negara, **gaya visual bukanlah sekadar estetika, melainkan instrumen hukum yang memuat norma yuridis**:
- Teks yang diberi warna merah sering kali merupakan **rumusan norma baru** yang diusulkan oleh instansi.
- Teks yang dicoret (*strikethrough*) merupakan **frasa eksisting yang diusulkan untuk dicabut/dihapus**.
- Teks tebal bergaris bawah merupakan **tajuk klaster pembagian kewenangan**.
- Teks miring merupakan **istilah bahasa asing, bahasa daerah, atau asas doktrin hukum**.

Jika atribut visual ini diratakan (*flattened*) menjadi teks biasa, maka **makna hukum dari dokumen tersebut rusak atau hilang sama sekali**. Oleh karena itu, standar tipografi ini wajib dipatuhi.

---

## 2. Matriks Pemetaan Notasi Standar

| Format Dokumen Sumber | Makna Semantik / Yuridis | Notasi Representasi Wajib | Contoh Output Markdown |
|:---|:---|:---|:---|
| **Teks Merah** (RGB `#FF0000`, `#C00000`, dsb.) | Frasa/norma usulan baru yang ditambahkan | `<span style="color:red">frasa baru</span>` | `izin lingkungan <span style="color:red">dan persetujuan teknis</span>` |
| **Teks Dicoret** (*Strikethrough*) | Frasa eksisting yang diusulkan dihapus/dicabut | `~~frasa dihapus~~` | `~~pemberian izin lokasi usaha~~` |
| **Teks Merah + Dicoret** | Frasa usulan baru yang kemudian dibatalkan | `<span style="color:red">~~frasa batal~~</span>` | `<span style="color:red">~~kewenangan bersama~~</span>` |
| **Teks Tebal & Garis Bawah** (*Bold + Underline*) | Tajuk sub-klaster kewenangan / sub-urusan | `**<u>Judul Sub-Klaster:</u>**` | `**<u>Pengelolaan Ruang Laut:</u>**` |
| **Teks Tebal** (*Bold*) | Kata kunci pasal, nomor ayat, atau judul kolom | `**Teks Tebal**` | `**Pasal 14**`, `**Ayat (2)**` |
| **Teks Miring** (*Italic*) | Asas hukum, doktrin, atau istilah asing/latin | `*istilah latin/asing*` | `*ultra vires*`, `*lex specialis*` |
| **Teks Kuning / Highlight** | Tanda perhatian khusus / disposisi prioritas | `<mark>teks sorotan</mark>` | `<mark>Perlu koordinasi Bappenas</mark>` |

---

## 3. Tata Cara Penataan Hierarki Indentasi Naratif (*Nested Indentation*)

Untuk naskah kebijakan, regulasi, dan telaahan staf yang memiliki tingkatan butir bertingkat:

```markdown
1. **JUDUL BAB / KLASTER UTAMA**
   - Paragraf pembuka klaster.
   
   a. **Sub-Klaster Kebijakan**
      Penjelasan ringkas konteks sub-klaster.
      
      1) **Butir Operasional**
         Uraian mandat pelaksanaan:
         
         a) *Sub-butir Teknis*:
            - Rincian item 1
            - Rincian item 2
```

### Aturan Indentasi:
1. Setiap penurunan level anak menggunakan indentasi **3 atau 4 spasi**.
2. Dilarang meratakan (*flattening*) seluruh butir menjadi paragraf rata kiri tanpa indentasi.
3. Penomoran kurung tutup (`1)`, `a)`) dipertahankan sebagaimana aslinya (jangan diubah menjadi titik `1.`, `a.` jika aslinya menggunakan kurung).

---

## 4. Representasi Kartu Paparan & Side-by-Side (Arketipe IV)

Untuk slide deck paparan yang memuat 2 atau 3 pilar berdampingan:

```markdown
### [Pilar 1: Kewenangan Pusat]
- Penetapan standar norma nasional (NSPK).
- Pengawasan makro lintas provinsi.

---

### [Pilar 2: Kewenangan Provinsi]
- Pengelolaan lintas kabupaten/kota.
- Pembinaan teknis aparatur daerah.

---

### [Pilar 3: Kewenangan Kab/Kota]
- Pelaksanaan pelayanan operasional langsung kepada masyarakat.
```

Atau jika disajikan dalam bentuk tabel komparasi slide:
```markdown
| Pusat | Provinsi | Kab/Kota |
|:---|:---|:---|
| Penetapan NSPK | Koordinasi lintas daerah | Pelayanan lapangan langsung |
```

---

## 5. Tata Cara Preservasi Kesalahan Ketik (*Typo*)

Birokrasi dan naskah dinas sering kali memuat salah ketik otentik (misal: *"kewenagan"*, *"pemeritah"*, *"pasla"*).
- **Aturan Utama:** Pertahankan ejaan asli di dalam badan teks dokumen.
- **Aturan Catatan:** Tambahkan anotasi pada catatan kaki (*footnotes*) jika koreksi diperlukan untuk pemahaman:
  ```markdown
  Kewenangan perizinan berada pada Pemeritah[^1] Provinsi.

  [^1]: *Catatan Editor:* Dokumen asli tertulis "Pemeritah", bermaksud "Pemerintah".
  ```
