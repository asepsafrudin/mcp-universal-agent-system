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
1. **JSON adalah Master Kanonik**: File `storage/reports/matriks_komparasi_lampiran_uu23.json` (SHA256 pasca-TASK-235: `85ca0e867fe1a63146f3966520bbf65e9433fe299ae377df432639c33f2cf703`) berstatus *read-only*. Database dilarang menimpa file ini.
2. **Dilarang TRUNCATE**: Skrip lama `load_uu23_to_postgres.py` dilarang digunakan karena melakukan `TRUNCATE` dan merujuk file JSON berbeda.
3. **Pemberian Token Eksplisit**: Mutasi database hanya dapat dijalankan dengan perintah `--apply` yang menyertakan token otorisasi Owner (`--token "SETUJU TASK-<id> <token>"`).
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

## 5. Status Residual Pasca-TASK-235

TASK-235 menyelesaikan 16 atom residual:
- D/3 pusat & provinsi: JSON `'---'` → `''` (2 patch).
- D/4 pusat/provinsi/kab/kota: teks dipisah/diisi (3 update DB).
- 8 flag `kosong=True` basi → `False`.
- O/1, Y/2, FF/3: NO_OP (multiset butir identik).

Hasil verifikasi:
- Paritas **konten** 492/492 atom (teks_umum + multiset butir), 0 diff.
- Audit presence mismatch **0**.
- Count tetap 32/164/492/579; butir **0 berubah**.
- **162 flag `kosong=False` dengan teks/butir kosong tetap dipertahankan** sesuai scope A
  (bukan bagian residual 16 atom). Karena itu, “492/492” hanya berlaku untuk konten,
  bukan konsistensi formula `kosong`.

Test `tests/uu23_relational_parity_test.py` kini menjalankan **6 test**: paritas konten 492 atom,
guard flag `kosong` 16 atom inventory TASK-235, dan idempotensi loader.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
