# Audit UX LibreChat & Rencana Implementasi Pola Gemini Chat

> **Tanggal:** 18 November 2026  
> **Status:** ✅ Selesai Diimplementasikan (Fase 1–2 terpasang pada `mcp-office`, `satria-mcp`, dan `librechat.yaml` / Agents)  
> **Baseline Terkait:** Commit `27ec1e9` (`ula-loket`), `25cca0e` (`satria-mcp`), `399266b` (`librechat.yaml`)

---

## 1. Konteks & Tujuan

Setelah penguatan baseline pada `ula-loket`, `satria-audit` (`ekstrak_dokumen(file_path="latest")`, Tier-0 PyMuPDF, formatter arketipe, rekonstruksi visual VLM), dan `satria-build` (terhubung ke `mcp-office`), sesi ini mengaudit kondisi empat menu utama Satria di `services/librechat/librechat.yaml` (`satria-riset`, `satria-naskah`, `satria-audit`, `satria-build`) serta layanan MCP pendukungnya (`mcp-office` dan `satria-mcp`).

Target peningkatan UX mengadopsi empat keunggulan antarmuka **Gemini Chat**:
1. **Pola Gemini Canvas:** pembaruan *artifact* secara *in-place* (menjaga `identifier` tetap agar tidak menumpuk tab baru) disertai 2–3 opsi tindak lanjut cepat di akhir balasan chat.
2. **Alur "Export to Docs":** menghubungkan keluaran `satria-audit` dan `satria-build` ke `mcp-office` (`write_docx` + `download_url`).
3. **Pemisahan Tegas Chat Bubble vs Panel Artifacts:** Chat Bubble hanya memuat ringkasan eksekutif 3–5 poin, sedangkan tabel besar, diagram Mermaid, draf lengkap, dan transkripsi halaman diletakkan di Panel Artifacts.
4. **Blok Grounding & Sumber Verifikasi Terstruktur:** khusus `satria-riset` dan `satria-audit` (nomor peraturan/pasal, halaman sumber, serta penandaan teks digital vs OCR/VLM).

---

## 2. Hasil Temuan Audit Kondisi Saat Ini

### 2.1 Audit Konfigurasi Menu di `services/librechat/librechat.yaml`

| Menu (`modelSpecs.list`) | Kondisi Saat Ini | Temuan Celah UX & Teknis |
|---|---|---|
| **`satria-riset`** (`L116–L130`) | `mcpServers: ['satria-pro']`, `artifacts: true`. `promptPrefix` masih berupa 1 kalimat instruksi umum tanpa SOP pemanggilan tool. | 1. Belum mengarahkan penggunaan `cari_regulasi`, `riset_cepat`, `cek_kewenangan_daerah`, atau `riset_mendalam`.<br>2. Belum memisahkan ringkasan Chat Bubble (3–5 poin) vs matriks/tabel komparasi di Panel Artifacts.<br>3. Belum memiliki blok **Grounding & Sumber Verifikasi**.<br>4. Belum ada aturan *in-place update* artifact dan 2–3 opsi tindak lanjut cepat. |
| **`satria-naskah`** (`L131–L145`) | `mcpServers: ['satria-pro', 'mcp-office']`, `artifacts: true`. Sudah memandu `lookup_struktur_bangda`, `lookup_kode_klasifikasi_surat`, `compose_naskah_dinas_skeleton`, dan `download_url`. | 1. Belum memanfaatkan Panel Artifacts dengan `identifier` tetap untuk pratinjau/iterasi draf naskah dinas.<br>2. Belum membatasi Chat Bubble ke ringkasan 3–5 poin + tautan unduhan.<br>3. Belum menutup balasan dengan 2–3 opsi tindak lanjut cepat. |
| **`satria-audit`** (`L146–L160`) | `mcpServers: ['satria-pro', 'mcp-office']`, `artifacts: true`. Sudah mewajibkan `ekstrak_dokumen(file_path="latest", async_mode=false)`, `cek_kewenangan_daerah`, dan `:::artifact{identifier="satria-audit-result" ...}`. | 1. Belum mengunci pembaruan *in-place* pada `identifier="satria-audit-result"` saat revisi/audit lanjutan.<br>2. Belum ada SOP **"Export to Docs"** (`write_docx` + `download_url`).<br>3. Belum ada batasan tegas 3–5 poin eksekutif di Chat Bubble dan 2–3 opsi tindak lanjut cepat.<br>4. Belum mewajibkan blok **Grounding & Sumber Verifikasi** (pasal, halaman sumber, dan status teks digital vs OCR/VLM). |
| **`satria-build`** (`L161–L175`) | `mcpServers: ['satria-pro', 'mcp-office']`, `artifacts: true`. Sudah memandu `lookup_struktur_bangda`, `ekstrak_dokumen(file_path="latest")`, format Mermaid/HTML, dan `:::artifact{identifier="satria-build-output" ...}`. | 1. Belum ada instruksi pembaruan *in-place* (`identifier` tetap saat iterasi visual) sehingga berisiko menumpuk tab Artifacts baru.<br>2. Belum ada alur **"Export to Docs"** untuk mengekspor ringkasan/dokumentasi arsitektur ke `.docx` via `write_docx`.<br>3. Belum ada format standar Chat Bubble (ringkasan 3–5 poin + 2–3 opsi tindak lanjut cepat). |

### 2.2 Audit Backend MCP Pendukung

1. **`write_docx` di `mcp-office` belum menghasilkan `download_url`:**
   - Pada `servers/office/tools/office_primitives.py` (`OfficeWriteDocxTool.execute`, L70–L99), tool memanggil `shared.office.docx_handler.write_docx(...)` lalu langsung mengembalikan `ToolResult.success(data)` **tanpa** memanggil `build_signed_download_url` (`servers/office/tools/download_signer.py`, L20–L33).
   - Saat ini `build_signed_download_url` baru dipanggil oleh `generate_nota_dinas` dan `generate_surat_dinas` di `servers/office/tools/naskah_dinas_tools.py`.
   - Dampaknya: jika `satria-audit` atau `satria-build` memanggil `write_docx` untuk menyimpan dokumen ke `/home/aseps/MCP/storage/naskah_dinas_output/<nama>.docx`, respons tool belum menyertakan tautan `download_url` siap klik.

2. **Metadata Grounding pada `ekstrak_dokumen` di `satria-mcp` belum seragam:**
   - Jalur Tier-0 (`pymupdf_tier0_structured` di `services/satria-mcp/src/document_formatter.py`, L185–L226) sudah menampilkan arketipe, metode, dan rasio halaman.
   - Jalur VLM dan `docTR_layout` di `services/satria-mcp/src/upstream_bridge.py` (L340–L435) menampilkan header ringkas yang berbeda format dan belum menyertakan satu objek ringkas terstruktur (mis. `grounding_summary`) yang secara eksplisit menandai sumber (`digital_native` vs `ocr_doctr` vs `vlm_visual`) dan cakupan halaman.

---

## 3. Saran Perbaikan

1. **Standarisasi `OfficeWriteDocxTool` (`mcp-office`):**
   - Tambahkan pemanggilan `build_signed_download_url(Path(file_path))` pada `OfficeWriteDocxTool.execute` bila berkas berhasil ditulis di `storage/naskah_dinas_output/`, sehingga `write_docx` mengembalikan `download_url` (konsisten dengan `naskah_dinas_tools.py`).
2. **Standarisasi `grounding_summary` pada `ekstrak_dokumen` (`satria-mcp`):**
   - Kembalikan field terstruktur `grounding_summary` pada seluruh jalur ekstraksi (`Tier-0`, `docTR`, dan `VLM`) agar model pada `satria-audit` selalu memiliki rujukan pasti mengenai jenis sumber teks (Digital Native vs OCR/VLM), nama berkas, dan halaman sumber.
3. **Penerapan 4 Pilar UX pada `promptPrefix` di `services/librechat/librechat.yaml`:**
   - Tetapkan `identifier` artifact yang konsisten per menu:
     - `satria-riset` → `satria-riset-canvas` (`text/markdown`)
     - `satria-naskah` → `satria-naskah-draft` (`text/markdown`)
     - `satria-audit` → `satria-audit-result` (`text/markdown`)
     - `satria-build` → `satria-build-output` (`application/vnd.mermaid` / `text/html` / `image/svg+xml`)
   - Wajibkan pembaruan *in-place* (menggunakan `identifier` yang sama saat pengguna meminta revisi/pendalaman).
   - Pisahkan Chat Bubble (ringkasan eksekutif 3–5 poin + tautan `download_url` bila ada + 2–3 opsi tindak lanjut cepat) dari Panel Artifacts (tabel besar, diagram, draf utuh, transkripsi per halaman).
   - Wajibkan alur **Export to Docs** (`write_docx` → `/home/aseps/MCP/storage/naskah_dinas_output/<nama>.docx` → tampilkan `download_url`) pada `satria-audit` dan `satria-build`.
   - Wajibkan blok **Grounding & Sumber Verifikasi** pada `satria-riset` (nomor peraturan/pasal/sumber web) dan `satria-audit` (pasal/bagian, halaman sumber, dan label `Teks Digital` vs `OCR/VLM`).

---

## 4. Rencana Implementasi Bertahap & Proses Eksekusi

### Fase 1 — Backend Support (`mcp-office` & `satria-mcp`)
- **Langkah 1.1:** Perbarui `OfficeWriteDocxTool.execute` di `servers/office/tools/office_primitives.py` untuk menyertakan `download_url` via `build_signed_download_url` saat `file_path` berada di `storage/naskah_dinas_output/`.
- **Langkah 1.2:** Tambahkan unit test di `servers/tests/test_office_server.py` untuk memastikan `write_docx` mengembalikan `download_url` (dan tetap `None`/tidak muncul bila di luar `OUTPUT_DIR`).
- **Langkah 1.3:** Tambahkan `grounding_summary` di `services/satria-mcp/src/upstream_bridge.py` pada jalur Tier-0, VLM, dan docTR, lalu tambahkan asersi pada `services/satria-mcp/tests/test_audit_extract_latest.py`.
- **Kriteria Selesai Fase 1:** Seluruh unit test `test_office_server.py` dan `services/satria-mcp/tests/` lulus hijau.

### Fase 2 — Pembaruan UX `librechat.yaml`
- **Langkah 2.1:** Perbarui `promptPrefix` pada `satria-riset`, `satria-naskah`, `satria-audit`, dan `satria-build` di `services/librechat/librechat.yaml` sesuai 4 pilar desain di Bagian 3.
- **Langkah 2.2:** Pertahankan seluruh konfigurasi model, `mcpServers`, `conversation_starters`, dan `ula-loket` yang sudah stabil.
- **Kriteria Selesai Fase 2:** Validasi sintaks YAML bersih tanpa error parsing dan seluruh instruksi SOP terjaga konsisten.

### Fase 3 — Verifikasi Akhir & Sinkronisasi Layanan
- **Langkah 3.1:** Jalankan `make gate` atau rangkaian test terdampak (`pytest servers/tests/test_office_server.py services/satria-mcp/tests/`).
- **Langkah 3.2:** Commit perubahan kode secara atomik (terpisah antara backend MCP dan konfigurasi LibreChat).
- **Langkah 3.3:** Catat kebutuhan restart layanan (`mcp-office-server`, `satria-mcp`, dan `librechat`) untuk menerapkan perubahan di runtime produksi.

---

## 5. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| `promptPrefix` terlalu panjang memakan token konteks awal | Respons model melambat atau terpotong pada model dengan konteks kecil | Susun `promptPrefix` padat, bernomor, dan fokus pada aturan perilaku inti tanpa contoh panjang berulang. |
| Model menuliskan nama file di luar `storage/naskah_dinas_output/` saat memanggil `write_docx` | `build_signed_download_url` mengembalikan `None` sehingga `download_url` tidak tersedia | Tegaskan path tujuan wajib `/home/aseps/MCP/storage/naskah_dinas_output/<nama_file>.docx` di `promptPrefix` `satria-audit` dan `satria-build`. |
| Perubahan `librechat.yaml` atau Python server tidak aktif sebelum service di-restart | Perilaku lama masih muncul saat diuji di UI LibreChat | Sertakan checklist verifikasi dan perintah restart terarah setelah Fase 2 selesai. |
