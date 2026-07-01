# 09 - DASHTU SUPD II Database Blueprint & Schema

## 1. Overview
Dokumen ini mendefinisikan *Entity Relationship* dan skema database SQLite yang digunakan pada proyek **DASHTU SUPD II** di `/home/aseps/MCP/DASHTU-SUPD-II`. Dokumen ini bertindak sebagai basis memori jangka panjang (*Long Term Memory*) bagi AI Agent agar tidak melupakan struktur awal dan dapat merujuk ke dokumen ini sebelum melakukan perubahan skema (*schema migration*) di masa depan.

> [!IMPORTANT]
> Sistem saat ini menggunakan **SQLite raw queries** tanpa bantuan ORM (seperti SQLAlchemy). Oleh karena itu, integritas relasi (Foreign Keys) dan perubahan struktur (*ALTER TABLE*) harus diperhatikan dengan sangat hati-hati secara manual.

## 2. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    USERS ||--o{ SURAT : creates
    USERS {
        string id PK
        string nama
        string email UK
        string password_hash
        string role "admin, op1, op2, op3, viewer"
        string nip UK
        string jabatan
        string unit_kerja
        timestamp created_at
    }

    SURAT ||--o{ DISPOSISI : has
    SURAT ||--o{ TINDAK_LANJUT : spawns
    SURAT {
        string id PK
        string no_surat UK
        string perihal
        string deskripsi
        string jenis "masuk, keluar"
        string status "diterima, didisposisi, selesai"
        string tgl_surat
        string tgl_terima
        string pengirim
        string tujuan
        string created_by FK "-> users.id"
        string file_path
    }

    DISPOSISI {
        string id PK
        string surat_id FK "-> surat.id"
        string isi_disposisi
        string prioritas "biasa"
        string ditujukan_kepada
        string created_by
        string batas_waktu
        string status "pending"
    }

    KEGIATAN ||--o{ LAPORAN : generates
    KEGIATAN ||--o{ TINDAK_LANJUT : requires
    KEGIATAN ||--o{ DOKUMENTASI : possesses
    KEGIATAN {
        string id PK
        string nama_kegiatan
        string deskripsi
        string bidang "PU, Perkim, Perhubungan, KP, Kominfo, Statistik"
        string tgl_mulai
        string tgl_selesai
        string status "planned"
        string lokasi
        integer progres_persen "DEFAULT 0"
    }

    LAPORAN {
        string id PK
        string judul
        string deskripsi
        string jenis
        string kegiatan_id FK "-> kegiatan.id"
        string status "draf"
        string created_by
    }

    TINDAK_LANJUT {
        string id PK
        string surat_id FK "-> surat.id"
        string kegiatan_id FK "-> kegiatan.id"
        string tindakan
        string prioritas
        string batas_waktu
        string status "belum"
        string hasil
    }

    DOKUMENTASI {
        string id PK
        string kegiatan_id FK "-> kegiatan.id"
        string judul
        string jenis_media "foto, video, audio, dokumen"
        string file_path
        string tgl_dokumentasi
    }

    BAHAN_PAPARAN {
        string id PK
        string judul
        string deskripsi
        string jenis "paparan"
        string mitra_terkait
        string tgl_paparan
        string status "draf"
        string created_by
        string file_path
    }

    AGENDA {
        string id PK
        string judul
        string deskripsi
        string jenis "rapat"
        string tgl_mulai
        string jam_mulai
        string lokasi
        string peserta
        string status "direncanakan"
    }

    ARSIP {
        string id PK
        string judul
        string kategori
        string kode_klasifikasi
        string jenis
        string no_dokumen
        string status "aktif"
    }
```

## 3. Penjelasan Entitas & Modul

1. **Modul Pengguna (Users)**
   - Akses role dibatasi pada 5 entitas pasti (`admin`, `op1`, `op2`, `op3`, `viewer`). 

2. **Modul Tata Usaha (Surat & Disposisi)**
   - `surat`: Pusat pencatatan alur administrasi (masuk/keluar). Menggunakan *physical file storage* yang di-*track* lewat atribut `file_path`.
   - `disposisi`: Turunan dari `surat` (ON DELETE CASCADE berlaku). Menandai instruksi pimpinan.

3. **Modul Operasional (Kegiatan, Laporan, Tindak Lanjut, Dokumentasi)**
   - `kegiatan`: Agenda pelaksanaan pekerjaan dengan pelacakan persentase lewat `progres_persen`.
   - `laporan`: Produk tertulis dari sebuah kegiatan.
   - `tindak_lanjut`: Dapat dipicu (*triggered*) oleh **Surat** (tindak lanjut surat) atau **Kegiatan** (tindak lanjut evaluasi kegiatan).
   - `dokumentasi`: Penyimpanan media pendukung operasional (foto, video, dsb) secara spesifik menunjuk ke ID kegiatan.

4. **Modul Pengetahuan & Jadwal (Bahan Paparan, Arsip, Agenda)**
   - `bahan_paparan`: Dokumen lepas tanpa terikat surat/kegiatan secara eksplisit.
   - `arsip`: Penumpukan repositori digital umum.
   - `agenda`: Kalender pertemuan/rapat.

## 4. Mekanisme Migration & Update
Mengingat tidak ada ORM, jika di masa depan kita menambahkan kolom, kode Python (`app.py`) menggunakan mekanisme *try-except* dasar untuk mencegah *crash* saat kolom sudah ada:
```python
try:
    c.execute('ALTER TABLE kegiatan ADD COLUMN progres_persen INTEGER DEFAULT 0')
except:
    pass
```
*Practice* ini harus dipertahankan atau diganti dengan *versioning table* (contoh: tabel `schema_migrations`) agar struktur tetap *trackable* jika aplikasi menjadi semakin besar.
