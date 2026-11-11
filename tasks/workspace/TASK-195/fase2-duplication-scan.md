# Fase 2 — Scratch Pad: Component Duplication & UI Pattern Audit

> **Target Workspace:** `workspace/korespondensi-server/frontend/src/`  
> **Tanggal Scan:** 2026-10-14  
> **Auditor:** Senior Supervisor (Antigravity) + Command Code Agent  
> **Status:** Analisis Statis Selesai — Temuan Terverifikasi

---

## 1. Subtask 195-E: Duplikasi UI Pattern Antar Halaman

### Temuan 1: Pola Date Formatting & Relative Time (Verbatim Duplicate)
- **Tingkat Keparahan:** `MEDIUM` (Code Smell & Tech Debt)
- **Lokasi Terdeteksi:**
  - `src/pages/SuratInternal.tsx` (baris 102–120): `formatDate()` & `formatDateTime()`
  - `src/pages/SuratEksternal.tsx` (baris 81–105): `formatDate()` & `formatDateTime()`
  - `src/pages/LembarDisposisi.tsx`: implementasi custom date formatting
  - `src/pages/Arsip.tsx`: impor `date-fns` langsung untuk formatting inline
- **Akar Masalah:** `src/lib/utils.ts` tidak mengekspos helper format tanggal terstandar (`formatDateID`, `formatDateTimeID`).
- **Rekomendasi Refaktor:** Pindahkan helper format tanggal ke `src/lib/utils.ts` dan ekspor fungsi tunggal berstandar `id-ID`.

### Temuan 2: Pola Clipboard Copy State & Timeout
- **Tingkat Keparahan:** `LOW`
- **Lokasi Terdeteksi:**
  - `src/pages/SuratInternal.tsx` (baris 75–79): `handleCopy` + `useState(false)`
  - `src/pages/SuratEksternal.tsx` (baris 75–79): `handleCopy` + `useState(false)`
- **Rekomendasi Refaktor:** Buat custom hook `useClipboardCopy()` di `src/lib/hooks.ts` atau fungsi utilitas terpusat.

### Temuan 3: Duplikasi Search Bar & Filter Tab Boilerplate
- **Tingkat Keparahan:** `MEDIUM`
- **Lokasi Terdeteksi:**
  - `SuratInternal.tsx` dan `SuratEksternal.tsx` memiliki struktur JSX search bar dan pill verification tabs (`all`, `verified`, `unverified`) dengan 85 baris markup yang 95% identik.
- **Rekomendasi Refaktor:** Abstraksikan menjadi komponen reusable:
  - `<FilterTabs tabs={...} activeTab={...} onChange={...} />`
  - `<SearchInput value={...} onChange={...} onReset={...} placeholder={...} />`

---

## 2. Subtask 195-F: Evaluasi Reusabilitas Komponen Modal

### Temuan 4: Inline Modal Pop-up Berukuran Besar (>300 baris per file)
- **Tingkat Keparahan:** `HIGH` (Maintainability & Component Bloat)
- **Lokasi Terdeteksi:**
  - `src/pages/SuratInternal.tsx` (baris 500–840): Modal detail + edit tanggal PUU ditulis inline di dalam JSX halaman utama (~340 baris).
  - `src/pages/SuratEksternal.tsx` (baris 350–590): Modal detail + AI summary viewer ditulis inline (~240 baris).
- **Dampak:** File page membengkak hingga 800+ baris dan menyulitkan pengujian unit serta memicu re-render seluruh halaman saat state modal berubah.
- **Rekomendasi Refaktor:**
  - Buat komponen modal terpisah yang modular dan menerima props data:
    - `src/components/modals/SuratInternalModal.tsx`
    - `src/components/modals/SuratEksternalModal.tsx`
  - Gunakan dasar `<ModalWrapper isOpen={...} onClose={...} title={...}>` generik.

---

## 3. Subtask 195-G: Empty State & Loading Skeleton Audit

### Temuan 5: Pola Loading Menggunakan Spinner Monoton (No Skeletons)
- **Tingkat Keparahan:** `MEDIUM` (UX Degradation & Layout Shift)
- **Lokasi Terdeteksi:**
  - Di seluruh halaman (`SuratInternal.tsx`, `SuratEksternal.tsx`, `Dashboard.tsx`, `Arsip.tsx`):
    ```tsx
    <div className="flex items-center justify-center py-16 text-slate-400 gap-2">
      <RefreshCw size={18} className="animate-spin" />
      <span>Memuat data...</span>
    </div>
    ```
- **Dampak:** Terjadi *Cumulative Layout Shift (CLS)* saat data selesai dimuat, tampilan terasa kaku (*AI-boilerplate feel*).
- **Rekomendasi Refaktor:** Pasang komponen `<TableSkeleton rows={5} />` dan `<CardSkeleton />` yang memanfaatkan token animatif Tailwind v4 (`animate-pulse bg-slate-800/40`).

### Temuan 6: Inkonsistensi Klien HTTP (`axios` ad-hoc vs `api.ts` terpusat)
- **Tingkat Keparahan:** `HIGH` (Security & Auth Token Bypass)
- **Lokasi Terdeteksi:**
  - `SuratInternal.tsx:89`: `axios.get(`${API_BASE_URL}/api/surat-internal`)`
  - `SuratEksternal.tsx:43`: `axios.get(`${API_BASE_URL}/api/surat-eksternal`)`
  - `Arsip.tsx:33`: `axios.get('/api/arsip/puu')`
- **Akar Masalah:** Padahal sudah tersedia `src/lib/api.ts` yang otomatis menyuntikkan token `Authorization: Bearer <token>` dari `localStorage`.
- **Rekomendasi Refaktor:** Ganti semua pemanggilan `axios` langsung dengan `import api from '@/lib/api'`.

---

## 4. Matriks Rekomendasi Tindakan Fase 2

| Prioritas | Item Tindakan | File Sasaran | Dampak Perbaikan |
| :---: | :--- | :--- | :--- |
| **P0** | Standardisasi Klien HTTP ke `src/lib/api.ts` | `SuratInternal.tsx`, `SuratEksternal.tsx`, `Arsip.tsx` | Menjamin injeksi auth token & interceptor 401 |
| **P1** | Ekstraksi Helper `formatDateID`, `formatDateTimeID`, `copyToClipboard` | `src/lib/utils.ts` | Mengeliminasi ~80 baris duplikasi fungsi di 4 halaman |
| **P1** | Pembuatan Komponen `<TableSkeleton />` & `<EmptyState />` | `src/components/common/` | Mengeliminasi layout shift dan meningkatkan kepuasan visual UX |
| **P2** | Ekstraksi Inline Modals ke `src/components/modals/` | `SuratInternal.tsx`, `SuratEksternal.tsx` | Memangkas ukuran file page dari ~850 baris menjadi ~350 baris |
