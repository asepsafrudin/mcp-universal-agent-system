# 39 — Penyempurnaan Input Surat Baru & Koreksi Metadata ULA via Interactive Form di LibreChat

- **Status:** Disetujui untuk Implementasi
- **Tanggal:** 2026-12-28
- **Komponen Terkait:**
  - `shared/interactive_form.py`
  - `servers/ula/main.py`, `servers/ula/stdio_server.py`, `servers/ula/tools/interactive_form_tools.py`
  - `services/librechat/custom-frontend/src/components/InteractiveForm/`
  - `docs/09-proposals/35-custom-interactive-form-librechat.md` (fondasi renderer Interactive Form)

---

## 1. Latar Belakang & Masalah

Saat ini, alur input surat baru pada Agent **`Loket ULA Bangda`** di LibreChat menggunakan `ula_register_intake` (`servers/ula/tools/intake_tools.py`):
1. Saat petugas mengunggah berkas PDF scan, agent memanggil `ula_register_intake(preview_only=true)` dan menampilkan hasil pembacaan OCR di panel **Digital Twin Verbatim** (`ula-digital-twin`).
2. Namun, untuk **mengisi input manual tanpa PDF** atau **memverifikasi/mengoreksi metadata hasil OCR** (`pengirim`, `perihal`, `sifat_surat`, `unit_tujuan`, `unit_tujuan_list`, `kategori_berkas`, `kanal_asal`, `catatan_loket`), operator masih harus mengetik koreksi secara bebas di kolom chat.
3. Hal ini rentan terhadap salah ketik nama kode unit (`DIT_SUPD_I` vs `SUPD 1`), terlewatnya field wajib, atau alur koreksi multi-giliran yang lambat.

Sementara itu, ekosistem Satria LibreChat (`v0.8.9`) telah memiliki komponen **Custom Interactive Form** (`InteractiveFormContract` v1.0) yang merender formulir native di chat ketika LLM memanggil tool bernama `display_interactive_form` atau berawalan `display_interactive_form_mcp_` (`services/librechat/custom-frontend/src/components/InteractiveForm/adapter.ts`). Fitur ini baru tersedia di `mcp-office` (`preset="nota_dinas"`) dan belum tersedia di `mcp-ula`.

---

## 2. Tujuan & Ruang Lingkup

1. Menghadirkan tool `display_interactive_form` di **`mcp-ula`** (`display_interactive_form_mcp_ula` di LibreChat) tanpa mengubah kode frontend React LibreChat.
2. Menyediakan dua preset formulir terstruktur berbasis `InteractiveFormContract` v1.0:
   - **`ula_intake`**: Formulir input surat baru & verifikasi/koreksi pratinjau OCR sebelum registrasi final (`ula_register_intake(preview_only=false)`).
   - **`ula_koreksi`**: Formulir koreksi metadata surat yang sudah teregistrasi (`ula_update_intake_status`).
3. Mendukung parameter **`prefill`** (JSON) agar hasil deteksi OCR atau record database langsung terisi otomatis sebagai `defaultValue` pada field formulir, sehingga operator hanya perlu meninjau dan menyunting bagian yang perlu diperbaiki.

---

## 3. Rancangan Alur Kerja (*Workflow*) di LibreChat

### A. Input Surat Baru dari Unggahan PDF Scan
1. Operator mengunggah berkas PDF ke Agent `Loket ULA Bangda`.
2. Agent memanggil `ula_register_intake(lampiran_path="latest", pengirim="-", perihal="-", preview_only=true)`.
3. Agent membuka Canvas `ula-digital-twin` (verbatim PDF) **dan** memanggil `display_interactive_form(preset="ula_intake", prefill={...})` berisi hasil deteksi OCR.
4. Operator meninjau/mengubah field di formulir UI lalu menekan **Simpan ke Register ULA**.
5. Agent menerima payload `interactive_form_submission` dan memanggil `ula_register_intake(preview_only=false, ...)` untuk menerbitkan nomor resi resmi, menyimpan ke SQLite WAL, serta menyinkronkan ke Supabase.

### B. Input Surat Baru Manual (Tanpa PDF)
1. Operator meminta pencatatan surat baru tanpa lampiran.
2. Agent langsung memanggil `display_interactive_form(preset="ula_intake")`.
3. Setelah operator mengirim formulir, agent memanggil `ula_register_intake(preview_only=false, ...)`.

### C. Koreksi Metadata Pasca-Registrasi
1. Operator meminta koreksi tiket tertentu (berdasarkan `intake_id` atau nomor resi).
2. Agent mengambil data lama via `ula_search_intake`, lalu memanggil `display_interactive_form(preset="ula_koreksi", prefill={...})`.
3. Setelah operator mengirim formulir, agent meneruskannya ke `ula_update_intake_status`.

---

## 4. Rancangan Skema Formulir (`InteractiveFormContract` v1.0)

### Preset 1: `ula_intake` (`form_id = "ula_intake_form"`)
| Field ID | Tipe | Wajib | Keterangan / Opsi |
|---|---|---|---|
| `kanal_asal` | `segmented` | Ya | `FISIK_LOKET`, `KURIR`, `WHATSAPP`, `LAINNYA` |
| `kategori_berkas` | `segmented` | Ya | `EKSTERNAL` (`0001/L/YYYY`), `INTERNAL` (`0001/{unit}/Bangda/YYYY`) |
| `pengirim` | `text` | Ya | Instansi / pejabat pengirim (`minLength: 2, maxLength: 300`) |
| `perihal` | `textarea` | Ya | Pokok / perihal surat (`minLength: 3, maxLength: 1000`) |
| `sifat_surat` | `segmented` | Ya | `BIASA`, `PENTING`, `KILAT`, `RAHASIA` |
| `unit_tujuan` | `select` | Ya | `DITJEN_BINA_BANGDA`, `SETDITJEN`, `DIT_PEIPD`, `DIT_SUPD_I`, `DIT_SUPD_II`, `DIT_SUPD_III`, `DIT_SUPD_IV` |
| `unit_tujuan_list` | `checkbox` | Tidak | Multi-unit tujuan (opsional bila surat ditujukan ke >1 unit) |
| `catatan_loket` | `textarea` | Tidak | Catatan tambahan petugas loket (`maxLength: 1000`) |

### Preset 2: `ula_koreksi` (`form_id = "ula_koreksi_form"`)
| Field ID | Tipe | Wajib | Keterangan / Opsi |
|---|---|---|---|
| `intake_id` | `text` | Ya | ID tiket intake atau nomor resi (`minLength: 3, maxLength: 120`) |
| `pengirim` | `text` | Tidak | Koreksi nama instansi/pejabat pengirim |
| `perihal` | `textarea` | Tidak | Koreksi perihal surat |
| `sifat_surat` | `segmented` | Tidak | `BIASA`, `PENTING`, `KILAT`, `RAHASIA` |
| `unit_tujuan` | `select` | Tidak | Koreksi unit tujuan utama |
| `unit_tujuan_list` | `checkbox` | Tidak | Koreksi daftar multi-unit tujuan |
| `catatan_loket` | `textarea` | Tidak | Catatan verifikasi operator |
| `alasan_koreksi` | `text` | Ya | Alasan perubahan untuk jejak audit (`minLength: 3, maxLength: 300`) |

---

## 5. Rencana Implementasi Bertahap

### Fase 1: Skema & Builder (`shared/interactive_form.py`)
- Tambah konstanta opsi terstandar ULA (`ULA_KANAL_OPTIONS`, `ULA_KATEGORI_OPTIONS`, `ULA_SIFAT_OPTIONS`, `ULA_UNIT_OPTIONS`).
- Tambah helper `build_ula_intake_form(form_id="ula_intake_form", prefill=None)` dan `build_ula_koreksi_form(form_id="ula_koreksi_form", prefill=None)` dengan sanitasi nilai `prefill` agar hanya menerima nilai valid sesuai tipe field.

### Fase 2: Integrasi `mcp-ula` (`servers/ula/`)
- Tambah `servers/ula/tools/interactive_form_tools.py` (`DisplayInteractiveFormTool`, nama `display_interactive_form`) dengan parameter `preset`, `prefill`, dan `contract`.
- Daftarkan modul di `servers/ula/main.py` (`TOOL_MODULES` & `_ULA_TOOL_CAPABILITY["display_interactive_form"] = "ula_read_unit"`) dan `servers/ula/stdio_server.py`.
- Mutakhirkan `instructions` MCP ULA agar agent `Loket ULA Bangda` mengutamakan formulir interaktif pada alur input & koreksi surat.

### Fase 3: Pengujian & Baseline Gate
- Tambah unit test pada `servers/tests/test_interactive_form_tool.py` (uji `ula_intake`, `ula_koreksi`, `prefill`, dan validasi error).
- Perbarui `EXPECTED_ULA_TOOLS` di `servers/tests/test_ula_server.py` dan baseline `servers/tests/baselines/ula.json`.
- Jalankan `pytest` pada suite ULA & Interactive Form serta `make gate`.

---

## 6. Keamanan & RBAC
- Tool `display_interactive_form` di `mcp-ula` dipetakan ke capability `ula_read_unit` sehingga hanya pengguna terotorisasi (peran `LOKET_ULA` / `ADMIN` / allowlist operator) yang dapat mengaksesnya.
- Tool ini bersifat *read-only* (hanya mengembalikan kontrak JSON UI); penulisan ke register tetap melewati `ula_register_intake` / `ula_update_intake_status` yang diproteksi capability `ula_write_register`.
