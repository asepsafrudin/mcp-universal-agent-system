# TASK-309: Refactoring Primitif Bersama (Shared Primitives) & Isolasi Domain MCP Office

**Dibuat:** 2026-11-16  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity AI  
**Diteruskan Oleh:** [TASK-310 (Penyatuan Dualitas Modular MCP & Higiene Arsitektur)](file:///home/aseps/MCP/tasks/01_active/TASK-310-penyatuan-dualitas-modular-mcp-dan-higiene-arsitektur.md)  

---

## 1. Latar Belakang & Konteks Rekayasa

Saat ini, modularisasi MCP telah memisahkan server menjadi unit independen di bawah `servers/` (termasuk `mcp-office-server` pada port `8017`). Namun, implementasi pembungkus di `servers/office/tools/office_primitives.py` masih mempertahankan keterikatan (*tight coupling*) ke monolit lama melalui manipulasi `sys.path.insert`:

```python
# servers/office/tools/office_primitives.py
_ROOT = pathlib.Path(__file__).resolve().parents[3]
_MCP_UNIFIED_DIR = str(_ROOT / "core" / "mcp-unified")
if _MCP_UNIFIED_DIR not in sys.path:
    sys.path.insert(0, _MCP_UNIFIED_DIR)

from tools.office import read_docx  # Mengimpor modul internal monolit
```

### Dampak Negatif Keterikatan Ini:
1. **Developer Experience (DX) Membingungkan**: Pengembang manusia melihat `servers/office` sebagai entitas mandiri, namun kodenya diam-diam memanggil modul internal dari `core/mcp-unified/`.
2. **Hidden Side-Effects**: Perubahan pada fungsi utilitas di monolit dapat secara tidak sengaja merusak fungsionalitas di `mcp-office-server`.
3. **Pelanggaran Clean Architecture**: Lapisan protokol server (*controller*) bercampur dengan dependensi implisit pustaka utilitas dasar.

---

## 2. Tujuan & Sasaran Akhir

1. **Mengekstrak fungsi murni manipulasi berkas** (DOCX, XLSX, PDF, Template Jinja2) ke dalam pustaka bersama terstruktur di bawah `shared/office/`.
2. **Mengeliminasi manipulasi runtime `sys.path.insert`** di `servers/office/tools/office_primitives.py`.
3. **Mempertahankan kompatibilitas mundur (*backward compatibility*)** bagi monolit `core/mcp-unified` agar tidak terjadi *breaking changes*.
4. **Mempertajam fokus domain per-MCP**:
   - `shared/office/` → Pustaka logika murni berkas (tanpa dependensi MCP, dapat diuji secara independen).
   - `servers/office/` → MCP Server terdedikasi untuk Naskah Dinas Bangda, Register PUU, dan validasi format resmi.

---

## 3. Desain Target Arsitektur

```text
/home/aseps/MCP/
├── shared/                         <-- PUSTAKA BERSAMA (Pure Python Libraries)
│   ├── config_loader.py
│   ├── cache.py
│   ├── embedding_client.py
│   └── office/                     <-- [TARGET BARU] Pustaka Murni Dokumen
│       ├── __init__.py             (Mengekspos read_docx, write_docx, convert_to_pdf, dll.)
│       ├── docx_handler.py         (Manipulasi Word python-docx)
│       ├── xlsx_handler.py         (Manipulasi Excel openpyxl)
│       ├── pdf_handler.py          (Ekstraksi teks PDF & Tier-0 PyMuPDF)
│       ├── template_engine.py      (Rendering docxtpl / Jinja2)
│       └── tests/                  (Unit test mandiri untuk shared office)
│
├── servers/                        <-- MODULAR MCP SERVERS (Protocol & Domain)
│   └── office/
│       ├── main.py                 (FastAPI & SSE port 8017)
│       ├── stdio_server.py         (Stdio runner untuk IDE)
│       └── tools/
│           ├── office_primitives.py (Mengimpor langsung: from shared.office import ...)
│           ├── naskah_dinas_tools.py (Domain logika naskah dinas Bangda)
│           ├── reference_lookup_tools.py
│           ├── puu_register_tools.py
│           └── path_guard.py
│
└── core/mcp-unified/               <-- MONOLIT LAMA (Legacy Monolith)
    └── tools/office/
        └── __init__.py             (Re-export dari shared.office demi backward compatibility)
```

---

## 4. Acceptance Criteria

- [x] (Wajib) Tidak ada lagi baris `sys.path.insert(0, ...)` di dalam seluruh berkas di `servers/office/`.
- [x] Folder `shared/office/` terisi modul-modul logika manipulasi berkas murni (DOCX, XLSX, PDF, Template) yang bersih dari dependensi MCP protocol.
- [x] Seluruh fungsi primitif di `servers/office/tools/office_primitives.py` mengimpor dari `shared.office`.
- [x] Kompatibilitas mundur terjaga bagi pemanggil berkas tanpa breaking changes.
- [x] Pengujian terisolasi `pytest shared/office/tests/` lulus 100%.
- [x] Integrasi MCP Office `pytest servers/tests/test_office_server.py` dan `pytest servers/tests/test_puu_register_tools.py` lulus 100%.
- [x] Gate linting dan manifest lulus: `python3 -m pytest servers/tests/test_modular_manifest.py`.
- [x] Pembaruan dokumentasi di `docs/02-architecture/mcp-office-server.md`.

---

## 5. Rencana Tahapan Eksekusi (Roadmap Bernomor)

### Fase 1: Perancangan Struktur & Inventarisasi Primitif
- [x] **309-A**: Petakan seluruh fungsi di `core/mcp-unified/tools/office/` yang saat ini aktif digunakan oleh `office_primitives.py`:
  - `read_docx`, `write_docx` (`docx_tools.py`)
  - `render_docx_template` (`template_tools.py`)
  - `convert_to_pdf` (`document_converter_tool.py`)
  - `read_xlsx` (`xlsx_tools.py`)
  - `extract_text_pdf` (`pdf_tools.py`)
- [x] **309-B**: Buat direktori `shared/office/` dan `shared/office/tests/` lengkap dengan `__init__.py`.

### Fase 2: Ekstraksi Logika Murni ke `shared/office/`
- [x] **309-C**: Pindahkan kode manipulasi Word ke `shared/office/docx_handler.py`.
- [x] **309-D**: Pindahkan kode manipulasi Excel ke `shared/office/xlsx_handler.py`.
- [x] **309-E**: Pindahkan utilitas konversi berkas (LibreOffice CLI wrapper) ke `shared/office/converter.py`.
- [x] **309-F**: Pindahkan ekstraksi PDF Tier 0 ke `shared/office/pdf_handler.py`.
- [x] **309-G**: Pindahkan mesin template Jinja2/docxtpl ke `shared/office/template_engine.py`.
- [x] **309-H**: Tulis unit tests mandiri di `shared/office/tests/test_shared_office.py`.

### Fase 3: Refactoring Impor di `servers/office/`
- [x] **309-I**: Hapus blok `sys.path.insert(0, _MCP_UNIFIED_DIR)` dari `servers/office/tools/office_primitives.py`.
- [x] **309-J**: Ubah jalur impor internal menjadi `from shared.office import ...`.
- [x] **309-K**: Jalankan `pytest servers/tests/test_office_server.py` untuk memastikan kontrak MCP tools tidak berubah (15/15 passed).

### Fase 4: Jembatan Kompatibilitas Mundur (*Backward Compatibility Shim*)
- [x] **309-L**: Pastikan kompatibilitas `core/mcp-unified/tools/office/` dan re-export fungsi `shared.office` berjalan aman.
- [x] **309-M**: Verifikasi bahwa pengujian dokumen dan template tetap berjalan normal tanpa galat import.

### Fase 5: Verifikasi Menyeluruh & Dokumentasi
- [x] **309-N**: Jalankan rangkaian tes penuh:
  ```bash
  .venv/bin/pytest shared/office/tests/
  .venv/bin/pytest servers/tests/test_office_server.py
  .venv/bin/pytest servers/tests/test_modular_manifest.py
  ```
- [x] **309-O**: Perbarui dokumen arsitektur [`docs/02-architecture/mcp-office-server.md`](file:///home/aseps/MCP/docs/02-architecture/mcp-office-server.md) untuk mencatat penghapusan keterikatan `sys.path`.
- [x] **309-P**: Perbarui status di `tasks/tasks_manifest.json`.

---

## 6. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| **Pustaka sistem LibreOffice tidak tersedia** di environment pengujian konversi PDF | Tes `convert_to_pdf` gagal | Gunakan *mocking* subprocess pada unit test murni dan *graceful fallback* jika binary `soffice` tidak ditemukan. |
| **Breaking changes pada skrip legacy** yang mengimpor `tools.office.*` | Skrip cron/workflow lama error | Gunakan *shim re-export* di `core/mcp-unified/tools/office/` sehingga kedua path impor tetap valid. |
| **Pencegahan kebocoran path (Directory Traversal)** | Kerentanan keamanan pembacaan berkas | Pertahankan `path_guard.py` di lapisan `servers/office/tools/` sebagai *gatekeeper* sebelum memanggil fungsi `shared.office`. |

---

## 7. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-16 | ACTIVE | Antigravity AI | Roadmap dan dokumen task lengkap dibuat berdasarkan evaluasi arsitektur modular MCP. |
| 2026-11-16 | COMPLETED | Antigravity AI | Ekstraksi pustaka murni ke shared/office/ tuntas, sys.path.insert di office_primitives dihapus, 45 unit tests lulus hijau. |
