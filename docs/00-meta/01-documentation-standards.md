# 01-documentation-standards — Standar Dokumentasi

> Panduan penulisan dan organisasi dokumentasi dalam proyek MCP Unified.

> **🔗 Cross-Reference**: Dokumen ini fokus pada **format & penulisan markdown**. Untuk aturan **struktur direktori, nama file kode (Python/shell), environment variables, dan storage isolation**, lihat [`04-project-conventions.md`](./04-project-conventions.md).

---


## 🏗️ Struktur Numerik Prefix

Seluruh dokumentasi diatur menggunakan numerik prefix dua digit (`00-99`) untuk menjaga urutan logis dan memudahkan navigasi.

### Kategori Utama (Top-Level)
- `00-09`: **Meta & Onboarding** (Aturan, standar, dan cara memulai)
- `10-89`: **Konten Utama** (Arsitektur, Dev, Ops, Database, dll)
- `90-99`: **Arsip & Referensi** (Legacy docs dan history)

### Folder Level
Setiap folder kategori juga menggunakan numerik prefix untuk urutan pembacaan:
- `01-system-overview.md`
- `02-data-flow.md`
- ...

---

## 📝 Aturan Penamaan File

1.  **Kebab Case**: Gunakan huruf kecil dan tanda hubung (`-`).
    - ✅ `task-management-system.md`
    - ❌ `Task_Management_System.md`
2.  **Numerical Prefix**: Wajib untuk folder utama dan file di dalam folder arsitektur/meta.
3.  **Ekstensi**: Selalu gunakan `.md` untuk dokumen teks.

---

## 📄 Format Dokumen Standar

Setiap file markdown harus mengikuti struktur berikut:

```markdown
# Judul Dokumen (H1)

> Ringkasan satu baris tentang dokumen ini.

---

## Overview

Penjelasan singkat konteks dokumen.

## Konten Utama (H2)

Isi dokumen...

## Referensi (Optional)

- [Dokumen Terkait](../folder/file.md)

---

*Last Updated: YYYY-MM-DD*
```

---

## 🔗 Cross-Referencing

Selalu gunakan **Relative Links** agar dokumentasi tetap valid saat dipindah atau dibuka di environment berbeda.

- ✅ `[Arsitektur](../02-architecture/README.md)`
- ❌ `[/home/aseps/MCP/docs/02-architecture/README.md]`

---

## 🛡️ Prinsip Source of Truth

1.  **Atomicity**: Satu dokumen membahas satu topik secara mendalam.
2.  **No Placeholders**: Jangan membuat file kosong atau berisi "TBD".
3.  **Update Promptly**: Jika kode berubah (misal: penambahan layer), dokumentasi arsitektur harus diupdate dalam session yang sama.
