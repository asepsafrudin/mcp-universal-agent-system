# Fase 5 — Scratch Pad: Performance Hotspots & Bundle Audit

> **Target Workspace:** `workspace/korespondensi-server/frontend/`  
> **Tanggal Scan:** 2026-10-14  
> **Auditor:** Senior Supervisor (Antigravity) + Command Code Agent  
> **Status:** Analisis Selesai — Temuan Terverifikasi

---

## 1. Subtask 195-P: Bundle Size & Monolithic Route Import (Critical Hotspot)

### Temuan Utama: Single Monolithic Bundle (1.41 MB)
- **Tingkat Keparahan:** `HIGH` (Initial Page Load & Mobile FCP/LCP)
- **Kondisi:**
  - File hasil build Vite:
    ```
    dist/assets/index-DRwowIvU.js   1,409.79 kB │ gzip: 373.25 kB
    ```
  - Peringatan build: `(!) Some chunks are larger than 500 kB after minification.`
  - **Akar Masalah:** Di `src/App.tsx`, seluruh 18 halaman aplikasi (`Dashboard`, `LembarDisposisi`, `SuratInternal`, `SuratEksternal`, `Pengaturan`, dan 12 sub-halaman `evaluasi-uu23`) di-import secara statis di level atas:
    ```tsx
    import Dashboard from './pages/Dashboard';
    import SuratInternal from './pages/SuratInternal';
    import SuratEksternal from './pages/SuratEksternal';
    import LembarDisposisi from './pages/LembarDisposisi';
    import Vault from './pages/Vault';
    import Arsip from './pages/Arsip';
    import Pengaturan from './pages/Pengaturan';
    import { EvaluasiLayout, BatangTubuhPage, ... } from './pages/evaluasi-uu23';
    ```
- **Dampak:** Pengguna yang hanya ingin membuka Dashboard di awal tetap dipaksa mengunduh dan mem-parse JavaScript untuk seluruh modul berat (`Pengaturan` 80 KB, `evaluasi-uu23`, modul PDF viewer, dll).
- **Rekomendasi Refaktor:**
  Terapkan **Route-Based Code Splitting** menggunakan `React.lazy()` dan `<Suspense fallback={<TableSkeleton />}>`:
  ```tsx
  const Dashboard = React.lazy(() => import('./pages/Dashboard'));
  const SuratInternal = React.lazy(() => import('./pages/SuratInternal'));
  const SuratEksternal = React.lazy(() => import('./pages/SuratEksternal'));
  const LembarDisposisi = React.lazy(() => import('./pages/LembarDisposisi'));
  const Pengaturan = React.lazy(() => import('./pages/Pengaturan'));
  ```
  **Estimasi Dampak:** Memangkas ukuran bundle awal (*entry bundle*) dari **1.41 MB ➔ ~200-300 KB** (pengurangan hingga 75%).

---

## 2. Subtask 195-N & 195-O: Hook Dependencies & Re-render Hotspots

### Status Positif:
- ✅ **Clean Dependencies:** `useEffect` di halaman utama telah dipasangkan dengan `useCallback` dan dependency array yang valid, tanpa missing dependencies yang memicu infinite re-fetch.
- ✅ **State Hoisting:** Array master dan skema warna di `Arsip.tsx` telah sukses di-hoist ke luar render body pada Fase 3.

### Temuan Minor:
- **Lokasi:** `src/pages/SuratEksternal.tsx` masih menggunakan `useState` + `useEffect` manual (belum mengadopsi `useQuery` seperti yang telah sukses diterapkan pada `SuratInternal.tsx` di Fase 3).
- **Rekomendasi:** Terapkan `useQuery` pada `SuratEksternal.tsx` untuk menyelaraskan arsitektur caching.

---

## 3. Matriks Rekomendasi Tindakan Fase 5

| Prioritas | Item Tindakan | File Sasaran | Dampak Perbaikan |
| :---: | :--- | :--- | :--- |
| **P0** | Implementasi `React.lazy()` & `Suspense` untuk Route-Based Code Splitting | `src/App.tsx` | Memangkas entry bundle dari **1.41 MB ➔ ~250 KB** (menghilangkan warning Vite chunk 500kB). |
| **P1** | Konfigurasi `manualChunks` di `vite.config.ts` untuk vendor libraries (`vendor-react`, `vendor-tanstack`, `vendor-icons`) | `vite.config.ts` | Mengoptimasi caching browser antar versi rilis. |
| **P1** | Migrasi data fetching `SuratEksternal.tsx` ke `useQuery` | `src/pages/SuratEksternal.tsx` | Caching 5 menit dan zero layout shift saat navigasi. |
