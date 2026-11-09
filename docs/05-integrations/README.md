# 05-integrations — Ekosistem Layanan Pihak Ketiga

> Panduan integrasi dan penggunaan layanan eksternal untuk memperluas kapabilitas MCP Unified.

---

## 🧩 Integrasi Utama (Core Connectors)

| File | Deskripsi |
|------|-----------|
| [`01-gemini-intelligence.md`](./01-gemini-intelligence.md) | Integrasi Gemini CLI 2.0 untuk penalaran kompleks dan pemrosesan multimodal. |
| [`02-telegram-communication.md`](./02-telegram-communication.md) | Panduan bot Telegram, notifikasi otomatis, dan interaksi jarak jauh. |
| [`03-vision-ocr-processing.md`](./03-vision-ocr-processing.md) | Pemanfaatan model Vision (Qwen/MiniCPM) dan ekstraksi teks (OCR). |
| [`04-network-discovery.md`](./04-network-discovery.md) | Mekanisme penemuan layanan di LAN, portabilitas sistem, dan akses MeshCentral. |
| [`05-google-drive-integration.md`](./05-google-drive-integration.md) | Standar operasional OAuth2 Desktop Flow untuk interaksi Google Drive personal. |
| [`06-canva-connect-api.md`](./06-canva-connect-api.md) | Integrasi Canva Connect API untuk pembuatan presentasi dan manajemen aset desain. |
| [`07-document-ai-integration.md`](./07-document-ai-integration.md) | Generic Multi-PDF Table Extraction via Google Cloud Document AI (dual-runtime: Colab + MCP). |
| [`08-serena-orchestrator-guide.md`](./08-serena-orchestrator-guide.md) | Panduan Operasional Serena MCP (LSP & Symbol Intelligence) & Multi-Repo Instance Pool. |
| [`09-authoritative-government-sources-registry.md`](./09-authoritative-government-sources-registry.md) | Standarisasi 5 Klaster Sumber Data Resmi Pemerintah (G2G & G2C) untuk Authoritative Grounding AI. |
| [`10-srikandi-automation-and-crawler.md`](./10-srikandi-automation-and-crawler.md) | Integrasi, SOP Multi-Tenant Chatbot, dan Roadmap Perbaikan Srikandi Crawler. |
| [`11-storytold-wordcraft-engine.md`](./11-storytold-wordcraft-engine.md) | Integrasi Engine Storytold (WordCraft) murni Rust untuk inspeksi visual layout dan konversi PDF instan (< 50ms). |

---

## 🗂️ Referensi Teknis & Riset

### 👁️ [Vision Research](./vision-research/)
Hasil pengujian mendalam model vision:
- Perbandingan MiniCPM vs Qwen-VL.
- Optimasi prompt visual dan multimodal usage.

### 📄 [OCR Technical](./ocr-technical/)
Implementasi ekstraksi dokumen:
- Panduan deployment Mindee docTR.
- Riset Hybrid OCR untuk dokumen kompleks (tabel, surat resmi).

### ⚙️ [Specialized Services](./specialized/)
Konektor khusus untuk workflow tertentu:
- **DMS**: Document Management System integration.
- **LAN Distributed**: Arsitektur server terdistribusi.
- **Tailscale Access**: [Tailscale Access Setup Guide](./specialized/tailscale-access-setup.md).
- **Audits**: Hasil audit integrasi Gemini dan Telegram.

---

## 🛠️ Cara Menambah Integrasi Baru

1.  Pilih kategori yang sesuai (AI, Comm, Visual, atau System).
2.  Buat dokumen panduan penggunaan di folder utama atau sub-folder spesifik.
3.  Daftarkan tool terkait di Registry MCP Unified.
4.  Update `README.md` ini untuk menyertakan konektor baru.

---

*Terakhir Diperbarui: 2026-08-04*
