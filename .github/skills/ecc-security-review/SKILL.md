---
name: ecc-security-review
description: Playbook audit keamanan dan code hardening MCP Unified Hub (Opus Auditor & Sonnet Patcher) serta checklist keamanan Web/API/Supabase.
metadata:
  origin: ECC + MCP-Unified-Hardening-v4.4
---
<!-- Adapted from affaan-m/ECC (MIT) — https://github.com/affaan-m/ECC -->

# MCP Security Audit & Hardening Skill (Opus $\rightarrow$ Sonnet Workflow)

Skill ini memandu pelaksanaan **Deep Hardening & Security Audit** secara bertahap dan hemat token pada repositori `/home/aseps/MCP`.

## Rujukan Wajib Sebelum Memulai Sesi
1. **Guidance & Peta Klaster**: [`docs/03-development/06-mcp-hardening-guidance.md`](../../../docs/03-development/06-mcp-hardening-guidance.md)
2. **Baseline & Tiket Temuan**: [`storage/reports/mcp_hardening_baseline_v4.json`](../../../storage/reports/mcp_hardening_baseline_v4.json)
3. **Standar Implementasi Tool**: [`tool-implementer-standards`](../tool-implementer-standards/SKILL.md)

---

## 1. Pembagian Peran Multi-Model (Hemat Token)

### A. Protokol untuk **Claude Opus 5.5 (Deep Auditor)**
Saat diminta melakukan audit pada **Fase $N$ (Klaster A/B/C/D)**:
1. **Batasi Pembacaan Konteks**: Hanya baca bagian Fase $N$ di `docs/03-development/06-mcp-hardening-guidance.md`, entri fase terkait di `storage/reports/mcp_hardening_baseline_v4.json`, dan maksimal **4–5 berkas kode sumber** yang menjadi target klaster tersebut.
2. **Checklist Analisis Mendalam (Edge-Case Hunting)**:
   - **Command & Argument Injection**: Apakah subcommand/flag (`-c`, `-exec`, `--output`, `--upload-pack`) dapat menyalahgunakan binary yang masuk whitelist?
   - **Path Traversal & Symlink/Prefix Bypass**: Apakah `Path.resolve()` diikuti pemeriksaan `is_relative_to()`? Apakah symlink di dalam workspace yang menunjuk ke `/etc` atau `config/env/.env.core` sudah ditolak?
   - **Credential Exfiltration**: Apakah ada parameter override (`router_host`, `url`, `base_url`) yang menyebabkan server mengirimkan header `Authorization` / password internal ke host eksternal?
   - **SSRF & DNS Rebinding**: Apakah validasi URL memeriksa hasil resolusi DNS (`socket.getaddrinfo`) dan mematikan redirect otomatis ke jaringan privat/loopback (`127.0.0.1`, `169.254.169.254`, `::1`)?
   - **Async Event-Loop Starvation & FD Leak**: Apakah ada `subprocess.run`, `httpx.post` sinkron, atau pembacaan stream tanpa batas (`response.text()`) di dalam coroutine `async def`?
   - **Penegakan Invariant `AGENTS.md`**: Apakah namespace `default` ditolak secara programatik? Apakah operasi DDL/DML destruktif memiliki gate penolakan? Apakah artefak ML (`joblib.load`) diverifikasi hash SHA-256-nya?
3. **Output Opus**:
   - Perbarui field `opus_audit_notes` dan `patch_specification` pada item terkait di `storage/reports/mcp_hardening_baseline_v4.json` (ubah status dari `OPEN` menjadi `AUDITED`).
   - Tuliskan kontrak perubahan yang ringkas dan presisi untuk dieksekusi oleh Claude Sonnet 5.5.

### B. Protokol untuk **Claude Sonnet 5.5 (Defensive Patcher & Test Author)**
Saat diminta mengeksekusi patching pada **Fase $N$**:
1. **Baca Spesifikasi Opus**: Baca `patch_specification` dari `storage/reports/mcp_hardening_baseline_v4.json` untuk Fase $N$.
2. **Eksekusi Patching**:
   - Terapkan perubahan secara minimal, bersih, dan mempertahankan kompatibilitas kontrak API MCP (`ToolResult`, JSON-RPC schema) untuk pemanggilan normal (*non-malicious*).
   - Gunakan primitif bersama di `servers/security_primitives.py` agar tidak menduplikasi kode guard di tiap server.
3. **Wajib Tulis Security Regression Tests**:
   - Buat/perbarui berkas uji di `servers/tests/security/test_phase<N>_*.py`.
   - Setiap temuan (`CRIT-*`, `HIGH-*`, `MED-*`) **wajib** memiliki minimal:
     - 1 tes positif (*valid input tetap berfungsi*), dan
     - 2 tes negatif (*exploit vector / bypass attempt berhasil diblokir dengan error code yang tepat*).
4. **Verifikasi Gate Lokal**:
   ```bash
   /home/aseps/MCP/.venv/bin/python -m pytest servers/ shared/tests/ -q
   make lint
   ```
5. **Update Status**: Ubah status temuan di `storage/reports/mcp_hardening_baseline_v4.json` menjadi `VERIFIED` beserta bukti jumlah tes yang lulus.

---

## 2. Daftar Periksa Cepat (Quick Verification Checklist)

- [ ] Tidak ada `subprocess.run(..., shell=True)` di seluruh `servers/`.
- [ ] Semua validasi path menggunakan `is_relative_to` dan menolak `/home/aseps/MCP/config/env` serta `.env*`.
- [ ] Tidak ada kredensial dari `config/env/` yang dikirim bila `host`/`url` di-override oleh caller.
- [ ] Semua error eksternal melewati fungsi `scrub()` sebelum dikembalikan ke pemanggil.
- [ ] `memory_save` dan `memory_search` menolak `namespace="default"` secara eksplisit.
- [ ] `knowledge_index` menolak path di luar workspace dan mengecualikan `config/env` serta `.env*`.
- [ ] `joblib.load` memverifikasi integritas SHA-256 artefak model terlebih dahulu.
- [ ] `orchestrator` menahan eksekusi otomatis bila `requires_human_review=True` dan belum ada konfirmasi.

---

## 3. Checklist Keamanan Web, API & Database Umum (Workspace Apps)

Saat meninjau aplikasi web/API di `workspace/` (FastAPI, Next.js, Supabase, PostgreSQL):

### A. Manajemen Secret & Kredensial
- Dilarang hardcode API key, token, atau password di kode sumber; muat dari `config/env/.env.*` atau variabel lingkungan.
- Pastikan `.env*` terdaftar di `.gitignore` dan pesan error tidak membocorkan stack trace / connection string mentah.

### B. Validasi Input & Pencegahan SQL Injection
- Selalu gunakan *parameterized queries* (`$1` / `?`) atau ORM/query builder; dilarang menggabungkan string langsung ke dalam SQL.
- Validasi skema seluruh input pengguna (Pydantic v2 / Zod) dan batasi ukuran unggahan berkas, tipe MIME, serta ekstensi.

### C. Autentikasi, Otorisasi & Supabase RLS
- Simpan token sesi sensitif di cookie `HttpOnly; Secure; SameSite=Strict` (bukan `localStorage`).
- Wajib aktifkan Row Level Security (`ALTER TABLE ... ENABLE ROW LEVEL SECURITY`) pada tabel Supabase dan verifikasi otorisasi (`role` / `user_id`) sebelum operasi mutasi data.

### D. Pencegahan XSS, CSRF & SSRF
- Sanitasi seluruh HTML yang dirender dari input pengguna (`DOMPurify`), pasang header CSP dan `X-Frame-Options: DENY`.
- Batasi `CORSMiddleware` hanya pada origin tepercaya (jangan gunakan `allow_origins=["*"]` bersama `allow_credentials=True`).
- Validasi URL tujuan pada fitur *webhook/fetch* dan blokir akses ke IP privat/loopback (`127.0.0.1`, `169.254.169.254`, `10.0.0.0/8`, `100.64.0.0/10`).

