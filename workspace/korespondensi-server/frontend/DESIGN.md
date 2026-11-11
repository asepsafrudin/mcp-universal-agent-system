# Design System & Contract — Korespondensi & Tata Persuratan Ditjen Bina Bangda

> **Target Frontend:** `workspace/korespondensi-server/frontend/`  
> **Versi:** 1.0 (Standar Anti-AI Slop Impeccable)  
> **Status:** Otoritatif (Wajib Dipatuhi Seluruh Agent & Developer)

---

## 1. Persona & Karakteristik Produk

- **Pengguna Utama:** Pejabat Pimpinan, Koordinator Substansi, Analis Hukum, dan Staf Tata Usaha di Lingkungan Ditjen Bina Pembangunan Daerah Kemendagri.
- **Tujuan Sistem:** Pengelolaan persuratan dinas, disposisi, pengarsipan naskah, dan evaluasi kepatuhan produk hukum (UU 23/2014 & SPM).
- **Tone & Mood:** 
  - *Authoritative & Executive:* Berwibawa, profesional, tenang, dan terpercaya.
  - *Data-Dense & Efficient:* Informasi padat, terbaca jelas tanpa dekorasi berlebihan.
  - *Anti-AI Slop:* Bersih dari klise visual AI (tanpa gradien ungu-indigo, tanpa kartu side-tab bergaris tebal, tanpa efek pantulan/bounce norak).

---

## 2. Semantic Color Tokens

> **Aturan Wajib:** 
> 1. Dilarang menggunakan hitam murni (`#000000`) atau abu-abu murni netral tanpa rona (`#808080`). Semua permukaan gelap wajib memiliki rona slate/navy (*tinted*).
> 2. Dilarang menggunakan gradien ungu-indigo atau teks gradien pada heading dan angka metrik.

### A. Surface & Background (Tinted Slate)
- **`--bg-base` / `canvas`:** `#0B0F19` (Deep Obsidian Tinted Navy)
- **`--bg-surface-1`:** `#111827` (Card / Panel Background)
- **`--bg-surface-2`:** `#1F2937` (Elevated Modal / Dropdown / Hover Row)
- **`--border-subtle`:** `rgba(255, 255, 255, 0.08)` (1px ring/border halus)
- **`--border-strong`:** `rgba(255, 255, 255, 0.15)`

### B. Brand Accent (Executive Kemendagri Palette)
- **`--accent-primary`:** `#1E3A8A` (Deep Royal Navy - Primer)
- **`--accent-primary-hover`:** `#2563EB` (Cobalt Blue)
- **`--accent-gold`:** `#D97706` (Kemendagri Warm Amber / Gold - Badge & Status Prioritas)
- **`--accent-gold-subtle`:** `rgba(217, 119, 6, 0.12)` (Pill background)

### C. Functional & Status Feedback
- **Sukses / Terverifikasi:** `#059669` (Emerald 600) / Background `#064E3B`
- **Peringatan / Menunggu Disposisi:** `#D97706` (Amber 600) / Background `#78350F`
- **Kritis / Jatuh Tempo / Ditolak:** `#DC2626` (Red 600) / Background `#7F1D1D`
- **Info Netral:** `#0284C7` (Sky 600)

### D. Typography & Contrast (WCAG AA Compliant)
- **Teks Utama:** `#F8FAFC` (Slate 50 — Rasio kontras > 12:1 terhadap kanvas)
- **Teks Sekunder / Meta:** `#94A3B8` (Slate 400 — Rasio kontras > 5:1)
- **Teks Muted:** `#64748B` (Slate 500 — Hanya untuk caption/label non-kritis)

---

## 3. Tipografi & Skala Spacing

- **Font Family:** `font-sans: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif` (Hindari Arial mentah atau font generik kaku).
- **Heading Scale:**
  - `H1 (Page Title):` `text-2xl font-bold tracking-tight text-slate-100` (Solid color, NO gradient text)
  - `H2 (Section Header):` `text-lg font-semibold text-slate-200`
  - `H3 (Card Title):` `text-sm font-medium text-slate-300 uppercase tracking-wider`
- **Body & Data Grid:**
  - `Data Regular:` `text-sm text-slate-200 font-normal leading-relaxed`
  - `Meta / Timestamp:` `text-xs text-slate-400 tabular-nums`

---

## 4. Radius & Elevasi Kartu

- **Border Radius:**
  - Badge / Tag: `rounded-md` (4px–6px)
  - Card / Panel: `rounded-xl` (12px)
  - Modal: `rounded-2xl` (16px)
- **Elevasi & Garis Tepi:**
  - **DILARANG:** `border-l-4` atau `border-l-8` berwarna tebal di samping kartu (*the #1 AI Slop tell*).
  - **STANDAR:** Gunakan `border border-slate-800/80 bg-slate-900/60 shadow-sm backdrop-blur-md`.
  - Jika memerlukan aksen kategori, gunakan dot indicator berukuran 8px (`w-2 h-2 rounded-full bg-amber-500`) di samping judul kartu.

---

## 5. Transisi & Animasi Mikro

- **Easing:** Gunakan `cubic-bezier(0.16, 1, 0.3, 1)` (ease-out-expo) atau `transition-colors duration-150`.
- **DILARANG:** `animate-bounce` atau efek memantul kenyal (*elastic bounce*).

---

## 6. Matrix Validasi Gate (`frontend_detect`)

Setiap perubahan UI wajib diuji dengan tool `frontend_detect`. Standar penerimaan:
- `exit_code: 0` (Clean pass)
- 0 primary findings kategori `slop`.
