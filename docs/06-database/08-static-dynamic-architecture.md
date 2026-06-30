# 08 — Arsitektur Database Statis & Dinamis

> Dokumen ini menjelaskan pemisahan data statis (regulasi, referensi) dari data dinamis (operasional) dalam database `mcp_knowledge`.

---

## Latar Belakang

Database `mcp_knowledge` menyimpan dua jenis data yang sangat berbeda karakteristiknya:

| Karakteristik | Data Statis | Data Dinamis |
|---|---|---|
| **Frekuensi perubahan** | Sangat jarang (hanya saat amandemen UU) | Setiap hari (setiap sinkronisasi, surat masuk) |
| **Frekuensi baca** | Sangat tinggi (RAG, rendering, lookup) | Sedang-tinggi (per request user) |
| **Jumlah baris** | Tetap (4.151 baris total) | Terus bertambah |
| **Optimasi ideal** | Cache agresif, read-only | Write-optimized, index per use-case |
| **Backup strategy** | Cukup sekali (atau saat ada amandemen) | Harus rutin (daily/incremental) |

---

## Implementasi yang Diterapkan

### Opsi A: Schema Separation

Tabel statis dipindahkan dari schema `public` ke schema `static`.  
Untuk backward compatibility, **views** read-only dibuat di schema `public` dengan nama yang sama.

```
PostgreSQL mcp_knowledge
├── schema: static    ← BASE TABLES (source of truth)
│   ├── uu23_metadata
│   ├── uu23_bab
│   ├── uu23_pasal
│   ├── uu23_ayat
│   ├── uu23_butir
│   ├── uu23_lampiran_bidang
│   ├── uu23_lampiran_sub_urusan
│   ├── uu23_lampiran_kewenangan
│   ├── uu23_lampiran_kewenangan_butir
│   ├── dari_lookup
│   ├── staff_details
│   └── korespondensi_source_config
│
└── schema: public    ← VIEWS (backward compatible, read-only)
    ├── uu23_metadata           → VIEW → static.uu23_metadata
    ├── uu23_bab                → VIEW → static.uu23_bab
    ├── uu23_pasal              → VIEW → static.uu23_pasal
    ... (dst)
    └── [+ semua tabel dinamis operasional]
```

**Keuntungan:** Kode aplikasi yang sudah ada (`SELECT * FROM uu23_pasal`) tetap berfungsi tanpa perubahan apapun karena VIEW transparan.

---

### Opsi C: Redis Cache Layer

`StaticDataCache` (singleton) memuat semua tabel statis ke Redis saat startup.

```
Startup sequence:
  1. PostgreSQL init
  2. Redis connect
  3b. StaticDataCache.warm_up()  ← Load static.* → Redis
  4+. Register tools, dll.

Runtime query:
  get_table("uu23_pasal")
    → Redis hit? → return instantly (~1ms)
    → Redis miss? → load from static.uu23_pasal → cache → return
```

#### Key Pattern Redis

| Key | Isi | TTL |
|-----|-----|-----|
| `static:{table}:all` | JSON array semua baris | ∞ (no expiry) |
| `static:{table}:by_id:{id}` | JSON satu baris | ∞ (no expiry) |
| `static:_meta` | Info kapan terakhir warm_up | ∞ |

#### Performa

Benchmark hasil pengujian:
- **100x `get_table("uu23_pasal")` (408 baris) via Redis**: ~115ms total, **~1.2ms per call**
- Tanpa cache (direct PostgreSQL): ~10-30ms per call
- **Penghematan latensi: ~10-25x lebih cepat**

---

## Cara Menggunakan StaticDataCache

```python
from core.static_cache import static_cache

# Ambil semua baris tabel
bab_list = await static_cache.get_table("uu23_bab")

# Lookup by primary key
pasal_5 = await static_cache.get_by_id("uu23_pasal", 5)

# Query dengan filter
lampiran_pendidikan = await static_cache.query(
    "uu23_lampiran_bidang",
    lambda r: r["nama_bidang"] == "PENDIDIKAN"
)

# Cek status cache
status = await static_cache.status()
```

---

## Daftar Tabel per Kategori

### 🪨 Tabel Statis (schema: `static`, cached di Redis)

| Tabel | Baris | Keterangan |
|-------|-------|------------|
| `uu23_metadata` | 1 | Identitas dokumen UU 23/2014 |
| `uu23_bab` | 27 | Bab-bab dalam UU |
| `uu23_pasal` | 408 | Pasal |
| `uu23_ayat` | 1.237 | Ayat |
| `uu23_butir` | 863 | Butir ketentuan |
| `uu23_lampiran_bidang` | 32 | Bidang urusan pemerintahan daerah |
| `uu23_lampiran_sub_urusan` | 164 | Sub-urusan |
| `uu23_lampiran_kewenangan` | 492 | Kewenangan per sub-urusan |
| `uu23_lampiran_kewenangan_butir` | 565 | Detail butir kewenangan |
| `dari_lookup` | 33 | Master data pengirim surat |
| `staff_details` | 322 | Master data staf internal |
| `korespondensi_source_config` | 7 | Konfigurasi sumber spreadsheet |

### ⚡ Tabel Dinamis (schema: `public`, langsung ke PostgreSQL)

| Tabel | Keterangan |
|-------|------------|
| `korespondensi_raw_pool` | Pool surat masuk (terus bertambah) |
| `surat_masuk_puu_internal` | Data operasional surat masuk PUU |
| `surat_keluar_puu` | Data operasional surat keluar PUU |
| `surat_untuk_substansi_puu` | Workflow substansi |
| `lembar_disposisi_bangda` | Disposisi Bangda |
| `surat_dari_luar_bangda` | Surat eksternal masuk Bangda |
| `disposisi_distributions` | Distribusi disposisi |
| `onedrive_puu_files` | Catalog file OneDrive (OCR/indexing) |
| `vision_results` | Hasil OCR/AI vision |
| `memories`, `ltm_memory` | AI memory (dinamis) |
| `knowledge_documents` | RAG knowledge base |
| `correspondence_events` | Event log korespondensi |
| ... | dst. |

---

## Cara Invalidasi Cache

Saat ada perubahan pada data statis (contoh: update `staff_details` karena ada mutasi pegawai):

```python
from core.static_cache import static_cache

# Invalidasi satu tabel
await static_cache.invalidate("staff_details")

# Warm up ulang tabel tersebut
await static_cache.warm_up(tables=["staff_details"])

# Atau invalidasi + warm_up semua sekaligus
await static_cache.invalidate()
await static_cache.warm_up()
```

Via Redis CLI (jika perlu manual):
```bash
redis-cli -p 6379 DEL "static:staff_details:all"
# Lalu restart service atau panggil warm_up via API
```

---

## Environment Variables

```env
STATIC_CACHE_ENABLED=true      # true/false — aktifkan cache
STATIC_CACHE_PREFIX=static:    # prefix key di Redis
STATIC_CACHE_TTL=0             # 0 = tidak expired
```

---

## File Terkait

| File | Keterangan |
|------|------------|
| [`core/static_cache.py`](../../core/mcp-unified/core/static_cache.py) | Implementasi StaticDataCache (singleton) |
| [`core/bootstrap.py`](../../core/mcp-unified/core/bootstrap.py) | Step 3b: warm_up dipanggil saat startup |
| [`scripts/migration_static_schema.py`](../../scripts/migration_static_schema.py) | Script SQL yang dijalankan untuk migrasi schema |
| [`scripts/migration_audit_uu23_puu.py`](../../scripts/migration_audit_uu23_puu.py) | Audit fixes sebelumnya (check constraint, index, dll) |

---

*Terakhir diperbarui: 2026-06-18*
