# Arsitektur RBAC Lintas-Kanal (WhatsApp + LibreChat) & *Business Continuity* Non-SRIKANDI

> **Tanggal:** 18 November 2026  
> **Status:** Terdokumentasi — Blueprint Siap Implementasi Bertahap  
> **Keterkaitan Dokumen:** [`15-mcp-ula-srikandi-disposisi-roadmap.md`](./15-mcp-ula-srikandi-disposisi-roadmap.md), [`18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md)

---

## 1. Latar Belakang & Visi Strategis

Ekosistem Agentic AI Ditjen Bina Pembangunan Daerah dirancang untuk **mewakili fungsi inti administrasi persuratan dan analisis kebijakan**, menutup celah proses bisnis yang tidak dapat diproses oleh SRIKANDI (surat fisik/scan, audit substansi hukum, validasi redaksional/klasifikasi pra-kirim), serta menjadi **sistem penyangga (*Business Continuity & Resilience*)** agar layanan administrasi tetap berjalan normal ketika server SRIKANDI mengalami gangguan (*down*).

Agar pengguna yang sama dapat bekerja mulus antara **WhatsApp Bot** dan **LibreChat Workspace**, kedua kanal tidak diposisikan sebagai chatbot kembar, melainkan dua antarmuka yang saling melengkapi:

- **Satria WhatsApp Bot (*Edge / Mobile*):** Radar proaktif, *quick capture* berkas/suara di lapangan, pengingat SLA 3 hari, *Human-in-the-Loop (HITL) approval* cepat, dan cek status singkat.
- **LibreChat Workspace (*Studio / Desktop*):** *Deep work* berbasis **Agents** (`Riset Regulasi`, `Draft Naskah`, `Audit & Ekstraksi`, `Build & Diagram`, `Loket ULA Bangda`), penyuntingan *in-place* di Panel Artifacts/Canvas, verifikasi *Digital Twin*, dan produksi dokumen final `.docx`/`.pdf`.

---

## 2. Kondisi Awal (Hasil Inspeksi RBAC Saat Ini)

1. **RBAC Satria Bot WhatsApp (`services/ai-orchestrator/rbac.py`):**
   - Memuat pemetaan `whatsapp_id` → `segment` (`superadmin`, `ghs`, `kantor`, `keluarga`, `default`) dari PostgreSQL `public.member_profiles` (fallback `rbac_contacts.json`).
   - Segmen saat ini berfokus pada **pemilihan persona prompt** (`SEGMENT_PERSONAS`), belum menjadi matriks otorisasi tool per unit kerja dan belum tertaut ke `email` LibreChat.
   - Seluruh pegawai instansi masih tergabung dalam segmen generik `"kantor"` tanpa atribut unit organisasi (`unit_code`) maupun peran fungsional.
2. **RBAC LibreChat & MCP (`services/librechat/librechat.yaml`, `services/satria-mcp/src/rbac.py`):**
   - LibreChat sudah memisahkan dropdown model dari **Agents** dan meneruskan identitas `X-User-Id` serta `X-User-Email` ke `satria-mcp` (`:8107`) dan `mcp-ula` (`:8018`).
   - `satria-mcp` sudah memiliki model `RoleTier` (`free`, `pro`, `instansi`) dan `ToolZone`, namun belum membaca profil struktur organisasi Bangda secara terpadu dengan WhatsApp.

---

## 3. Arsitektur Target: Penyatuan Identitas & RBAC Organisasi

### 3.1 Model Identitas Tunggal (*Canonical User & Org Profile*)
Perluas/hubungkan data profil di PostgreSQL (`public.member_profiles` atau tabel relasi `public.identity_links`) agar satu pengguna memiliki satu profil organisasi kanonik:

| Atribut | Sumber / Nilai | Fungsi |
|---|---|---|
| `canonical_user_id` | UUID internal | Kunci utama memori (`memforge`), kuota, dan audit trail lintas kanal. |
| `whatsapp_id` | `@s.whatsapp.net` / `@lid` | Kunci resolusi saat user mengirim pesan dari WhatsApp Bot. |
| `email` | Email akun Google/lokal LibreChat | Kunci resolusi dari header `X-User-Email` LibreChat → MCP. |
| `unit_code` | Kode unit dari `lookup_struktur_bangda` (`SETDITJEN`, `SUPD_I`–`SUPD_IV`, `ULA`, atau `EXTERNAL`) | Menentukan *scope* data disposisi, monitoring SLA, dan konteks asal naskah dinas. |
| `functional_role` | `PUBLIC_RETAIL`, `STAF_UNIT`, `LOKET_ULA`, `PIMPINAN_UNIT`, `SUPERADMIN` | Menentukan izin akses Agent, tool MCP, dan persetujuan HITL (tidak diikat ke nama individu yang mudah mutasi). |
| `tier` | `free`, `pro`, `instansi` | Menentukan batas kuota fitur berat (OCR/VLM, riset mendalam). |

### 3.2 Matriks Otorisasi Lintas-Kanal (4 Profil Inti)

| Profil (`functional_role`) | Akses WhatsApp Bot | Akses LibreChat (`aclentries` Agents) | Hak Tool MCP (`satria-mcp` / `mcp-ula` / `mcp-office`) |
|---|---|---|---|
| **`PUBLIC_RETAIL`** | Tanya jawab publik & riset umum (tanpa data internal). | `Riset Regulasi`, `Audit & Ekstraksi`, `Build & Diagram` (akses `PUBLIC`). | Hanya `satria-pro` zona publik; **dilarang** akses `mcp-ula` & data internal Bangda. |
| **`STAF_UNIT`** | Quick capture dokumen, notifikasi disposisi unitnya, tanya ringkas. | Semua Agent publik + `Draft Naskah`. | `satria-pro` + `mcp-office` + baca status disposisi/SLA khusus `unit_code` miliknya. |
| **`LOKET_ULA`** | Intake surat cepat dari HP, peringatan SLA 3 hari, reminder HITL. | Semua di atas + **`Loket ULA Bangda`**. | Akses penuh `mcp-ula` (registrasi intake, koreksi metadata, rekap harian) + `mcp-office`. |
| **`PIMPINAN_UNIT` / `SUPERADMIN`** | Ringkasan eksekutif lintas/per-unit, persetujuan HITL 1-ketuk via WA. | Seluruh Agent + manajemen/promosi Agent. | Akses lintas-unit (`SETDITJEN`/`ADMIN`), audit SLA menyeluruh, dan monitoring sistem. |

---

## 4. Sinergi Alur Kerja *Srikandi Resilience* (WA ↔ LibreChat)

1. **Alur 1 — *Capture* di Lapangan (WA) → Verifikasi di Workspace (LibreChat):**
   - Staf/petugas memfoto surat atau meneruskan PDF di WhatsApp saat berada di luar kantor atau rapat.
   - Bot mengekstrak ringkasan awal (3 poin), membalas konfirmasi singkat di WA, dan menyimpan berkas ke ruang kerja akun (`canonical_user_id`).
   - Di meja kerja, staf membuka **LibreChat** (Agent `Loket ULA Bangda` atau `Audit & Ekstraksi`) — berkas sudah siap diolah di Panel Artifacts tanpa unggah ulang.
2. **Alur 2 — Produksi di Workspace (LibreChat) → Distribusi & HITL (WA):**
   - Nota Dinas, Telaahan Staf, atau hasil audit selesai disunting *in-place* di Canvas LibreChat dan diekspor menjadi `.docx`/`.pdf` (`download_url`).
   - Notifikasi selesai, ringkasan 3–5 poin, atau pengingat SLA 3 hari kerja dikirim ke WhatsApp pejabat/staf terkait sesuai `unit_code` pada profil organisasi.
3. **Alur 3 — Mode Darurat Saat Server SRIKANDI *Down*:**
   - Intake surat masuk tetap teregistrasi di `mcp-ula` (nomor resi lokal + *Digital Twin* verbatim + arsip Supabase/PostgreSQL).
   - Disposisi dan pemantauan SLA 3 hari tetap berjalan melalui WhatsApp Bot + LibreChat, dan naskah balasan tetap tervalidasi klasifikasi/redaksionalnya di `mcp-office` hingga siap disinkronkan saat SRIKANDI pulih.

---

## 5. Rencana Implementasi Bertahap

### Fase 1 — Skema Penautan Identitas & Profil Organisasi (PostgreSQL)
- Tambahkan kolom/tabel pemetaan (`email`, `unit_code`, `functional_role`, `tier`) pada PostgreSQL `mcp_knowledge` (`public.member_profiles` / `public.identity_links`) tanpa memutus data `whatsapp_id` yang sudah ada.
- Buat helper resolusi profil tunggal yang dapat dipanggil oleh `ai-orchestrator` (via `whatsapp_id`) maupun `satria-mcp` / `mcp-ula` (via `X-User-Email`).

### Fase 2 — Penegakan RBAC di Backend (`ai-orchestrator` & MCP)
- Tingkatkan `services/ai-orchestrator/rbac.py` dari sekadar `SEGMENT_PERSONAS` menjadi pemuat profil organisasi dinamis (dengan TTL cache agar perubahan DB cepat aktif) + filter tool berdasarkan `functional_role`.
- Terapkan filter `unit_code` pada query disposisi/SLA `mcp-ula` bagi `STAF_UNIT` dan `PIMPINAN_UNIT`.

### Fase 3 — Penyelarasan `aclentries` LibreChat & Jembatan Berkas WA → LibreChat
- Persempit akses Agent **`Loket ULA Bangda`** di MongoDB `librechat_app.aclentries` dari `PUBLIC` menjadi khusus pengguna ber-role `LOKET_ULA` dan `ADMIN/SUPERADMIN`.
- Hubungkan penyimpanan lampiran WhatsApp agar terbaca langsung oleh `ekstrak_dokumen(file_path="latest")` / `ula_register_intake(lampiran_path="latest")` milik `canonical_user_id` yang sama di LibreChat.
