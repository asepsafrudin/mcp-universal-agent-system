# Handoff Brief: Command Code Agent — TASK-196 (Dekomposisi Monolit `Pengaturan.tsx`)

**Tanggal:** 2026-10-14  
**Target:** `workspace/korespondensi-server/frontend/`  
**PIC Eksekusi Teknis:** Command Code Agent  
**Supervisor / Reviewer:** Senior Supervisor (Antigravity Agent)  

---

## 📌 Peringatan Kritis Memori (Mencegah OOM WSL Crash)
> [!CAUTION]
> **DILARANG** menjalankan `npm run lint && npm run build` secara berurutan tanpa alokasi heap terbatas. 
> Selalu jalankan satu per satu dengan prefix batas memori:
> ```bash
> NODE_OPTIONS="--max-old-space-size=2048" npm run lint
> NODE_OPTIONS="--max-old-space-size=2048" npm run build
> ```

---

## 🎯 Sasaran Pekerjaan
Monolit `src/pages/Pengaturan.tsx` saat ini berukuran **1.739 baris** (80.7 KB).
Tugas Anda adalah mendekomposisi file ini menjadi arsitektur modular yang rapi, dengan target shell `Pengaturan.tsx` **< 150 baris** tanpa regresi fungsi.

---

## 📋 Fase Eksekusi & Instruksi Teknis

### Fase 1: Sentralisasi Tipe & Shared Component (P0)

1. **Buat file `src/types/pengaturan.ts`:**
   Pindahkan interface berikut dari `Pengaturan.tsx` (baris 12–62, 99–103, 582–586, 890–895, 1029–1033):
   - `User`
   - `Pegawai`
   - `Jabatan`
   - `Entitas`
   - `UserModalProps`
   - `PegawaiModalProps`
   - `JabatanModalProps`
   - `EntitasModalProps`
   - Export juga tipe/enum pendukung jika ada.

2. **Buat file `src/components/RoleBadge.tsx`:**
   Pindahkan konstanta `ROLE_LABELS` (baris 76–85) dan komponen `RoleBadge` (baris 87–94).
   Export `ROLE_LABELS` dan `RoleBadge` (default atau named export).

---

### Fase 2: Dekomposisi Tab Database & Master Istilah (P1)

1. **Buat direktori:** `src/pages/pengaturan/`
2. **Buat `src/pages/pengaturan/TabDatabase.tsx`:**
   - Ekstrak logika sinkronisasi database dari `Pengaturan.tsx` (baris 1604–1632 & 1671–1722).
   - **Modernisasi HTTP:** Ganti pemanggilan `fetch('/api/admin/full-sync', { headers: getAuthHeaders() })` dengan `api.post('/admin/full-sync')` dari `src/lib/api.ts`.
   - Gunakan icon dari `lucide-react`: `Database`, `RefreshCw`, `CheckCircle`, `AlertTriangle`.
3. **Buat `src/pages/pengaturan/TabMasterIstilah.tsx`:**
   - Ekstrak seluruh `function TabMasterIstilah()` (baris 1421–1601).
   - Ganti `fetch` manual dengan instance `api` dari `src/lib/api.ts` (atau sesuaikan dengan pola `api.get` / `api.post`).

---

### Fase 3: Dekomposisi Tab Manajemen Akun & Pegawai (P1)

1. **Buat `src/pages/pengaturan/UserModal.tsx`:**
   - Ekstrak `function UserModal(...)` (baris 105–386).
   - Impor tipe dari `src/types/pengaturan.ts` dan `ROLE_LABELS` dari `src/components/RoleBadge.tsx`.
   - Ganti `fetch` / `getAuthHeaders` dengan `api` dari `src/lib/api.ts`.
2. **Buat `src/pages/pengaturan/TabUsers.tsx`:**
   - Ekstrak `function TabManajemenAkun()` (baris 388–580).
   - Impor `UserModal` dari `./UserModal` dan `RoleBadge` dari `src/components/RoleBadge`.
   - Gunakan `api` dari `src/lib/api.ts` untuk fetch users, toggle status, dan hapus user.
3. **Buat `src/pages/pengaturan/PegawaiModal.tsx`:**
   - Ekstrak `function PegawaiModal(...)` (baris 582–728).
   - Impor `Pegawai`, `Jabatan`, `Entitas`, `PegawaiModalProps` dari `src/types/pengaturan.ts`.
   - Gunakan `api` dari `src/lib/api.ts`.
4. **Buat `src/pages/pengaturan/TabPegawai.tsx`:**
   - Ekstrak `function TabManajemenPegawai()` (baris 730–888).
   - Impor `PegawaiModal` dari `./PegawaiModal`.
   - Gunakan `api` dari `src/lib/api.ts`.

---

### Fase 4: Dekomposisi Tab Manajemen Struktur & Jabatan (P1)

1. **Buat `src/pages/pengaturan/EntitasModal.tsx`:**
   - Ekstrak `function EntitasModal(...)` (baris 890–1027).
   - Gunakan `api` dari `src/lib/api.ts`.
2. **Buat `src/pages/pengaturan/JabatanModal.tsx`:**
   - Ekstrak `function JabatanModal(...)` (baris 1029–1134).
   - Gunakan `api` dari `src/lib/api.ts`.
3. **Buat `src/pages/pengaturan/TabStruktur.tsx`:**
   - Ekstrak `function TabManajemenStruktur()` (baris 1136–1419).
   - Impor `EntitasModal` dan `JabatanModal` dari file lokal.
   - Gunakan `api` dari `src/lib/api.ts`.

---

### Fase 5: Refaktor Shell Utama `Pengaturan.tsx` & Quality Gates (P0)

1. **Rombak `src/pages/Pengaturan.tsx`:**
   - Shell utama kini hanya mengimpor:
     - Tab components: `TabDatabase`, `TabMasterIstilah`, `TabUsers`, `TabPegawai`, `TabStruktur` dari `./pengaturan/`.
     - Icon dari `lucide-react`: `Database`, `BookOpen`, `Users`, `Briefcase`, `Building`.
   - State aktif tab: `'database' | 'master_istilah' | 'users' | 'pegawai' | 'struktur'`.
   - Cek `isAdmin` dari session auth.
   - Struktur render hanya header, tab selector, dan conditional rendering per sub-tab.
   - Ukuran baris harus **< 150 baris**.

2. **Jalankan Verifikasi Kualitas:**
   ```bash
   cd /home/aseps/MCP/workspace/korespondensi-server/frontend
   NODE_OPTIONS="--max-old-space-size=2048" npm run lint
   NODE_OPTIONS="--max-old-space-size=2048" npm run build
   ```

3. **Verifikasi Gate Impeccable:**
   Pastikan tidak ada regresi styling atau anti-pattern visual:
   ```bash
   python3 -c "import urllib.request, json; ..." # atau panggil tool frontend_detect
   ```

---

## 🔍 Kriteria Selesai (DoD)
- [ ] File `src/pages/Pengaturan.tsx` < 150 baris.
- [ ] 5 Sub-tab dan modal dialog berada di folder `src/pages/pengaturan/`.
- [ ] Tipe data terpusat di `src/types/pengaturan.ts`.
- [ ] `ROLE_LABELS` & `RoleBadge` di `src/components/RoleBadge.tsx`.
- [ ] Fungsi manual `getAuthHeaders()` tereliminasi dan digantikan oleh `api.ts`.
- [ ] `npm run lint` menghasilkan 0 error (`tsc --noEmit`).
- [ ] `npm run build` berhasil tanpa chunk warning.
- [ ] Laporkan ringkasan hasil eksekusi kembali ke Senior Supervisor.
