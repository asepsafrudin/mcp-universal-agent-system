# Strategi Clean Merge untuk Tabel DIM Multi-Instansi

## Masalah
Pada pembuatan Tabel Daftar Inventarisasi Masalah (DIM) yang melibatkan penggabungan (merge) baris secara vertikal (misal: 1 baris substansi untuk 11 baris instansi), penggunaan metode `.merge()` standar pada library seperti `python-docx` seringkali menyebabkan masalah visual di MS Word.
MS Word mendeteksi adanya paragraf atau titik indentasi sebanyak jumlah baris yang di-merge (misal: 11 paragraf), meskipun sel tersebut sudah digabung. Hal ini merusak tata letak dan penomoran.

## Solusi: Strategi "Clean Merge"
Strategi ini memastikan bahwa sel yang digabungkan secara vertikal hanya memiliki **satu unit konten** yang bersih di mata MS Word.

### Langkah-langkah Teknis:
1.  **Iterasi Blok:** Saat menduplikasi baris untuk instansi (misal 11 kali), buatlah logika pengecekan index (`idx == 0`).
2.  **Konten di Baris Pertama Saja:** Hanya salin paragraf dan formatting (Deep Copy XML) ke baris pertama dari blok tersebut.
3.  **Dikosongkan pada Baris Pendukung:** Baris ke-2 hingga ke-11 harus dibiarkan kosong (hapus paragraf default) pada kolom yang akan di-merge.
4.  **Eksekusi Merge:** Lakukan penggabungan vertikal dari baris pertama ke baris terakhir dalam blok tersebut.

### Keuntungan:
*   **MS Word Compatibility:** Word hanya akan melihat satu paragraf aktif, sehingga pengaturan vertikal dan indentasi menjadi sempurna.
*   **Struktur Tetap Utuh:** Secara programatik, baris tetap berjumlah 11 untuk mengakomodasi kolom lain yang tidak di-merge (seperti kolom Instansi/Keterangan).

## Contoh Implementasi (Python)
```python
for idx, agency in enumerate(agencies):
    new_row = table.add_row()
    if idx == 0:
        # Isi konten hanya di baris pertama
        fill_formatted_content(new_row.cells[1], source_content)
    else:
        # Biarkan kosong untuk baris sisanya
        clear_cell(new_row.cells[1])
    
    # Isi kolom yang tidak di-merge
    new_row.cells[8].text = agency

# Setelah loop selesai, lakukan merge vertikal
table.rows[start].cells[1].merge(table.rows[end].cells[1])
```

---
*Versi: 1.0 | Tanggal: 2026-04-23*
