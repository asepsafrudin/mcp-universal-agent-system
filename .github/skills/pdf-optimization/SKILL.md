---
name: pdf-optimization
description: Optimasi dan kompresi reduksi ukuran berkas PDF (lossless deflating, adaptive downsampling gambar raster lampiran, pemenuhan limit e-Office/Srikandi).
---

# PDF Optimization & Size Reduction Playbook

Panduan baku optimasi dan kompresi berkas PDF di lingkungan MCP Unified Hub untuk memenuhi batas ukuran unggah portal instansi pemerintah (misal: Srikandi / e-Office / BPK maksimal 2 MB – 5 MB) tanpa merusak keterbacaan teks dan struktur naskah.

---

## 1. Prinsip Utama ("Dual-Layer Preservation")

Dokumen peraturan perundang-undangan (PUU) dan naskah dinas umumnya memiliki dua lapisan:
1. **Batang Tubuh (Digital Native / Vektor)**: Wajib dipertahankan 100% ketajaman vektornya, tidak boleh di-rasterize, dan harus tetap dapat dicari (*searchable/selectable*).
2. **Lampiran Tabel / Peta (Raster Scans)**: Bagian yang umumnya menyebabkan ukuran membengkak (puluhan MB). Bagian ini dioptimasi secara selektif (downsampling dimensi & re-encoding JPEG/Grayscale) hingga mencapai batas ukuran target.

---

## 2. Pilihan Mode Kompresi

| Mode | Kapan Digunakan | Dampak Visual | Karakteristik Reduksi |
|---|---|---|---|
| `auto` *(Rekomendasi)* | Pengguna menetapkan batas `max_size_mb` (misal 5.0 MB) | Adaptif: mempertahankan kualitas tertinggi yang masih di bawah limit | Mencoba baseline lossless terlebih dahulu, lalu bertahap mengompresi gambar lampiran jika diperlukan |
| `lossless` | PDF dokumen murni ketikan/Word tanpa lampiran scan | 0% penurunan visual | Membersihkan unreferenced xrefs, duplikasi objek, dan stream deflating |
| `balanced` | Dokumen umum dengan beberapa scan tabel | Penurunan minimal (skala 70%, Q40, Grayscale) | Pangkas ukuran ~40%–60% |
| `aggressive` | Dokumen sangat tebal ratusan halaman dengan lampiran scan penuh | Penurunan moderat (skala 55%–60%, Q30, Grayscale) | Pangkas ukuran hingga 70%–85% |

---

## 3. Cara Penggunaan

### A. Melalui Tool MCP (`mcp-office-server`)
Gunakan tool `compress_pdf`:
```json
{
  "file_path": "/home/aseps/MCP/storage/reports/peraturan_tebal.pdf",
  "max_size_mb": 5.0,
  "mode": "auto"
}
```

### B. Melalui Skrip CLI Operasional (`scripts/ops/compress_pdf.py`)
Jalankan dari terminal bash menggunakan Python venv:
```bash
# Otomatis target di bawah 5 MB
/home/aseps/MCP/.venv/bin/python scripts/ops/compress_pdf.py "path/to/dokumen.pdf" --max-mb 5.0

# Kompresi lossless murni
/home/aseps/MCP/.venv/bin/python scripts/ops/compress_pdf.py "path/to/dokumen.pdf" --mode lossless

# Menentukan jalur output kustom
/home/aseps/MCP/.venv/bin/python scripts/ops/compress_pdf.py "input.pdf" -o "output.pdf" --max-mb 2.0
```

### C. Melalui Pustaka Bersama (`shared.office`)
```python
from shared.office import compress_pdf

result = compress_pdf(
    file_path="/jalur/ke/dokumen.pdf",
    output_path="/jalur/ke/dokumen_opt.pdf",
    max_size_mb=5.0,
    mode="auto",
)
if result["success"]:
    print(f"Reduksi: {result['reduction_ratio_percent']}% -> {result['compressed_size_mb']} MB")
```

---

## 4. SOP dan Aturan Keselamatan

1. **Non-Destruktif**: Jangan menimpa berkas sumber asli secara sepihak. Default nama berkas hasil adalah `<nama_asli>_compressed.pdf`.
2. **Verifikasi Integritas**: Selalu pastikan total halaman berkas hasil kompresi identik dengan berkas sumber (`len(doc_out) == len(doc_in)`).
3. **Penyimpanan di Storage**: Jika file kompresi dihasilkan dari proses background/pipeline, simpan di `storage/` atau direktori unduhan pengguna, bukan di direktori kode sumber (`core/`, `servers/`).
