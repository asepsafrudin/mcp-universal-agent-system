# TASK-128: Roadmap Sinergi Ekosistem MCP Tools untuk Penguatan Legal Agent

**Dibuat:** 2026-09-02  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity AI Agent  

---

## Deskripsi

Memanfaatkan dan mengintegrasikan perkakas (*tools*) eksisting dalam ekosistem MCP Server (RAG Knowledge Base, Korespondensi Relasional, Engine Visualisasi Canvas, Scheduler Lifecycle, WhatsApp Alert Bot, dan Code Symbol Engine) guna melipatgandakan kapabilitas, keandalan verifikasi, dan penyajian eksekutif dari **Legal Agent**.

---

## Roadmap Fase Integrasi & Acceptance Criteria

### 📌 Fase 1: Multi-Tier Auto-Ingestion & Visual Radar Chart
- [x] **128-A: Multi-Tier OCR Pipeline Ingestion**
  - Implementasikan `document_ingestion.py` dengan fallback cascade: Digital Text (pypdf) ➔ Unified MCP OCR (DocTR/PP-StructureV3) ➔ Local Tesseract Fallback.
  - Sediakan caching terisolasi di `storage/admin_data/ocr_cache/` dan normalisasi path lintas OS (Windows `C:\...` ke WSL `/mnt/c/...`).
  - Teruji live pada Perbup No. 5 Tahun 2026 (BHPR).
- [x] **128-B: Visual Radar Chart & Policy Brief Canvas (`render_chart`)**
  - Integrasikan generator grafik radar/spider 6-dimensi untuk memvisualisasikan skor doktrin (Filosofis, Sosiologis, Normatif, BPHN, RIA, Konstitusional).
  - Buat artefak visual otomatis di `<appDataDir>/brain/<conversation-id>/policy_brief.md` dan viewer HTML di `storage/reports/`.

---

### 📌 Fase 2: Deep Verification via Knowledge RAG & Historical Memos
- [x] **128-C: Authentic Statutory Cross-Referencing (`knowledge_search`)**
  - Hubungkan Pass 2 (Konstitusional/HUM) dan Pass 1 (Normatif) dengan `knowledge_search` namespace `legal_regulations` dan `putusan_pengadilan`.
  - Tarik bunyi otentik pasal UU induk secara kata-per-kata untuk mengeliminasi potensi distorsi teks delegasi.
- [x] **128-D: Historical Correspondence & Ministerial Guidance Alignment (`query_db`, `search_korespondensi`)**
  - Hubungkan evaluasi rancangan peraturan daerah dengan tabel `korespondensi_raw_pool` dan `surat_masuk`.
  - Verifikasi keselarasan materi muatan draf Perda/Perbup dengan Surat Edaran (SE) Menteri Dalam Negeri, Surat Fasilitasi Gubernur, dan catatan BPK terkait.

---

### 📌 Fase 3: Automated Monitoring, Policy-as-Code & Instant Red Alerts
- [x] **128-E: Regulation Lifecycle & Transitional Monitor (`scheduler_list_jobs`, Cron Registry)**
  - Daftarkan tugas terjadwal untuk memantau jatuh tempo pasal peralihan/masa transisi regulasi (misal deadline 31 Desember 2026 pada PP 24/2026).
  - Auto-evaluator berkala terhadap produk hukum baru yang terindeks dari JDIH BPK.
- [x] **128-F: WhatsApp High-Risk Legal Alert Dispatch (`whatsapp_get_status`)**
  - Kirimkan notifikasi *Instant Legal Red Alert* ke WhatsApp Group Bagian Hukum jika evaluasi mendeteksi status `⚠️ ULTRA VIRES / CACAT MATERIIL TINGGI`.
- [x] **128-G: Policy-as-Code Alignment (`symbol_search`, `symbol_index_library`)**
  - Cocokkan klausul formula matematis regulasi (misal formula alokasi ADD/BHPR) dengan kode logika aplikasi keuangan daerah (SIP-DADES) guna mencegah celah implementasi perangkat lunak.

---

## Dependensi

- Depends on: `TASK-127` (Legal Agent Multi-Dimension Reasoning Graph & Precedent Memory)
- Blocks: None

---

## Log Progres

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-09-02 | IN_PROGRESS | Antigravity AI Agent | Task dibuat berdasarkan blueprint sinergi tools ekosistem MCP. Subtask 128-A selesai. |
| 2026-09-02 | COMPLETED | Antigravity AI Agent | Seluruh subtask 128-A s/d 128-G selesai diimplementasikan dan diverifikasi via test suite otomatis `test_task128_full_synergy.py` |

