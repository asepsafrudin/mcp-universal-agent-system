# Fase 3 — Scratch Pad: Hardcoded Values & Anti-Patterns Audit

> **Target Workspace:** `workspace/korespondensi-server/frontend/src/`  
> **Tanggal Scan:** 2026-10-14  
> **Auditor:** Senior Supervisor (Antigravity) + Command Code Agent  
> **Status:** Analisis Statis Selesai — Temuan Terverifikasi

---

## 1. Subtask 195-H: Magic Values, Inline Styles & Hardcoded URLs

### Status Positif (Clean Aspects):
- ✅ **Zero `http://localhost`:** Tidak ditemukan URL localhost atau IP hardcoded pada kode produksi. Seluruh API menggunakan jalur relatif `/api` melalui `src/lib/api.ts`.
- ✅ **Zero Arbitrary Pixel Styling:** Tidak ditemukan pola `[Npx]` ad-hoc pada halaman utama; styling menggunakan utilitas Tailwind standar.
- ✅ **Inline Styles Terisolasi:** Atribut `style={{ ... }}` hanya digunakan pada `PdfInteractiveViewer.tsx` untuk koordinat teks dinamis (*bounding box highlight* dan *selection position*), yang merupakan use case koordinat canvas valid.

### Temuan Minor (Perlu Penyesuaian):
- **Lokasi:** `src/pages/Arsip.tsx` baris 71:
  ```ts
  const DEFAULT_THEME = { dot: 'bg-indigo-500 shadow-indigo-500/50', border: 'border-slate-800/60', badge: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/20' };
  ```
  Masih tersisa warna `bg-indigo-500` / `text-indigo-400` sebagai fallback theme bidang arsip.
  - **Rekomendasi:** Ganti dengan tema netral Kemendagri Navy/Slate: `dot: 'bg-blue-600 shadow-blue-600/50'`, `badge: 'text-blue-400 bg-blue-900/30'`.

---

## 2. Subtask 195-I: State Management & Data Fetching Patterns

### Temuan Utama: Underutilization of TanStack Query (Uncached Ad-Hoc Data Fetching)
- **Tingkat Keparahan:** `HIGH` (Performance & UX Degradation)
- **Kondisi:**
  - Dependensi `@tanstack/react-query` v5 telah terpasang dan `QueryClientProvider` sudah terkonfigurasi di `src/providers/QueryClientProvider.tsx` (`staleTime: 5 menit`, `retry: 2`).
  - `useDashboardStore` di `src/stores/dashboardStore.ts` telah menerapkan caching yang baik dengan Zustand.
  - **NAMUN**, halaman operasional utama ([`SuratInternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratInternal.tsx), [`SuratEksternal.tsx`](../../workspace/korespondensi-server/frontend/src/pages/SuratEksternal.tsx), [`Arsip.tsx`](../../workspace/korespondensi-server/frontend/src/pages/Arsip.tsx), [`LembarDisposisi.tsx`](../../workspace/korespondensi-server/frontend/src/pages/LembarDisposisi.tsx)) **tidak memanfaatkan cache**. Semuanya mengulang pola:
    ```tsx
    const [data, setData] = useState<...[]>([]);
    const [loading, setLoading] = useState(true);
    useEffect(() => { fetchData(); }, []);
    ```
- **Dampak:**
  1. Setiap kali pengguna berpindah halaman (misal: Surat Internal ➔ Dashboard ➔ Surat Internal), data di-request ulang dari database server, layar kembali menampilkan skeleton loader (*layout shift*).
  2. Beban request HTTP ke backend korespondensi meningkat tidak perlu.
  3. Tidak ada *automatic garbage collection* atau *background revalidation*.
- **Rekomendasi Refaktor:**
  Migrasikan fetching data surat internal, eksternal, dan arsip menggunakan `useQuery`:
  ```tsx
  const { data, isLoading, refetch } = useQuery({
    queryKey: ['surat-internal', search, statusFilter],
    queryFn: () => api.get('/surat-internal', { params: { q: search } }).then(res => res.data.data),
  });
  ```

---

## 3. Subtask 195-J: Alokasi Objek Master di Dalam Render Body

### Temuan: Alokasi Array/Objek Konfigurasi di Dalam Render Loop
- **Tingkat Keparahan:** `MEDIUM` (Re-render Garbage Collection Pressure)
- **Lokasi Terdeteksi:**
  - `src/pages/Arsip.tsx` (baris 49–71): Deklarasi `BIDANG_ORDER` (array 8 item) dan `BIDANG_THEME` (objek record 8 kategori) didefinisikan **di dalam** badan fungsi komponen `Arsip()`.
- **Dampak:** Setiap kali user mengetik 1 huruf di kolom pencarian `searchTerm`, objek `BIDANG_THEME` dialokasikan ulang di memori V8 runtime.
- **Rekomendasi Refaktor:**
  Pindahkan `BIDANG_ORDER` dan `BIDANG_THEME` ke luar fungsi komponen atau ke file `src/constants/arsip.ts`.

### Temuan: Monolit Halaman `Pengaturan.tsx` (1.739 Baris)
- **Tingkat Keparahan:** `HIGH` (Maintainability & Single Responsibility Violation)
- **Kondisi:** Berkas `src/pages/Pengaturan.tsx` berisi 1.739 baris yang mencampuradukkan 5 tab domain berbeda:
  1. Database Management & Status
  2. Manajemen User RBAC
  3. Struktur Entitas & SOTK Bangda
  4. Manajemen Pegawai & Jabatan
  5. Konfigurasi Sistem
- **Rekomendasi Refaktor:**
  Dekomposisi tab-tab Pengaturan ke dalam sub-komponen terpisah di `src/pages/pengaturan/`:
  - `TabDatabase.tsx`
  - `TabUsers.tsx`
  - `TabPegawai.tsx`
  - `TabSotk.tsx`

---

## 4. Matriks Rekomendasi Tindakan Fase 3

| Prioritas | Item Tindakan | File Sasaran | Estimasi Dampak |
| :---: | :--- | :--- | :--- |
| **P0** | Hoist master array `BIDANG_ORDER` & `BIDANG_THEME` keluar render body + bersihkan sisa `bg-indigo-500` | `src/pages/Arsip.tsx` | Menghilangkan alokasi memori berulang saat user search input & konsistensi warna. |
| **P1** | Adopsi `useQuery` TanStack Query untuk data fetching & caching 5 menit | `SuratInternal.tsx`, `SuratEksternal.tsx`, `Arsip.tsx` | Eliminasi layar kedip saat navigasi antar-halaman, data instan dari cache. |
| **P2** | Modularisasi monolit `Pengaturan.tsx` (1.739 baris) ke sub-komponen tab | `src/pages/Pengaturan.tsx` ➔ `src/pages/pengaturan/` | Meningkatkan maintainability dan kecepatan reload HMR Vite. |
