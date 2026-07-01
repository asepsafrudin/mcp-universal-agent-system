# 05 - DASHTU SUPD II Architecture

## 1. Overview
Projek **DASHTU SUPD II** (Dashboard Tata Usaha Terpadu SUPD II) merupakan aplikasi prototipe untuk manajemen dokumen, kegiatan, laporan, dan tindak lanjut di lingkungan SUPD II Kemendagri. Repositori proyek berada di `/home/aseps/MCP/DASHTU-SUPD-II`.

## 2. Current State & Tech Stack
Awalnya dibangun menggunakan Streamlit, kini aplikasi telah sepenuhnya dimigrasi dan diimplementasikan ulang menjadi aplikasi web modern berbasis *Full-Stack* (FastAPI + React).

### A. Backend (Python FastAPI)
- **File Utama:** `api/main.py`.
- **API Framework:** FastAPI.
- **Database:** SQLite lokal (`dashtu_supd2.db`) dengan *raw query* yang diintegrasikan langsung pada endpoint.
- **Modul API Tersedia:**
  - Login & Authentication
  - Dashboard Analytics (agregat surat & kegiatan per bidang)
  - Modul Surat (CRUD Surat Masuk & Disposisi)
  - Modul Agenda Pimpinan (CRUD & update status kehadiran)
  - Modul Tindak Lanjut (Tracking disposisi dengan status)
  - Modul Manajemen Kegiatan (Pencatatan acara/rapat dengan filter bidang)

### B. Frontend (React + Vite)
- **File Utama:** `src/App.tsx`, `src/pages/`, `src/components/`.
- **UI Framework:** React 19 (via Vite).
- **Styling & Animasi:** Tailwind CSS v4, `lucide-react` untuk ikon.
- **Library Tambahan:** 
  - `react-big-calendar` untuk tampilan Kalender di Modul Agenda.
  - `date-fns` untuk manajemen format waktu dan tanggal.
  - `axios` untuk integrasi *client-server* API.
- **Fitur Tersedia & Status:**
  - **Dashboard:** ✅ Selesai (Glassmorphism layout, Chart placeholder & Live stats).
  - **Surat & Disposisi:** ✅ Selesai (UI form dan daftar/tabel surat).
  - **Agenda Pimpinan:** ✅ Selesai (Tampilan ganda: Calendar View & Kanban View).
  - **Tindak Lanjut:** ✅ Selesai (UI Kanban Board interaktif dengan prioritas).
  - **Manajemen Kegiatan:** ✅ Selesai (UI Grid Cards dengan badge warna & filter per bidang).
  - **Laporan:** 🚧 Sedang dikembangkan.

## 3. Struktur Skema Database
Sistem menyimpan berbagai entitas yang saling berelasi:
- `users`: Menyimpan kredensial dan role (Admin, dll).
- `surat` & `disposisi`: Mencatat siklus administrasi surat dan perintah dari pimpinan.
- `agenda`: Berelasi dengan surat undangan, menyimpan status kehadiran pimpinan.
- `tindak_lanjut`: Tracker penugasan disposisi (berstatus Belum/Proses/Selesai).
- `kegiatan`: Modul operasional mencatat acara berdasarkan Bidang Pengampu (SD.I, SD.II, dll).
- `laporan`, `bahan_paparan`, `arsip`: (Rencana) Modul penyimpanan pengetahuan/dokumen pelaporan.

### Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    SURAT {
        string id PK
        string no_surat
        string perihal
        string jenis
        string pengirim
        string tujuan
    }
    
    DISPOSISI {
        string id PK
        string surat_id FK
        string no_agenda
        string diteruskan_kepada
        string arahan
        string catatan
    }
    
    AGENDA {
        string id PK
        string surat_id FK
        string judul_acara
        string lokasi
        datetime waktu_mulai
        string status_kehadiran
    }
    
    KEGIATAN {
        string id PK
        string nama_kegiatan
        string bidang
        datetime tanggal_mulai
        string status
    }
    
    TINDAK_LANJUT {
        string id PK
        string surat_id FK "nullable"
        string kegiatan_id FK "nullable"
        string tindakan
        string status
        string hasil
    }

    SURAT ||--o| DISPOSISI : "mempunyai detail disposisi"
    SURAT ||--o| AGENDA : "bisa memicu agenda rapat"
    SURAT ||--o{ TINDAK_LANJUT : "bisa memiliki penugasan"
    KEGIATAN ||--o{ TINDAK_LANJUT : "bisa menghasilkan penugasan"
```

## 4. Keputusan Arsitektural untuk Pengembangan
Pilihan arsitektural telah ditetapkan pada **Opsi 2: Migrasi ke React & Full-Stack (Modern & Scalable)**.
- **Backend (Python)** saat ini ditangani oleh `uvicorn` (FastAPI) yang berjalan di port `8001`.
- **Frontend (Node/Vite)** berjalan sebagai *dev server* mandiri.
- **Modul Selesai Dibangun:** Modul Kegiatan, Modul Laporan Pelaksanaan, dan Repositori Bank Paparan.
- **Prioritas Selanjutnya:** Mengembangkan *script* migrasi (ETL) otomatis untuk menarik data lama (dari file `.csv` sistem *legacy*) ke dalam database SQLite baru tanpa input manual.

## 5. Rencana Iterasi Mendatang (Future Work)
- **Data Ingestion/Migrasi CSV (DITUNDA):** Proses ETL dari CSV Sikerja lama ditunda pelaksanaannya untuk 1 minggu ke depan (berdasarkan keputusan pada awal Juli 2026).
- **Integrasi Penuh Bank Paparan:** Saat ini Bank Paparan berfungsi sebagai repositori mandiri. Pada iterasi mendatang, fitur *"Pilih dari Bank Paparan"* akan diintegrasikan langsung ke dalam Form Kegiatan dan Form Agenda. Dengan begitu, *file* presentasi yang sudah ada di Bank Paparan dapat ditautkan (via tabel `relasi_paparan`) ke berbagai kegiatan tanpa harus diunggah ulang secara berlebihan.

*(Dokumentasi ini telah diperbarui oleh AI Agent pada Juli 2026 sebagai basis pengetahuan proyek di MCP Environment)*
