# Product Requirements Document (PRD): Satria Cognitive Assistant

> **Versi**: 2.2.0 (Arsitektur Riil / Production Baseline)  
> **Status**: Aktif — Fase Observasi Shadow (Layer 1, 3, dan 5 Selesai 100%)  
> **Terakhir Diperbarui**: 2026-10-06  
> **Service Systemd**: `satria-cognitive-webhook.service` (Port 8105, User `aseps`)

---

## 1. Visi & Latar Belakang
**Satria** berevolusi dari sekadar bot WhatsApp berbasis *rule-based* biasa menjadi **Asisten Kognitif Berbasis Multi-Agent System (MAS)** di lingkungan Kementerian Dalam Negeri (Kemendagri). Satria bertindak sebagai antarmuka percakapan utama bagi aparatur sipil negara dan masyarakat dalam mengakses informasi hukum, tata naskah dinas, regulasi operasional, dan pemrosesan dokumen resmi berbasis *Single Source of Truth* (SSOT).

---

## 2. Tujuan Bisnis (Objectives)
1. **Pelayanan Informasi Hukum Akurat**: Memberikan respons operasional yang didasarkan pada **60 Regulasi Operasional Kemendagri Otentik** (berdasarkan struktur OTK Permendagri No. 9 Tahun 2025 dan JDIH Kemendagri/BPK).
2. **Otomatisasi Tugas Berat (Cloud-First OCR)**: Menangani ekstraksi teks dokumen tebal dan lembar disposisi tanpa membebani CPU/RAM lokal, didelegasikan secara mutlak ke **RunPod Serverless GPU Workers** (mematuhi protokol `AGENTS.md §13`).
3. **Personalisasi & Retensi Memori Terisolasi**: Mengingat identitas, jabatan, dan riwayat obrolan pengguna WhatsApp (berdasarkan nomor HP / JID) menggunakan **MemForge Native LTM** dengan kepatuhan ketat **Zero-Leakage Policy**.
4. **Resiliensi Operasional & Transisi Nir-Gangguan**: Menggunakan arsitektur *Strangler Fig Pattern* di mana bot lama dan arsitektur kognitif baru berjalan berdampingan dalam mode observasi bayangan (*Shadow Mode*) sebelum pengalihan penuh (*Full Cutover*).

---

## 3. Lingkup Fitur Utama (Scope & Status Realisasi)

### 3.1. Fitur Kognitif & Memori (Layer 5) — [STATUS: 100% AKTIF]
*   **Long-Term Memory (LTM)**: Satria mengelola memori persisten di PostgreSQL 16 (tabel `memories`) melalui modul [`src/memory_manager.py`](file:///home/aseps/MCP/workspace/satria-bot/src/memory_manager.py) pada namespace eksklusif `bot:satria:memory`.
*   **Zero-Leakage Policy**: Setiap memori diindeks dengan pengenal pengguna (`sender_id`). Pengguna B tidak dapat mengakses memori Pengguna A.
*   **Penilaian Kepentingan Dinamis**: Kuantisasi otomatis teks obrolan dengan penentuan skor *importance* (0.0 – 1.0) berbasis entitas unit kerja dan instruksi pengguna.

### 3.2. Pengetahuan Hukum & RAG Semantik (Layer 1 & 3) — [STATUS: 100% AKTIF]
*   **Knowledge Base 60 Regulasi Otentik**: 60 dokumen regulasi hasil kurasi dan rekonsiliasi Agent Vane tersimpan di PostgreSQL 16 pgvector pada namespace resmi `puu:regulasi:operasional` (dimensi 768 `nomic-embed-text` via Ollama).
*   **Semantic RAG Engine**: Query bahasa alami diproses oleh [`src/handlers/rag_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/rag_handler.py) dengan dukungan *semantic caching* Redis (`rag:cache:puu:regulasi:operasional:*`) untuk latensi sub-detik.

### 3.3. Pemrosesan Media & Dokumen (Layer 5) — [STATUS: 100% AKTIF]
*   **Delegasi RunPod GPU Serverless**: Modul [`src/handlers/ocr_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/ocr_handler.py) memproses gambar scan (PNG/JPG) ke endpoint `s1dfdtqol2p7ix` (`runpod_ocr_process`) dan PDF tebal multi-halaman ke endpoint `lhpduw3m4ro1w1` (`runpod_process_heavy_document`).
*   **Storage Isolation**: Seluruh lampiran media pengguna diunduh sementara ke [`storage/satria_data/inbox/`](file:///home/aseps/MCP/storage/satria_data/inbox/) dan dirotasi otomatis via pembersihan berkala (`cleanup_old_inbox_files`).

### 3.4. Komunikasi Outbound & Integrasi Gateway (Layer 5) — [STATUS: 100% AKTIF]
*   **WhatsApp Outbound Client**: Modul [`src/whatsapp_client.py`](file:///home/aseps/MCP/workspace/satria-bot/src/whatsapp_client.py) menyediakan antarmuka asinkron (`httpx.AsyncClient`) ke Baileys Gateway port 3001 (`/webhook/whatsapp`) dengan otentikasi `X-Webhook-Secret`.
*   **Pengiriman Multi-Format**: Mendukung balasan teks gelembung obrolan, mention peserta grup, serta pengiriman berkas lampiran HTML/PDF telaah resmi.

### 3.5. Remote Admin Sandbox & Android Streaming API (Layer 5) — [STATUS: TAHAP RFC-004]
*   **Dual-Tier Sandbox Runner**: Eksekusi perintah CLI dan skrip pemeliharaan terisolasi via Tier 1 (`execution/sandbox_runner.py` virtualenv lokal) dan Tier 2 (Docker ephemeral container).
*   **OpenAI-Compatible Streaming API**: Endpoint HTTP SSE (`/api/v1/chat/completions`) untuk streaming token real-time ke aplikasi Android mobile (ChatGPT-like UI) dengan otentikasi JWT Superadmin.
*   **Human-in-the-Loop Guard**: Interseptor tindakan sensitif yang memerlukan konfirmasi eksplisit dari pengguna sebelum perintah destruktif dijalankan.

### 3.6. Batasan Produk (Out of Scope & Guardrails)
*   Satria **tidak diizinkan** melakukan DML penulisan/modifikasi (INSERT/UPDATE/DELETE) pada Master Data Regulasi Kemendagri (`knowledge_documents`). Akses data regulasi murni *Read-Only*.
*   DILARANG keras menjalankan model inferensi visi lokal berat (seperti LLaVA lokal) di server produksi guna mencegah kehabisan memori.
*   DILARANG mengeksekusi instruksi dengan akses `sudo` di dalam workspace (seluruh proses berjalan sebagai `aseps:aseps`).
*   Eksekusi CLI di luar akun Superadmin Asep otomatis diblokir oleh middleware RBAC.

---

## 4. User Personas & Pola Interaksi
1. **Pegawai Kemendagri / Pemda (Pengguna WhatsApp)**: Mengirimkan pertanyaan aturan dinas (Naskah Dinas, APBD, SIPD, Pilkades, Keuangan Desa, IKD) atau mengunggah foto lembar disposisi/surat tugas.
2. **Administrator / Supervisor AI (DevOps)**: Memantau log shadow real-time di `storage/admin_data/satria_shadow/shadow_events.jsonl`, mengaudit skor relevansi RAG, dan melakukan peremajaan regulasi via skrip batch.

---

## 5. Metrik Kesuksesan (KPIs & Benchmark Produksi Teruji)
*   **Akurasi Temu-Balik Regulasi**: > 75% cosine similarity terhadap Seed Data 60 Regulasi Otentik pada probe resmi JDIH.
*   **Latensi Respons Upstream Proxy**: < 10 ms (terukur riil: 3.6 – 8.7 ms pada trafik produksi live).
*   **Latensi Temu-Balik Memori (LTM Recall)**: < 50 ms (terukur riil: 18 – 29 ms via PostgreSQL).
*   **Latensi Ekstraksi Dokumen / OCR**: < 25 detik per halaman dokumen scan tebal melalui RunPod GPU Serverless (terukur riil: 18.8 – 20.8 detik).
*   **Isolasi Kebocoran Memori (Zero-Leakage Rate)**: 0% kebocoran memori antar nomor telepon pengguna.
