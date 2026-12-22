# TASK-303: Adopsi Arsitektur Hybrid Web Chat vs WhatsApp Baileys Bot (UX Feedback, Smart Export & Canvas Bridge)

**Dibuat:** 2026-10-29  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  
**Rujukan Dokumen:** `Batasan Web Chat vs Baileys Bot.pdf` (OneDrive PUU BANGDA 2026)

---

## 1. Latar Belakang & Rasional

Berdasarkan telaah mendalam terhadap dokumen rujukan *"Batasan Web Chat vs Baileys Bot.pdf"*, ditemukan tantangan struktural dan disparitas antarmuka antara **Web Chat AI (Gemini/ChatGPT/Open WebUI)** dengan **WhatsApp Instant Messenger (via Baileys Multi-Device)**:

1. **Keterbatasan UX Native WhatsApp:**
   - Tidak mendukung *token streaming* secara native.
   - Keterbatasan Markdown (tidak mendukung rendering tabel kompleks, heading HTML/Markdown `#`, LaTeX, atau syntax highlighting).
   - *Interactive Buttons / List Messages* sering di-deprecate atau diblokir oleh Meta pada library client unofficial.
   - Antarmuka chat bersifat linear tanpa sidebar percabangan sesi (*session threads*).

2. **Pola Solusi Arsitektur Hybrid (WhatsApp + Rich Web Canvas):**
   - Menempatkan **WhatsApp (Baileys)** sebagai *Front-Desk & Context Collector* (akses teks cepat, audio PTT/Whisper, foto/dokumen kamera, serta mention grup koordinasi).
   - Menempatkan **Web App Canvas** sebagai *Rich Execution & Visualization Layer* (editor markdown live, tabel interaktif berfilter/sortir, diagram Mermaid, serta generator ekspor dokumen).
   - Keduanya dihubungkan oleh **Shared State (Redis / PostgreSQL) & WebSocket**, serta pengiriman token sesi sekali pakai (*One-Time Access Link*) dari WhatsApp ke Canvas.
   - Penambahan loop umpan balik (*Export-back to WA*): pengguna dapat menyelesaikan draf di Web Canvas dan menekan tombol kirim langsung ke chat WhatsApp dalam format `.docx` / `.xlsx` melalui webhook Baileys.

---

## 2. Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` sebelum memodifikasi file backend/bot berukuran >100 baris.
- [ ] (Wajib) Mengikuti prinsip *Storage Isolation*: data sementara, state ekspor, dan artefak disimpan di `storage/` atau `logs/`, bukan direktori source code.
- [ ] Implementasi **UX Visual Feedback di Baileys** (`services/whatsapp-bot-ai/index.js`):
  - Dukungan pengiriman reaksi emoji kontekstual (`🔍` saat memanggil tool RAG/Search, `🧠` saat LLM reasoning, `✅` saat output siap dikirim).
  - Pemanfaatan `sendPresenceUpdate('composing')` yang konsisten selama orkestrasi AI berjalan.
- [ ] Implementasi **Smart Truncation & Office Formatter Fallback**:
  - Deteksi tabel Markdown atau teks panjang (>2.000 karakter).
  - Konversi otomatis tabel besar menjadi dokumen spreadsheet (`.xlsx`) atau dokumen (`.docx`) memanfaatkan tool MCP Office yang sudah ada (`tools/office/`).
  - Pengiriman file hasil render ke WhatsApp melalui endpoint `/webhook/whatsapp` di port 3001.
- [ ] Desain & Spesifikasi **Canvas Bridge Dua Arah (State Sync)**:
  - Skema data sesi Redis/DB untuk berbagi konteks antara `jid` WhatsApp dan `canvas_id`.
  - Endpoint `/w/{canvas_id}?t={access_token}` untuk menelaah naskah dinas/tabel tanpa batasan chat WA.
  - Endpoint push balik dari Canvas ke room WhatsApp pengirim.

---

## 3. Rencana Implementasi Bertahap (Subtasks)

### Subtask 303-A: Baileys UX Enhancements & Real-time Feedback
- [ ] Tambahkan helper emoji reaction pada `services/whatsapp-bot-ai/index.js` menggunakan method `sock.sendMessage(jid, { react: { text: emoji, key: msgKey } })`.
- [ ] Integrasikan hook lifecycle event dari `services/ai-orchestrator`:
  - `on_tool_start` ➔ emit status reaction `🔍`.
  - `on_reasoning` ➔ emit status reaction `🧠`.
  - `on_complete` ➔ emit status reaction `✅`.

### Subtask 303-B: Formatter Cerdas & Fallback Dokumen Otomatis
- [ ] Tingkatkan formatter `services/whatsapp-bot-ai/formatter.js` untuk mendeteksi blok tabel markdown `|---|---|`.
- [ ] Jika tabel melebihi batas baca nyaman chat (misal >4 kolom atau >5 baris), buat utilitas konversi via MCP Office / python generator untuk menghasilkan file `.xlsx` / `.docx` di `storage/generated_docs/`.
- [ ] Kirim file dokumen biner tersebut ke WhatsApp sebagai dokumen lampiran (`documentMessage`) dengan teks ringkasan eksekutif di body chat.

### Subtask 303-C: Spesifikasi & Implementasi Canvas Synchronization Bridge
- [ ] Rancang skema state sesi Redis/DB: `canvas:{canvas_id}` berisi `raw_context`, `artifact_markdown`, `structured_table`, `chart_data`, dan `jid`.
- [ ] Sediakan rute API backend untuk meng-generate tautan sekali pakai (*One-Time Link*) saat respon analisis hukum/DIM naskah terlalu tebal untuk WhatsApp:
  `🔗 Buka dan sunting naskah lengkap di Canvas: https://satria.internal/w/{canvas_id}?t={token}`.
- [ ] Buat handler webhook pada Baileys bot untuk menerima trigger aksi `send_to_whatsapp` dari Web Canvas.

---

## 4. Dependensi

- **Depends on:**
  - `TASK-108`: Migrasi WAHA ke Baileys (selesai).
  - `TASK-301`: SATRIA WhatsApp Whitelist & PDF Concierge.
  - `tools/office/`: Modul konversi DOCX & XLSX pada `core/mcp-unified`.
- **Blocks:** None

---

## 5. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Rate limiting atau ban dari Meta akibat pembaruan reaction/edit message terlalu agresif | Terapkan debounce interval (minimal 1.5–2 detik) dan batasi reaksi emoji hanya pada event transisi state utama. |
| Kebocoran dokumen Canvas jika link dibagikan sembarangan | Terapkan Access Token bertenggat waktu (*TTL expires* dalam 1–2 jam) dan validasi nomor `jid` pengakses. |
| Overhead server saat konversi dokumen XLSX/DOCX dalam jumlah besar | Gunakan antrean asinkron (`send_queue.js`) dan caching file ter-render di `storage/generated_docs/`. |

---

## 6. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-29 | BACKLOG | Antigravity | Task diinisiasi berdasarkan telaah dokumen arsitektur `Batasan Web Chat vs Baileys Bot.pdf`. |

