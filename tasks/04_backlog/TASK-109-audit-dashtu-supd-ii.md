# TASK-109: Audit Keamanan Komprehensif DASHTU-SUPD-II

**Dibuat:** 2026-07-21
**Status:** ACTIVE
**Priority:** HIGH
**Assignee:** Antigravity (ECC Security Persona)

---

## 1. Executive Summary
Audit keamanan telah dilakukan pada repositori `DASHTU-SUPD-II` dengan menggunakan metode *Threat Modeling* dan *Manual Security Review* berdasarkan panduan `ecc-security-review`. Mengingat repositori ini sedang dalam tahap transisi dari Streamlit menuju arsitektur modern (React + FastAPI), ditemukan beberapa kerentanan kritikal pada implementasi API backend (FastAPI) yang berpotensi menyebabkan kebocoran data dan pengambilalihan kontrol sistem (Broken Access Control).

## 2. Threat Model Overview
- **Komponen Utama**: FastAPI Backend (Python), React/Vite Frontend, SQLite (Lokal), Supabase (Remote Sync).
- **Entry Points**: HTTP API endpoints (di bawah `/api/`).
- **Trust Boundaries**: Aplikasi berasumsi bahwa klien (frontend) sudah melakukan filter akses, sehingga backend sangat minim verifikasi otorisasi.
- **Sensitive Data**: Kredensial user, dokumen/surat rahasia SUPD II, dan kunci akses *Service Role* Supabase.

## 3. Detail Temuan Kerentanan (Findings)

### Finding 1: Broken Access Control & IDOR pada Modul Surat/Agenda
- **Severity**: CRITICAL
- **CWE**: CWE-284 (Improper Access Control), CWE-639 (IDOR)
- **Lokasi**: `api/routers/surat.py`, `api/routers/kegiatan.py`, dll.
- **Deskripsi**: Hampir seluruh *endpoint* CRUD untuk surat, disposisi, dan agenda sama sekali tidak mengimplementasikan fungsi otentikasi maupun otorisasi (tidak ada *dependency* seperti `require_admin`). Siapa pun yang mengetahui URL endpoint dapat melakukan `POST`, `PUT`, atau `DELETE` pada semua data tanpa login.

### Finding 2: Broken Authentication & Ketiadaan Session Management
- **Severity**: HIGH
- **CWE**: CWE-287 (Improper Authentication)
- **Lokasi**: `api/routers/auth.py`, `api/routers/users.py`
- **Deskripsi**: *Endpoint* `/api/login` hanya memvalidasi *password* dan langsung mengembalikan JSON profil *user* tanpa menghasilkan JWT (JSON Web Token) atau *Session Cookie*. Akibatnya, keamanan sistem bergantung penuh pada kejujuran *client* yang mengirim *header* statis (`x_user_role`) yang bisa dipalsukan kapan saja oleh *attacker*.

### Finding 3: Hardcoded Secrets & Kredensial Super Admin
- **Severity**: HIGH
- **CWE**: CWE-798 (Use of Hard-coded Credentials)
- **Lokasi**: File `.env`
- **Deskripsi**: Terdapat `SUPABASE_SERVICE_ROLE_KEY` aktif yang tersimpan eksplisit di dalam file `.env`. Kunci tingkat layanan ini mampu membypass RLS (Row Level Security) Supabase dan menghapus database secara utuh jika bocor.

### Finding 4: Weak Cryptographic Hash Fallback (Unsalted SHA-256)
- **Severity**: MEDIUM
- **CWE**: CWE-328 (Reversible One-Way Hash), CWE-759 (Use of a One-Way Hash without a Salt)
- **Lokasi**: `api/routers/auth.py` (Fungsi `check_password`)
- **Deskripsi**: Terdapat logika *fallback* di mana jika hash tidak dapat divalidasi oleh `bcrypt`, sistem akan otomatis memvalidasi menggunakan `hashlib.sha256(password.encode()).hexdigest()`. SHA-256 tanpa *salt* sangat rentan terhadap serangan *Rainbow Table*.

### Finding 5: Risiko Pola Penyusunan Query SQL Dinamis
- **Severity**: LOW
- **CWE**: CWE-89 (SQL Injection Risk)
- **Lokasi**: `api/routers/users.py` (`UPDATE users SET {', '.join(fields)}`)
- **Deskripsi**: Walaupun data *fields* disaring melalui objek Pydantic (`req.dict()`), merangkai string parameter SQL secara dinamis tetaplah *anti-pattern* yang rawan memicu SQL Injection jika model divalidasi dengan buruk di kemudian hari.

---

## 4. Rekomendasi Mitigasi (Next Steps)
1. **Refaktor Otentikasi**: Implementasikan `PyJWT` (atau FastAPI OAuth2 dengan JWT) di `auth.py`. 
2. **Terapkan Dependency Otorisasi Global**: Buat fungsi `get_current_user` dan wajibkan pemanggilannya di seluruh endpoint *routers* (`surat.py`, `laporan.py`, dll) untuk mencegah IDOR dan memastikan status *login* user.
3. **Rotasi Supabase Key**: Segera hapus `SUPABASE_SERVICE_ROLE_KEY` dari `.env` lokal. Lakukan rotasi kunci melalui dashboard Supabase agar kunci yang lama menjadi invalid.
4. **Hapus Fallback SHA-256**: Paksa migrasi password untuk *legacy users* atau buatkan skrip untuk meng-*hash* ulang seluruh password di SQLite menggunakan algoritma bcrypt saja.

*(Laporan Dihasilkan Secara Otomatis oleh Antigravity IDE - MCP Unified Ecosystem)*
