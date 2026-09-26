# TASK-129: Integrasi Serena MCP Engine ke dalam Legal Agent Suite (Policy-as-Code & AST Normative Intelligence)

**Dibuat:** 2026-09-02  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity AI Agent  

---

## Deskripsi

Mengintegrasikan kapabilitas **Serena MCP Server (v1.7.0)** ke dalam ekosistem **Legal Agent Suite** guna memperkuat:
1. **Policy-as-Code (PaC) Real-AST Verification**: Menghubungkan verifikasi formula regulasi daerah (seperti formula pembagian ADD pada Perbup Purbalingga No. 1/2026 atau BHPR pada Perbup No. 5/2026) langsung ke AST source code aplikasi pemda (SIP-DADES, SIKERJA, SIMDA) via `SerenaInstancePool` (Port 8200–8220).
2. **Cross-Article Dependency Graph**: Membangun peta relasi ketergantungan antar-pasal berbasis konsep *symbol intelligence* (*caller-callee* pasal) untuk mendeteksi dampak amandemen/derogasi norma secara deterministik.
3. **Precision Legal Drafting Patching**: Menerapkan koreksi draf pasal yang *ultra vires* secara presisi tanpa merusak hierarki ayat, huruf, angka, dan format naskah hukum menggunakan mekanisme *safe AST-level patching*.
4. **Dual GPU Remote Offloading**: Memastikan proses komparasi tebal dapat dialihkan ke Google Colab Remote GPU (`serena.supd2.net:8009` & `ollama.supd2.net`) untuk menjaga efisiensi memori lokal WSL2.

---

## Acceptance Criteria & Subtasks

### 📌 Subtask 129-A: Real AST Policy-as-Code Engine (`policy_as_code_verifier.py`)
- [x] Sambungkan `policy_as_code_verifier.py` dengan klien Serena MCP (`find_symbol`, `get_symbols_overview`).
- [x] Implementasikan auto-discovery fungsi kalkulasi pada target codebase pemda (misal `calculate_add_perbup`, `hitung_bhpr`, `kalkulasi_pbb_p2`) alih-alih mengandalkan mock string.
- [x] Validasi kecocokan pembobotan dan batas ambang batas (threshold) norma hukum terhadap ekspresi AST bahasa pemrograman (Python/TypeScript).

### 📌 Subtask 129-B: Normative Dependency Graph Builder
- [x] Bangun modul ekstraktor rujukan silang pasal (contoh: *"sebagaimana dimaksud dalam Pasal X ayat Y"*).
- [x] Representasikan pohon ketergantungan norma hukum menjadi graf terstruktur (*Dependency Tree*) untuk mendukung Dimensi 3 (Potensi Disharmoni) dan Dimensi 4 (Kejelasan Rumusan) BPHN.

### 📌 Subtask 129-C: Safe Clause Drafting & Patching Bridge
- [x] Sediakan fungsi rekomendasi perbaikan redaksional pasal menggunakan pendekatan *AST-like Structured Document Replacement*.
- [x] Pastikan perubahan teks pasal tidak merusak konsistensi indentasi, penomoran ayat, dan format baku Lampiran/Batang Tubuh Perda/Perbup.

### 📌 Subtask 129-D: Multi-Instance Pool & Remote Colab GPU Synergy
- [x] Pastikan pemanggilan Serena terisolasi per repository melalui `SerenaInstancePool` (Port 8200–8220) agar tidak terjadi *cache thrashing*.
- [x] Tambahkan verifikasi fallback ke endpoint remote Colab (`https://serena.supd2.net/sse`) saat inferensi GPU diperlukan.
- [x] Siapkan test suite otomatis (`scripts/test_task129_serena_legal_integration.py`) untuk memvalidasi seluruh alur kerja.

---

## Dependensi

- **Depends on:**
  - `TASK-127` (Legal Agent Multi-Dimension Reasoning Graph & Precedent Memory)
  - `TASK-128` (Roadmap Sinergi Ekosistem MCP Tools untuk Penguatan Legal Agent)
  - `TASK-121` (Google Colab Remote GPU & Serena SSE Integration)
- **Blocks:** None

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| **Memory Bloat di WSL2** | Gunakan `SerenaInstancePool` terisolasi, nonaktifkan `marksman` LSP pada workspace besar, dan offload proses ke Colab GPU jika diperlukan. |
| **Pencemaran LTM** | Patuhi Aturan Emas: Serena hanya untuk ekstraksi AST/simbol; seluruh laporan dan memori hukum wajib disimpan ke `mcp-unified` namespace `legal_agent` di `storage/admin_data/ltm_snapshots/`. |
| **Domain Mismatch (Teks Bebas vs Code)** | Batasi penggunaan Serena murni pada *Policy-as-Code* (inspeksi kode aplikasi) dan parsing struktur berhierarki, bukan NLP teks mentah. |

---

## Log Progres

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-09-02 | ACTIVE | Antigravity AI Agent | Task dibuat berdasarkan hasil eksplorasi LTM dan perancangan integrasi Serena ke Legal Agent Suite. |
| 2026-09-02 | COMPLETED | Antigravity AI Agent | Seluruh subtask 129-A s/d 129-D selesai diimplementasikan, 14 tools Legal Suite terdaftar, dan lulus 100% test suite otomatis `test_task129_serena_legal_integration.py`. |
