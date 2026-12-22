# Proposal & Arsitektur: Perluasan Definisi Satria Canvas & Sandbox Workspace

> **Status:** ✅ Selesai Diimplementasikan (Fase 1–3 terpasang: playbook agent, `draft_naskah_canvas`, dan `services/satria-canvas-sandbox` `:8113`)  
> **Tanggal:** 17 Desember 2026  
> **Terkait:** [`22-platform-ai-satria-librechat-mcp.md`](../02-architecture/22-platform-ai-satria-librechat-mcp.md) · [`18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md)  
> **Target Layanan:** `services/librechat` (`:3080`), `satria-mcp` (`:8107`), `mcp-office` (`:8017`), `mcp-ula` (`:8018`)

---

## 1. Latar Belakang & Tujuan

Pada implementasi awal Satria AI di atas LibreChat (`v1.3.17`), fitur panel samping (*Canvas*) hanya bergantung pada mekanisme bawaan **Artifacts** (`:::artifact{...} ... :::`). Pendekatan tersebut efektif untuk keluaran satu kali (*one-shot*), namun memiliki keterbatasan mendasar saat digunakan untuk penulisan naskah berulang (*iterative drafting*), pratinjau tata letak kedinasan, maupun pembuatan antarmuka analitik interaktif.

Dokumen ini mendefinisikan ulang konsep **Satria Canvas** secara lebih luas menjadi arsitektur **3 Lapisan** dengan mengintegrasikan:
1. Hasil audit empiris konfigurasi dan riwayat interaksi pada MongoDB `librechat_app`;
2. Referensi pola *Sandbox Workspace* modern (diambil dari arsip riset `workspace.tar`: Vite 6 + React 18 + Tailwind v4 + *iframe host-bridge*);
3. Ekosistem MCP modular yang sudah berjalan (`satria-mcp`, `mcp-office`, `mcp-ula`).

---

## 2. Audit Kondisi Eksisting (Fakta Terverifikasi)

Berdasarkan inspeksi terhadap `services/librechat/librechat.yaml`, `services/librechat/docker-compose.yml`, `scripts/ops/update_librechat_agent_artifacts.py`, serta koleksi `agents` dan `messages` di MongoDB `librechat_app` (17 Desember 2026):

1. **Mekanisme Artifacts Bawaan Bersifat *Full Rewrite*:**
   - LibreChat (`ghcr.io/librechat-ai/librechat-dev:latest`) tidak memiliki editor *block/diff* seperti Gemini Canvas atau ChatGPT Canvas.
   - Setiap revisi teks memaksa model menulis ulang seluruh isi blok `:::artifact{...}` dari awal hingga akhir. Dengan batas `max_tokens: 8192` pada endpoint OpenRouter (`services/librechat/librechat.yaml`), dokumen panjang rentan terpotong atau melambat saat direvisi berulang.
2. **Ketimpangan Playbook Antar-Agent (`librechat_app.agents`):**
   - Seluruh 5 agent aktif memakai `artifacts: "default"` dan model `google/gemini-3.8-flash`.
   - `SATRIA-ARTIFACTS-PLAYBOOK v1` baru terpasang pada 3 agent (`Riset Regulasi`, `Audit & Ekstraksi`, `Build & Diagram`), sedangkan **`Draft Naskah`** (`agent_gu-S3V5_MTc3Qp6ClOtR_`, panjang instruksi 833 karakter) dan **`Loket ULA Bangda`** (`agent_fMWRJes0vcb6Z7vk7XA-H`) belum tercakup oleh skrip `scripts/ops/update_librechat_agent_artifacts.py`.
   - Model langsung (non-Agent, mis. `qwen/qwen3.6-27b`) tidak memiliki SOP `:::artifact` sama sekali.
3. **Temuan Empiris dari Riwayat Percakapan (`librechat_app.messages`):**
   - *Unclosed artifact:* ditemukan respons yang membuka `:::artifact{...}` tanpa menutup `:::` di baris baru (mis. pada percakapan `bcf91369` dan `e8ea7037`), sehingga teks lanjutan terserap atau gagal terparsing rapi.
   - *Kebocoran konten ke chat utama:* pada percakapan `e5c6696e` (`Draft Naskah`), 1.966 dari 4.098 karakter (~48%) masih ditulis di luar blok `:::artifact`; pada `ff98a3cd` (`Riset Regulasi`), 2.550 dari 6.752 karakter berada di luar blok.
   - *Keterbatasan `text/markdown` untuk naskah resmi:* pratinjau Nota Dinas pada `Draft Naskah` dirender menggunakan tabel Markdown biasa di panel kanan, sehingga tidak merepresentasikan tata letak halaman A4/DOCX yang presisi.

---

## 3. Intisari Referensi Riset (`workspace.tar`)

Arsip riset `workspace.tar` merupakan template *Sandbox Workspace* (`sandbox-workspace`) berbasis **Vite 6.3.5 + React 18.2 + TypeScript 5.7 + Tailwind CSS v4.1.7** dengan dua pola arsitektur penting:

1. **Sinkronisasi Tema Host ↔ Sandbox via `postMessage`:**
   - Sebelum React di-mount, skrip inline di `index.html` mendeteksi apakah halaman berjalan di dalam `iframe` (`window.self !== window.top`) dan mendengarkan pesan `{ theme: "light" | "dark" }` dari jendela induk agar tema panel selalu selaras tanpa *flash of unstyled content*.
2. **Telemetri Error Runtime untuk *Self-Healing*:**
   - `window.addEventListener("error", ...)` menangkap error JS runtime secara terdeduplikasi dan mengirimkannya ke induk melalui:
     ```json
     {
       "type": "sandbox-runtime-error",
       "payload": { "message": "...", "filename": "...", "lineno": 0, "colno": 0, "stack": "..." }
     }
     ```
   - Pola ini memungkinkan agen AI menerima sinyal error aktual dari UI yang gagal dirender dan memperbaikinya secara otomatis.
3. **Pustaka Interaktif Siap Pakai:**
   - `recharts` (grafik/dashboard), `@dnd-kit/core` + `@dnd-kit/sortable` (*kanban* / penyusunan ulang *drag-and-drop*), `framer-motion`, `lucide-react`, `react-router-dom`, dan `@supabase/supabase-js`.

> **Catatan Konflik Port (Wajib Diperhatikan):**  
> Konfigurasi bawaan `vite.config.js` di `workspace.tar` memakai port `3000`. Pada `config/port-registry.json`, port `3000` sudah digunakan oleh `dashtu-supd-ii-frontend`. Implementasi Sandbox Workspace pada ekosistem ini **dilarang** memakai port `3000` dan wajib mendaftarkan port baru di kisaran `8000–8999` pada `config/port-registry.json` sebelum dijalankan.

---

## 4. Definisi Baru "Satria Canvas" (Arsitektur 3 Lapisan)

Satria Canvas didefinisikan sebagai **permukaan kerja persisten di sisi kanan percakapan** yang terbagi ke dalam tiga lapisan sesuai kebutuhan tugas pengguna:

```mermaid
flowchart LR
    USER[Pengguna di LibreChat :3080] --> AGENT[Persona Agent / Model]
    AGENT -->|Ringkasan 3-5 poin + Opsi Tindak Lanjut| CHAT[Kolom Chat Utama]
    AGENT -->|Mode 1: Dokumen| L1[Lapisan 1: Document Canvas<br/>Markdown / Pratinjau A4 HTML + Ekspor DOCX/PDF]
    AGENT -->|Mode 2: Visual| L2[Lapisan 2: Visual & Analytics Canvas<br/>Mermaid / SVG / HTML Chart via buat_visualisasi]
    AGENT -->|Mode 3: Aplikasi Mini| L3[Lapisan 3: Live App / Sandbox Canvas<br/>React / Sandbox Vite + Runtime Error Bridge]
    L1 -->|Generate Berkas Resmi| OFFICE[mcp-office :8017]
    L3 -.->|postMessage: theme & sandbox-runtime-error| USER
```

### Lapisan 1 — Document Canvas (Naskah & Regulasi)
- **Cakupan:** Nota Dinas, Surat Dinas, Notulensi Moderator, Matriks Perbandingan Pasal, Laporan Audit/Riset.
- **Standar Perilaku:**
  - Pembaruan *in-place* menggunakan `identifier` tetap per domain (`satria-naskah-draft`, `satria-riset-canvas`, `satria-audit-result`, `ula-digital-twin`).
  - Kolom chat dibatasi pada ringkasan eksekutif 3–5 poin, status grounding/sumber, tautan unduhan (`.docx`/`.pdf`), dan 2–3 opsi tindak lanjut cepat.
  - **Peningkatan yang direncanakan:** dukungan pratinjau `text/html` bergaya halaman A4 untuk naskah dinas serta mekanisme *section-based draft* (penyimpanan draf di sisi server/tool agar revisi parsial tidak memicu *full-rewrite* token berlebih).

### Lapisan 2 — Visual & Analytics Canvas
- **Cakupan:** Diagram alur/SOP/organisasi (`application/vnd.mermaid`), grafik & tabel interaktif (`text/html`), dan ilustrasi vektor (`image/svg+xml`).
- **Standar Perilaku:** Menggunakan tool `buat_visualisasi` untuk diagram/grafik tervalidasi dan menjaga `identifier` tetap (`satria-build-output` / `satria-visual-output`) saat iterasi.

### Lapisan 3 — Live App / Sandbox Canvas (Improvisasi Berbasis `workspace.tar`)
- **Cakupan:** Dashboard pemantauan SLA ULA interaktif, papan *kanban* tindak lanjut disposisi, simulator perbandingan pasal interaktif, dan mini-aplikasi internal.
- **Mekanisme:**
  - Jangka pendek: memanfaatkan `application/vnd.react` bawaan LibreChat dengan batasan komponen tunggal.
  - Jangka menengah (Sandbox Workspace): layanan preview terisolasi berbasis Vite + React + Tailwind v4 yang disematkan melalui *sandboxed iframe* atau MCP App, dilengkapi:
    1. Protokol `postMessage` sinkronisasi tema (`light`/`dark`);
    2. Kanal `sandbox-runtime-error` untuk *self-healing* otomatis oleh agen;
    3. Pembacaan data hanya melalui endpoint terotorisasi / proxy MCP (tanpa mengekspos kredensial database/Supabase secara langsung di kode klien).

---

## 5. Peta Jalan Implementasi Bertahap

| Fase | Ruang Lingkup | Perubahan Utama | Kriteria Selesai (Gate) |
| :--- | :--- | :--- | :--- |
| **Fase 1: Standardisasi Playbook & Penutupan Blok** | `scripts/ops/update_librechat_agent_artifacts.py`, instruksi 5 agent di MongoDB | 1. Sertakan `Draft Naskah` dan aturan ringkas `Loket ULA Bangda` ke dalam manajemen playbook.<br>2. Tekankan penutupan wajib `:::` dan batas panjang ringkasan chat.<br>3. Tambahkan panduan pratinjau `text/html` A4 opsional untuk `Draft Naskah`. | Dry-run & apply skrip sukses; `scripts/eval_librechat_agents_harness.py` lulus tanpa *unclosed artifact* pada skenario uji. |
| **Fase 2: *Section-Based Drafting* & Pratinjau A4** | `servers/office` (`:8017`) & integrasi `Draft Naskah` | 1. Simpan state draf aktif per sesi/id sehingga revisi bagian tertentu (mis. hanya butir 2 atau blok penandatangan) dilakukan lewat patch tool.<br>2. Render ulang pratinjau HTML A4 + ekspor `.docx`/`.pdf` konsisten. | Revisi parsial dokumen panjang tidak memerlukan penulisan ulang penuh oleh LLM; ekspor `.docx`/`.pdf` valid. |
| **Fase 3: Prototype *Live App Sandbox Canvas*** | Layanan baru terisolasi + `config/port-registry.json` + `services/librechat/librechat.yaml` | 1. Adaptasi template `workspace.tar` (Vite + React + Tailwind v4) dengan port terdaftar (`8000–8999`).<br>2. Implementasi *host-bridge* tema & `sandbox-runtime-error`.<br>3. Pengujian keamanan *iframe sandbox* & CSP. | Sandbox berjalan stabil di port terdaftar, menerima tema host, dan melaporkan error runtime ke agent tanpa kebocoran secret. |

---

## 6. Batasan Keamanan & Tata Kelola

1. **Zero Secret di Frontend Sandbox:** Pustaka seperti `@supabase/supabase-js` pada referensi `workspace.tar` tidak boleh diisi *service role key* atau kredensial sensitif di kode klien; seluruh akses data tetap melewati `satria-mcp` (`:8107`) atau endpoint terautentikasi.
2. **Isolasi `iframe` & CSP:** Jika Fase 3 diaktifkan, `iframe` wajib memakai atribut `sandbox` minimal yang diperlukan dan dibatasi oleh *Content Security Policy* pada host LibreChat.
3. **Storage & Port Registry:** Artefak/state sementara draf ditempatkan di `storage/` (bukan direktori source), dan setiap port baru wajib didaftarkan terlebih dahulu di `config/port-registry.json`.
