# Pipeline Sinkronisasi Baseline Relasional UU 23/2014

> **Status:** Otoritatif & Aktif (Sejak TASK-233, 2026-10-20)  
> **Komponen Terkait:** `uu23_lampiran_kewenangan`, `uu23_lampiran_kewenangan_butir`, `matriks_komparasi_lampiran_uu23.json`

---

## 1. Arsitektur & Single Source of Truth

Pipeline data lampiran matriks pembagian urusan konkuren UU 23/2014 beroperasi dengan prinsip **Satu Arah (One-Way Parity)**:

```
[storage/reports/matriks_komparasi_lampiran_uu23.json] (Kanonik, Read-Only)
                     │
                     ▼
  [scripts/sync_uu23_relational_baseline.py] (Loader Idempoten)
                     │
                     ▼
[PostgreSQL 16: uu23_lampiran_kewenangan & _butir] (Database Produksi)
                     │
                     ▼
   [tests/uu23_relational_parity_test.py] (Gate Test Paritas)
```

### Aturan Ketat Integritas (Guardrails):
1. **JSON adalah Master Kanonik**: File `storage/reports/matriks_komparasi_lampiran_uu23.json` (SHA256: `3276e03c96594e39d0cdbd22e2176af0d656c46d75de6a12abd058222272d1fe`) berstatus *read-only*. Database dilarang menimpa file ini.
2. **Dilarang TRUNCATE**: Skrip lama `load_uu23_to_postgres.py` dilarang digunakan karena melakukan `TRUNCATE` dan merujuk file JSON berbeda.
3. **Pemberian Token Eksplisit**: Mutasi database hanya dapat dijalankan dengan perintah `--apply` yang menyertakan token otorisasi Owner (`--token "SETUJU TASK-233 <token>"`).
4. **Snapshot Otomatis**: Setiap operasi apply secara otomatis mengambil snapshot baris terdampak ke `storage/backups/task-233-relational-<timestamp>/` lengkap dengan SHA256 manifest.

---

## 2. Struktur Tabel Relasional

- **`uu23_lampiran_bidang`**: 32 baris (Kode A s.d. FF)
- **`uu23_lampiran_sub_urusan`**: 164 baris
- **`uu23_lampiran_kewenangan`**: 492 baris (164 sub-urusan × 3 tingkat kewenangan)
- **`uu23_lampiran_kewenangan_butir`**: 579 baris (baseline verbatim utuh pasca TASK-233)

---

## 3. Tooling & Perintah Operasional

```bash
# 1. Jalankan simulasi perubahan tanpa mengubah DB (aman)
.venv/bin/python scripts/sync_uu23_relational_baseline.py --dry-run

# 2. Ambil snapshot backup mandiri
.venv/bin/python scripts/sync_uu23_relational_baseline.py --backup

# 3. Verifikasi idempotensi database (memastikan 0 pending drift)
.venv/bin/python scripts/sync_uu23_relational_baseline.py --check-idempotence

# 4. Terapkan sinkronisasi (memerlukan token owner)
.venv/bin/python scripts/sync_uu23_relational_baseline.py --apply --token "SETUJU TASK-233 <token>"

# 5. Jalankan unit test gerbang paritas repo
make test-uu23-parity
# atau gerbang lokal lengkap:
make gate
```

---

## 4. Riwayat Rekonstruksi 9 Atom (TASK-233)

Pasca rekonstruksi hulu pada TASK-230 (Kehutanan BB) dan TASK-231 (Perindustrian EE), 9 atom relasional disinkronkan:
1. `BB/sub_2/pemerintah_pusat` (ID 430): +1 butir (butir g / KHDTK) -> 7 butir.
2. `BB/sub_2/daerah_provinsi` (ID 431): +5 butir (butir d–h) & update teks butir c -> 8 butir.
3. `EE/sub_1/pemerintah_pusat` (ID 475): Teks umum dikosongkan, +1 butir a -> 1 butir.
4. `EE/sub_1/daerah_provinsi` (ID 476): +1 butir a -> 1 butir.
5. `EE/sub_1/daerah_kabupaten_kota` (ID 477): +1 butir a -> 1 butir.
6. `EE/sub_2/pemerintah_pusat` (ID 478): +2 butir (c, d) & update teks butir b -> 4 butir.
7. `EE/sub_3/pemerintah_pusat` (ID 481): Teks umum dikosongkan, +1 butir a -> 1 butir.
8. `EE/sub_3/daerah_provinsi` (ID 482): +1 butir a -> 1 butir.
9. `EE/sub_3/daerah_kabupaten_kota` (ID 483): +1 butir a -> 1 butir.

---

## 5. Residual Pra-Eksisting (Di Luar Scope TASK-233)

Loader hanya menargetkan 9 atom di atas. Audit independen 2026-10-20 menemukan 8 atom lain
yang masih berbeda dari JSON dan **tidak** diubah:

| Atom | ID | Sifat | Status |
| :--- | ---: | :--- | :--- |
| D/3/pemerintah_pusat | 70 | JSON placeholder `---` vs DB kosong | Menunggu keputusan representasi |
| D/3/daerah_provinsi | 71 | JSON placeholder `---` vs DB kosong | Menunggu keputusan representasi |
| D/4/pemerintah_pusat | 73 | DB menumpuk 3 kolom di `teks_umum`; JSON memisah | Perlu re-mapping data |
| D/4/daerah_provinsi | 74 | Teks ada di JSON, kosong di DB | Perlu re-mapping data |
| D/4/daerah_kabupaten_kota | 75 | Teks ada di JSON, kosong di DB | Perlu re-mapping data |
| O/1/daerah_kabupaten_kota | 243 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |
| Y/2/daerah_kabupaten_kota | 378 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |
| FF/3/daerah_kabupaten_kota | 492 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |

Test `tests/uu23_relational_parity_test.py` memeriksa seluruh 492 atom dan hanya mengizinkan
5 residual representasi D/3–D/4; drift baru di luar daftar tersebut akan menggagalkan gate
`make test-uu23-parity`.

Audit forensik atom juga mencatat **10 mismatch presence** akibat flag `kosong` basi
(DB berisi teks/butir tetapi `kosong=true`): 2 overlap dengan D/4 dan 8 atom tambahan
(L/Pencatatan Sipil, BB/Perencanaan Hutan, BB/Pendidikan…, Y/Pengolahan, U/Akreditasi,
R/Kerja Sama, L/Pendaftaran Penduduk, Y/Pengembangan SDM). Total atom residual unik: **16**.
Normalisasi flag ini belum dilakukan dan perlu keputusan owner. Tindak lanjut: **TASK-235**
(`tasks/04_backlog/TASK-235-normalisasi-residual-baseline-relasional-uu23.md`) menargetkan
16 atom residual, paritas 492/492, dan flag `kosong` konsisten 492/492.
