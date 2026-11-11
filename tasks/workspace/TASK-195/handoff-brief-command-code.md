# Handoff Brief untuk Command Code Agent (VS Code) — TASK-195 (Fase 6)

> **Dari:** Senior Supervisor (Antigravity)  
> **Kepada:** Command Code Agent (VS Code IDE)  
> **Tanggal:** 2026-10-14  
> **Fokus:** Accessibility (a11y), WCAG AA Contrast, & ARIA Attributes

---

## 🎯 Status Verifikasi Terkini
- **Fase 1–5**: 100% Selesai & Terverifikasi (Dead code bersih, tokens aktif, useQuery caching, code splitting chunk 129kB gzip, Exit Code `0` Impeccable).

---

## 📋 Paket Tugas Eksekusi Fase 6 (Accessibility Enhancement)

### 1. P0 — Penambahan `aria-label` pada Tombol Icon Murni
- **`src/components/TopNav.tsx`**:
  - Tombol notifikasi Bell (baris ~45): tambahkan `aria-label="Pemberitahuan notifikasi"` dan `title="Notifikasi"`.
  - Tombol avatar profile (baris ~52): tambahkan `aria-expanded={showDropdown}` dan `aria-haspopup="true"`.
- **`src/pages/SuratInternal.tsx`**:
  - Tombol refresh data: tambahkan `aria-label="Muat ulang data nota dinas"`.
  - Tombol copy: tambahkan `aria-label="Salin nomor nota dinas"`.
  - Tombol tutup modal: tambahkan `aria-label="Tutup jendela detail"`.
- **`src/pages/SuratEksternal.tsx`**:
  - Terapkan `aria-label` yang serupa pada tombol refresh, copy, dan close modal.

### 2. P1 — Koreksi Rasio Kontras Warna WCAG AA (>4.5:1)
- Di komponen yang memiliki background putih (`bg-white`):
  - Ubah teks sekunder berukuran kecil yang menggunakan `text-slate-400` menjadi `text-slate-600` (atau `text-slate-500`) agar lolos uji rasio kontras minimum 4.5:1.
  - Khususnya pada baris tabel metadata tanggal, perihal, dan icon pembantu.

### 3. P1 — Semantik Modal Dialog
- Pada kontainer modal di `SuratInternal.tsx` dan `SuratEksternal.tsx`:
  - Tambahkan atribut `role="dialog"` dan `aria-modal="true"`.

---

## 🔍 Kriteria Keberhasilan (Acceptance Gate)
1. `npm run lint` (`tsc --noEmit`) → 0 error.
2. `npm run build` → Build sukses tanpa error.
3. `frontend_detect` → Tetap Exit Code 0 (0 Slop Tells).
