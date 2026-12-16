# Rencana Implementasi: Penyusunan KAK via Omnichannel Handoff & Fixed Tunneling

> **Dokumen**: Rencana Operasional & Standar Prosedur (SOP)  
> **Nomor**: 07-SOP-KAK-OMNICHANNEL  
> **Status**: DALAM PELAKSANAAN — Fase 1 & 2 ✅ selesai (2026-10-06), Fase 3-4 belum dimulai  
> **Versi**: 1.0.0  
> **Terakhir Diperbarui**: 2026-10-06  
> **Target Servis**: `satria-cognitive-webhook.service` (Port 8105), Vite Frontend (Port 3000), Cloudflare Fixed Tunnel  
> **Basis Acuan**: [kerangka acuan kerja.py](file:///mnt/c/Users/aseps/Downloads/kerangka%20acuan%20kerja.py), [02-TDD-Satria-Bot.md](02-TDD-Satria-Bot.md), [04-RFC-Remote-Sandbox-CLI.md](04-RFC-Remote-Sandbox-CLI.md), dan Aturan Ekosistem `AGENTS.md`.

---

## 1. Latar Belakang & Tujuan

### 1.1. Pernyataan Masalah
Penyusunan dokumen **Kerangka Acuan Kerja (KAK / TOR)** pada instansi pemerintah (Kemendagri / Ditjen Bina Bangda) melibatkan struktur data yang padat dan multi-level (Program, Kegiatan, Klasifikasi Rincian Output/KRO, Rincian Output/RO, Volume, Matriks Komponen, Dasar Hukum, Rincian Anggaran, dan Jadwal Pelaksanaan). 

Mencoba memfasilitasi seluruh proses pembuatan dan penyuntingan KAK langsung di dalam gelembung obrolan WhatsApp menghadapi 5 kendala utama:
1. **Asimetri Input**: KAK memerlukan puluhan field terstruktur, sedangkan pengguna WhatsApp umumnya mengirim prompt pendek.
2. **Batas Waktu Transaksi (Timeout)**: Sintesis komprehensif dokumen tebal oleh LLM membutuhkan 20–45 detik, melampaui batas toleransi webhook WhatsApp (15 detik).
3. **Risiko Halusinasi Regulasi**: Dasar hukum komponen kegiatan wajib otentik dan terverifikasi dari regulasi yang berlaku.
4. **State Iterasi Dinamis**: Perubahan anggaran atau jadwal bersifat iteratif dan sulit dikelola secara interaktif dalam pesan teks statis.
5. **Format Visual Naskah Dinas**: Dokumen resmi harus diekspor ke `.docx` berstandar tata naskah dinas pemerintah.

### 1.2. Solusi: Omnichannel Conversational Handoff
Menerapkan pola **Omnichannel Handoff**:
* **WhatsApp (Front Door)**: Pengguna memulai inisiasi KAK secara alami lewat chat. Satria membuat draf awal (*smart pre-fill*) berbasis RAG dan mengirimkan **Magic Link** bersesi aman.
* **App Interface (Workbench Studio)**: Pengguna beralih ke antarmuka aplikasi web/PWA responsif yang terhubung melalui **Fixed Tunneling** untuk meninjau formulir terstruktur, menyesuaikan anggaran, melihat pratinjau langsung (*live preview*), dan memanfaatkan asisten chat streaming SSE.
* **Pengiriman Balik Otomatis**: Dokumen final `.docx` yang di-export di aplikasi otomatis dikirimkan kembali ke WhatsApp pengguna sebagai arsip instan.

---

## 2. Arsitektur Topologi & Alur Data

```text
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. AKUISISI & INISIASI                                                                   │
│    Pengguna WhatsApp ──► Baileys (:3001) ──► Satria (:8105) ──► RAG & LTM Pre-fill       │
│                                           │                                             │
│    Pengguna WhatsApp ◄── Kirim Magic Link ─┘ (Token TTL 30 menit)                       │
└───────────────────────────────────────────┬─────────────────────────────────────────────┘
                                            │
                                            ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. KONEKTIVITAS INTERNET PUBLIK (FIXED TUNNELING)                                        │
│    Smartphone Pengguna ──HTTPS──► Cloudflare Edge (Domain Tetap / Named Tunnel)         │
│                                          │                                              │
│                   ┌──────────────────────┴──────────────────────┐                       │
│                   ▼                                             ▼                       │
│    Single Origin: / (UI Web Vite :3000)        Reverse Proxy: /api/v1/ (Satria :8105)   │
└───────────────────────────────────────────┬─────────────────────────────────────────────┘
                                            │
                                            ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. WORKSPACE DRAF INTERAKTIF 2-ARAH                                                     │
│    - Formulir Slot-Filling KAK (Komponen, Volume, Anggaran, Jadwal Triwulan)            │
│    - Side-Panel Chat Assistant (Koneksi SSE Streaming via /api/v1/chat/completions)     │
│    - RAG Legal Basis Recommendation (60 Regulasi Operasional Kemendagri)                │
└───────────────────────────────────────────┬─────────────────────────────────────────────┘
                                            │
                                            ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ 4. EKSPOR DOKUMEN & PENGIRIMAN BALIK                                                    │
│    - TORExporter (python-docx 1.2.0) merender berkas KAK resmi                          │
│    - Berkas disimpan di storage/satria_data/outbox/KAK_{user_id}_{timestamp}.docx       │
│    - SatriaWhatsAppClient mengirim file .docx langsung ke nomor WhatsApp pengguna       │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Rencana Pelaksanaan Bertahap (Implementation Phases)

### Fase 1: Scaffolding Modul Backend & Adaptasi Exporter
**Tujuan**: Mengintegrasikan logika dari `kerangka acuan kerja.py` ke arsitektur modular Satria Bot.

1. **Pemindahan & Refactoring Exporter**:
   - Buat modul [`src/handlers/tor_handler.py`](../src/handlers/) mengadaptasi `ExportAdapter`, `DocxExporter`, dan `TORExporter`.
   - Pastikan impor memakai bootstrap terpusat: `from _bootstrap_path import MCP_ROOT, ensure_paths`.
   - Gunakan `python-docx v1.2.0` yang sudah terpasang di `.venv`.
2. **Definisi Skema Pydantic (`TORData`)**:
   - Definisikan model validasi: metadata (`ministry`, `program`, `fiscal_year`), `components`, `beneficiaries`, `strategies`, dan `timeline`.
3. **Kepatuhan Storage Isolation (`AGENTS.md §4`)**:
   - Seluruh berkas keluaran wajib diarahkan ke `storage/satria_data/outbox/`.
   - Terapkan fungsi pembersihan berkas lama (`cleanup_old_outbox_files`).
4. **Verifikasi Unit Test**:
   - Buat skrip [`scripts/test_tor_handler.py`](../scripts/) (marker `@pytest.mark.unit`) untuk memastikan pembuatan `.docx`, `.json`, dan `.md` berjalan deterministik tanpa jaringan eksternal.

#### 3.1 Bukti Verifikasi Fase 1 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| Modul | [`src/handlers/tor_handler.py`](../src/handlers/tor_handler.py): skema `TORData` (+ `TORComponent`, `TORActivity`, `TORStakeholder`, `TORStrategy`, `TORTimelineItem`), 4 exporter (`.docx/.md/.json/.txt`), `TORExporter`, `SatriaTORHandler` (singleton `satria_tor`) |
| Perbedaan dari prototipe | Sumber data Pydantic (bukan `tor_instance`); `render_plain_text()` menggantikan `generate_document()` yang tidak tersedia; DOCX kini merender latar belakang, tujuan, aktivitas, penerima manfaat, strategi, tabel jadwal 12 bulan, biaya, dan blok tanda tangan (nama + NIP) |
| Validasi input | Batas panjang teks (300/5000), maks 50 item per daftar, `fiscal_year` 2000-2100, anggaran ≥ 0, bulan jadwal 1-12 (duplikat dibuang & diurutkan) |
| Storage Isolation | Keluaran hanya ke `storage/satria_data/outbox/KAK_{sender}_{tahun}_{timestamp}.{ext}`; nama berkas disanitasi (`[A-Za-z0-9_-]`) + cek `resolve()` di dalam outbox; `cleanup_old_outbox_files()` default 7 hari, hanya berkas berawalan `KAK_` |
| Non-blocking | `export_tor()` async, render python-docx via `asyncio.to_thread` |
| `/health`-ready | `ensure_ready()` memeriksa python-docx & izin tulis outbox (belum dipasang ke `/health` — dijadwalkan Fase 4) |
| Unit test | `pytest scripts/test_tor_handler.py` → **14 passed** (0,32 dtk; outbox diarahkan ke `tmp_path`, storage produksi tidak tersentuh) |
| Regresi | `pytest scripts -m "not integration"` → **24 passed, 0 failed** (sebelumnya 10) |
| Lint | Ruff `E,F,W,UP,B,SIM,C4` → **All checks passed**; Flake8 → **0 temuan**; `py_compile` OK |
| Dependensi | `python-docx==1.2.0` dicatat di `requirements.txt` (sudah terpasang di `.venv`, tanpa instalasi baru) |
| Runtime produksi | Service **tidak** di-restart: handler belum di-wire ke intent router/endpoint (Fase 2), perilaku mode shadow tidak berubah |

> [!NOTE]
> Catatan untuk Fase 3: proses `cloudflared` yang aktif saat ini (`workspace/DASHTU-SUPD-II/cloudflared tunnel run --token ...`) adalah tunnel milik proyek DASHTU-SUPD-II, bukan tunnel khusus Satria. Pemilihan tunnel/hostname untuk Studio KAK harus diputuskan dulu sebelum Fase 3.

---

### Fase 2: Intent Router, RAG Legal Compliance & Sesi LTM
**Tujuan**: Menghubungkan deteksi pesan masuk dengan penyiapan sesi draf cerdas.

1. **Perluasan Intent Router**:
   - Pada [`src/intent_router.py`](../src/intent_router.py), tambahkan intent `tor_drafting` jika pesan memuat kata kunci: `kak`, `tor`, `kerangka acuan kerja`, `rancangan kegiatan`.
2. **Injeksi Dasar Hukum Otentik (Layer 3 RAG)**:
   - Hubungkan handler KAK ke [`SatriaRAGHandler`](../src/handlers/rag_handler.py).
   - Ekstrak dasar hukum resmi dari 60 Master Regulasi (namespace `puu:regulasi:operasional`) berdasarkan topik kegiatan (contoh: Permendagri 70/2019 untuk SIPD, UU 1/2022 untuk APBD/HKPD).
3. **Manajemen Sesi & MemForge Native LTM (`AGENTS.md §5`)**:
   - Simpan draf KAK aktif di namespace `bot:satria:memory` dengan isolasi `sender_id`.
   - Buat helper sesi bertenggat waktu (TTL 30 menit) dengan token kriptografis URL-safe.
4. **Endpoint API Draf**:
   - Tambahkan router baru [`src/routers/tor.py`](../src/routers/):
     - `POST /api/v1/tor/session`: Membuat draf KAK baru dari chat WA.
     - `GET /api/v1/tor/session/{session_id}`: Mengambil data draf untuk UI form.
     - `PUT /api/v1/tor/session/{session_id}`: Memperbarui data draf dari form/chat.
     - `POST /api/v1/tor/export`: Merender `.docx` dan memicu pengiriman balik ke WA.

#### 3.2 Bukti Verifikasi Fase 2 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| Intent Router | [`src/intent_router.py`](../src/intent_router.py): klasifikasi `tor_drafting` berbasis regex word boundary `\b(kak\|tor\|kerangka acuan kerja\|rancangan kegiatan)\b` (kebal false positive seperti "kantor", "faktor") |
| Sesi & Magic Link | [`src/routers/tor.py`](../src/routers/tor.py): sesi bertenggat waktu (TTL 30 menit), token URL-safe 24 karakter, auto-pruning kapasitas (≤100), Magic Link format `{STUDIO_URL}/studio/tor?session={id}&token={token}` |
| Injeksi RAG | Mengambil dasar hukum otentik dari 60 regulasi operasional via `SatriaRAGHandler` (contoh: Permendagri 70/2019 SIPD) |
| LTM Integration | Pembuatan sesi mencatat turn ke MemForge Native LTM di namespace `bot:satria:memory` via `satria_memory.remember_turn` |
| Endpoint REST | Terdaftar di `src/main.py`: `POST /api/v1/tor/session` (inisiasi draf), `GET /api/v1/tor/session/{id}` (200 token valid, 403 token salah, 410 kedaluwarsa, 404 tak ada), `PUT /api/v1/tor/session/{id}` (update isian), `POST /api/v1/tor/export` (render docx + dispatch WA via `satria_wa_client`) |
| Shadow Observer | [`src/handlers/shadow_observer.py`](../src/handlers/shadow_observer.py): intent `tor_drafting` otomatis memicu RAG probe dan dicatat di `shadow_events.jsonl` |
| Unit Test Router | [`scripts/test_tor_router.py`](../scripts/test_tor_router.py): **10 passed** (0,40 dtk; RAG & LTM di-mocking untuk keandalan offline CI) |
| Regresi Unit Penuh | `pytest scripts -m "not integration"`: **34 passed, 0 failed** (naik dari 24) |
| Linter & Kualitas Kode | Ruff `E,F,W,UP,B,SIM,C4` **All checks passed!**; Flake8 **0 temuan**; `py_compile` 100% OK |

---

### Fase 3: Konfigurasi Fixed Tunneling & Integrasi Frontend
**Tujuan**: Memastikan pengguna di ponsel publik dapat mengakses antarmuka 2-arah tanpa kendala jaringan.

1. **Konfigurasi Fixed Cloudflare Tunnel**:
   - Manfaatkan named tunnel yang sudah aktif (PID `2027705`, port registry 20241/20242).
   - Tetapkan 1 domain tetap (misal: `https://satria-studio.domain.com` atau subdomain resmi).
2. **Single-Origin Routing (Bebas CORS)**:
   - Arahkan rute tunnel ke port Frontend Vite (`:3000`).
   - Konfigurasi `vite.config.ts` untuk mem-proxy path `/api/v1` secara internal ke Satria Webhook (`http://127.0.0.1:8105`):
     ```typescript
     server: {
       allowedHosts: true,
       proxy: {
         '/api/v1': {
           target: 'http://127.0.0.1:8105',
           changeOrigin: true,
         },
       },
     }
     ```
3. **Proteksi Streaming SSE Melewati Proxy**:
   - Pastikan header respons streaming di [`src/routers/chat.py`](../src/routers/chat.py) menyertakan `X-Accel-Buffering: no` dan `Cache-Control: no-cache` agar animasi pengetikan token tidak ter-buffer oleh Cloudflare.
   - Tambahkan *heartbeat comment* (`: ping\n\n`) setiap 15 detik untuk mencegah Cloudflare timeout 524.
4. **Pembangunan UI Workbench (Studio KAK)**:
   - Form editor responsif (Mobile/Desktop) dengan tabs: *Informasi Umum*, *Komponen Kegiatan*, *Anggaran & SBM*, *Matriks Jadwal*.
   - Chat assistant side panel yang terhubung ke `/api/v1/chat/completions`.
   - Tombol "Pratinjau Word" dan "Kirim ke WhatsApp Saya".

---

### Fase 4: Integrasi Shadow Observer, Pengujian Alur Penuh & Rollout
**Tujuan**: Verifikasi alur tanpa mengganggu stabilitas produksi mode shadow.

1. **Integrasi ke Shadow Observer**:
   - Di [`src/handlers/shadow_observer.py`](../src/handlers/shadow_observer.py), tambahkan pencatatan event probe ketika intent `tor_drafting` terdeteksi.
2. **Uji Coba Alur Lengkap (End-to-End Walkthrough)**:
   - Simulasikan chat WA masuk ➔ Pembuatan draf dan link ➔ Akses via HTTP ➔ Modifikasi form ➔ Render docx ➔ Validasi pengiriman keluar via [`whatsapp_client.py`](../src/whatsapp_client.py).
3. **Penyelarasan Endpoint `/health`**:
   - Tambahkan flag dinamis `"tor_drafting_active": satria_tor.ensure_ready()` pada health check [`src/main.py`](../src/main.py).

---

## 4. Matriks Kepatuhan SOP & Guardrails Ekosistem

| No | Aturan Ekosistem | Implementasi pada Rencana Ini |
|---|---|---|
| 1 | **Larangan Sudo (`AGENTS.md §7`)** | Seluruh proses berjalan di bawah user `aseps:aseps`. Instalasi paket hanya via `.venv/bin/pip`. |
| 2 | **Storage Isolation (`AGENTS.md §4`)** | File `.docx` disimpan eksklusif di `storage/satria_data/outbox/`. Dilarang menulis file residu di `src/` atau root workspace. |
| 3 | **Zero-Leakage Memory (`AGENTS.md §5`)** | Sesi dan memori draf diisolasi menggunakan nomor telepon `sender_id`. Pengguna lain tidak memiliki akses ke token sesi KAK terkait. |
| 4 | **Port Registry (`AGENTS.md §8`)** | Satria Webhook di port 8105, Frontend di port 3000, Baileys di port 3001, Tunnel di port 20241. Tidak ada pembukaan port liar baru. |
| 5 | **Strictly Non-Blocking (`AGENTS.md §12`)** | Semua operasi I/O dan ekspor berkas dijalankan secara asinkron (`async def` / `BackgroundTasks`). |
| 6 | **Kualitas Kode & Linting Baseline** | Modul baru wajib memenuhi konfigurasi `pyproject.toml` (target Python 3.12, Ruff rule `E,F,W,UP,B,SIM,C4` 0 temuan, Flake8 0 temuan). |

---

## 5. Kriteria Penerimaan (Acceptance Criteria)

- [ ] Modul `src/handlers/tor_handler.py` berhasil merender berkas `.docx` valid dari data dictionary dalam waktu < 2 detik.
- [ ] Pesan WhatsApp berisi permintaan KAK dijawab dalam waktu < 2 detik dengan pesan konfirmasi yang memuat Magic Link aktif.
- [ ] Tautan Magic Link dapat dibuka dari ponsel melalui internet seluler publik via Cloudflare Fixed Tunnel.
- [ ] Antarmuka Studio KAK menampilkan data yang sudah terisi otomatis (*smart pre-fill*) dan dasar hukum rekomendasi dari RAG 60 Regulasi.
- [ ] Streaming SSE pada chat asisten di antarmuka berjalan lancar tanpa mengalami penundaan *buffering*.
- [ ] Penekanan tombol "Selesaikan & Kirim ke WhatsApp" memicu penyimpanan berkas ke `storage/satria_data/outbox/` dan pengiriman lampiran dokumen ke nomor WhatsApp pengguna via Baileys Gateway.
- [ ] Rangkaian uji otomatis `pytest scripts -q` lulus 100% tanpa error regresi.

---

## 6. Prosedur Rollback & Kontinjensi

1. **Jika Terjadi Gangguan pada Tunnel Publik**:
   - Sistem otomatis beralih (*graceful fallback*) ke penyusunan KAK mode percakapan teks langsung di WhatsApp atau mengirimkan draf instan standar tanpa link web.
2. **Jika Ekspor DOCX Gagal**:
   - Sistem mencatat error di log dan mengirimkan ringkasan KAK dalam format teks Markdown langsung ke chat pengguna.
3. **Pencabutan Modul**:
   - Jika router KAK bermasalah, nonaktifkan import router di `src/main.py` dan restart service via `pkill -f "uvicorn.*8105"`. Service otomatis pulih ke baseline dalam hitungan detik.
