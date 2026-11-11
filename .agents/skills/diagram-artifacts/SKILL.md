---
name: diagram-artifacts
description: Panduan pembuatan diagram visual arsitektur, diagram alur (flowchart), ERD, sequence diagram, Unicode box-drawing, dan artefak Canvas markdown. Gunakan saat pengguna meminta diagram, flowchart, arsitektur visual, atau representasi proses visual.
---

# Diagram & Canvas Artifacts Guide

Panduan bagi AI Agent saat menghasilkan diagram arsitektur, flowchart, sequence diagram, atau representasi grafis lainnya agar nyaman dibaca dan tidak merusak tampilan chat IDE.

## 1. Larangan Dump Kode Mentah Mermaid di Obrolan Teks
- **DILARANG** mencetak blok kode mentah Mermaid yang panjang langsung di dalam teks percakapan (*chat bubble*) jika klien IDE tidak merender diagram secara inline.
- Jika ringkasan alur dibutuhkan langsung di teks percakapan, gunakan representasi **Unicode Box-Drawing Art** yang langsung rapi dan terbaca tanpa perlu engine renderer grafis:
  ```text
  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
  │  Client HTTP │ ──> │ Gateway :8001│ ──> │ Service Core │
  └──────────────┘     └──────────────┘     └──────────────┘
  ```

## 2. Pembuatan Artefak Canvas Markdown (Klien Mendukung Artifacts)
- Jika klien IDE mendukung visual Canvas/Artifacts (seperti Google Antigravity / Claude Code):
  - Buat dokumen artefak markdown (`.md`) dengan metadata `UserFacing: true`.
  - Lokasi file artefak: `<appDataDir>/brain/<conversation-id>/<nama_diagram>.md`.
  - Format blok diagram:
    ````markdown
    ```mermaid
    flowchart TD
      A[Input Request] --> B{Validasi}
      B -->|Lolos| C[Eksekusi]
      B -->|Gagal| D[Tolak]
    ```
    ````
  - File ini akan otomatis membuka panel Canvas/Artifacts di IDE dan ter-render secara visual interaktif.

## 3. Format Mandiri HTML (Fallback Universal)
- Untuk diagram interaktif mandiri yang memerlukan fitur zoom, pan, atau ekspor gambar tanpa ketergantungan fitur IDE:
  - Simpan berkas HTML mandiri ke: `storage/reports/<nama_diagram>.html`
  - Berkas tersebut menyematkan pustaka `mermaid.min.js` dari CDN atau aset lokal dan dapat dibuka di browser web apa pun.

