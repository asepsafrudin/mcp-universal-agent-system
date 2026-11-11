# Fase 6 — Scratch Pad: Accessibility (a11y) & WCAG AA Audit

> **Target Workspace:** `workspace/korespondensi-server/frontend/src/`  
> **Tanggal Scan:** 2026-10-14  
> **Auditor:** Senior Supervisor (Antigravity) + Command Code Agent  
> **Status:** Analisis Statis Selesai — Temuan Terverifikasi

---

## 1. Subtask 195-Q: Rasio Kontras Warna (WCAG AA Compliance)

### Temuan Utama: Teks Slate Terlalu Terang di Atas Latar Belakang Putih
- **Tingkat Keparahan:** `HIGH` (Accessibility Barrier & Low Readability)
- **Kondisi:**
  - Di beberapa tabel dan form ([`SuratInternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratInternal.tsx), [`SuratEksternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratEksternal.tsx), [`TopNav.tsx`](../../workspace/korespondensi-server/frontend/src/components/TopNav.tsx)):
    - Subtitle, label tanggal, dan icon menggunakan kelas `text-slate-400` (`#94A3B8`) langsung di atas latar belakang putih (`bg-white` / `#FFFFFF`).
  - **Uji Rasio Kontras WCAG:**
    - `#94A3B8` (Slate 400) vs `#FFFFFF` (White) = **2.68:1** (FAIL WCAG AA — Standar minimum adalah **4.5:1** untuk teks normal).
- **Rekomendasi Refaktor:**
  Tingkatkan kejelasan teks sekunder di atas kanvas terang menjadi minimal `text-slate-600` (`#475569`, kontras **7.0:1** PASS) atau `text-slate-500` (`#64748B`, kontras **4.6:1** PASS).

---

## 2. Subtask 195-R: Missing Accessible Labels pada Icon Buttons

### Temuan: Tombol Icon Tanpa `aria-label` / `title`
- **Tingkat Keparahan:** `MEDIUM` (Screen Reader Inaccessibility)
- **Lokasi Terdeteksi:**
  1. [`src/components/TopNav.tsx`](../../workspace/korespondensi-server/frontend/src/components/TopNav.tsx#L45):
     - Tombol Notifikasi: `<button className="relative p-2 ..."><Bell className="w-5 h-5" /></button>` (tanpa `aria-label="Notifikasi"`).
  2. [`src/pages/SuratInternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratInternal.tsx) & [`src/pages/SuratEksternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratEksternal.tsx):
     - Tombol Refresh: tombol dengan icon `<RefreshCw />` tanpa label teks atau aria-label.
     - Tombol Copy: tombol icon `<Copy />` tanpa aria-label penjelas.
     - Tombol Tutup Modal: `<button onClick={...}><X size={18} /></button>` tanpa `aria-label="Tutup jendela detail"`.
- **Rekomendasi Refaktor:**
  Tambahkan atribut `aria-label` dan `title` deskriptif pada semua icon button murni:
  - `aria-label="Muat ulang data"`
  - `aria-label="Salin nomor nota dinas"`
  - `aria-label="Tutup modal"`

---

## 3. Subtask 195-S: Semantik Dialog & Atribut State ARIA

### Temuan: Modal Overlay Tanpa Atribut `role="dialog"` dan `aria-modal="true"`
- **Tingkat Keparahan:** `MEDIUM`
- **Kondisi:**
  - Modal detail pada `SuratInternal.tsx`, `SuratEksternal.tsx`, dan `Arsip.tsx` dibangun menggunakan elemen generic:
    ```tsx
    <div className="fixed inset-0 z-50 ...">
      <div className="bg-white rounded-2xl ...">
    ```
  - Tidak memiliki atribut semantik modal dialog yang memudahkan navigasi keyboard (*Focus Trap*) dan pembaca layar.
- **Rekomendasi Refaktor:**
  Tambahkan atribut semantik standar:
  ```tsx
  <div 
    role="dialog" 
    aria-modal="true" 
    aria-labelledby="modal-title"
    className="fixed inset-0 z-50 ..."
  >
  ```
  Serta sematkan `aria-expanded={showDropdown}` pada tombol avatar user profile di `TopNav.tsx`.

---

## 4. Matriks Rekomendasi Tindakan Fase 6

| Prioritas | Item Tindakan | File Sasaran | Dampak Perbaikan |
| :---: | :--- | :--- | :--- |
| **P0** | Tambahkan `aria-label` pada tombol icon (Bell di TopNav, Refresh, Copy, Close Modal) | `TopNav.tsx`, `SuratInternal.tsx`, `SuratEksternal.tsx` | Memungkinkan navigasi pembaca layar (screen reader). |
| **P1** | Koreksi rasio kontras teks `text-slate-400` di atas bg-white ke `text-slate-600` | `SuratInternal.tsx`, `SuratEksternal.tsx`, `TopNav.tsx` | Memenuhi standar rasio kontras WCAG AA (>4.5:1). |
| **P1** | Tambahkan semantik `role="dialog"`, `aria-modal="true"`, dan `aria-expanded` | `SuratInternal.tsx`, `SuratEksternal.tsx`, `TopNav.tsx` | Semantik aksesibilitas modal dan dropdown terstandar. |
