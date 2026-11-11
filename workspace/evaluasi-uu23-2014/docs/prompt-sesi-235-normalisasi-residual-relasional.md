# Prompt Sesi 235 — Normalisasi 16 Residual Baseline Relasional UU 23/2014

**Task:** [TASK-235](../../../tasks/04_backlog/TASK-235-normalisasi-residual-baseline-relasional-uu23.md)
**Status:** BACKLOG
**Dibuat:** 2026-10-20
**Sifat:** read-only sampai Gate 0 dijawab; mutasi DB/JSON hanya setelah token owner.

---

## 1. Ringkasan

TASK-233 menutup 9 atom target, tetapi audit independen menemukan **16 atom residual unik**:
10 flag `kosong` tidak konsisten, 5 konten/representasi (D/3–D/4), dan 3 order-only. Task ini
menormalkan semuanya sehingga paritas 492 atom menjadi **492/492** tanpa whitelist, flag `kosong`
konsisten 100%, dan audit presence mismatch menjadi **0**.

## 2. Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-235 (Normalisasi 16 Residual Baseline Relasional).

## BACA DULU (urutan wajib, jangan mulai sebelum selesai)
1. workspace/evaluasi-uu23-2014/docs/prompt-sesi-235-normalisasi-residual-relasional.md
2. tasks/04_backlog/TASK-235-normalisasi-residual-baseline-relasional-uu23.md
3. tasks/05_status_reports/TASK-235-status.md
4. storage/reports/task-235_inventory.json
5. storage/reports/task-235_inventory.md
6. storage/reports/matriks_komparasi_lampiran_uu23.json (READ-ONLY kecuali D1=A; sha256 3276e03c96594e39d0cdbd22e2176af0d656c46d75de6a12abd058222272d1fe)
7. scripts/sync_uu23_relational_baseline.py (loader TASK-233; jangan diubah tanpa alasan kuat)
8. tests/uu23_relational_parity_test.py (perhatikan SECONDARY_RESIDUALS yang harus dihapus di Fase 3)
9. storage/reports/audit_konformansi_atom_lampiran_uu23.json (pg_crosscheck.mismatch_examples = 10)
10. docs/06-database/pipeline_uu23_relational_baseline.md
11. tasks/02_completed/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md
12. tasks/05_status_reports/TASK-233-status.md

## KONDISI AWAL TERVERIFIKASI (2026-10-20)
- Count DB: 32 bidang / 164 sub-urusan / 492 kewenangan / 579 butir.
- Audit presence mismatch: 10 atom. Paritas penuh: 484/492 (8 konten/urutan).
- 16 atom residual unik:
  A) 8 flag kosong=True basi (DB berisi butir):
     - BB/sub_1/pemerintah_pusat (ID 427, 5 butir)
     - BB/sub_4/daerah_provinsi (ID 437, 2 butir)
     - L/sub_1/pemerintah_pusat (ID 211, 4 butir)
     - L/sub_2/pemerintah_pusat (ID 214, 2 butir)
     - R/sub_2/pemerintah_pusat (ID 289, 3 butir)
     - U/sub_2/pemerintah_pusat (ID 322, 1 butir)
     - Y/sub_5/pemerintah_pusat (ID 385, 3 butir)
     - Y/sub_7/pemerintah_pusat (ID 391, 3 butir)
  B) 2 teks D/4 hilang:
     - D/sub_4/daerah_provinsi (ID 74): JSON "Penyelenggaraan PSU permukiman."; DB ""; kosong=False
     - D/sub_4/daerah_kabupaten_kota (ID 75): JSON "Penyelenggaraan PSU perumahan."; DB ""; kosong=False
  C) 1 D/4 pusat tertumpuk (ID 73): DB teks_umum =
     "Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman. Penyelenggaraan PSU permukiman. Penyelenggaraan PSU perumahan."
     Target: pusat = kalimat 1; provinsi = kalimat 2; kab/kota = kalimat 3.
  D) 2 placeholder D/3 (JSON "---", DB ""):
     - D/sub_3/pemerintah_pusat (ID 70)
     - D/sub_3/daerah_provinsi (ID 71)
  E) 3 order-only NO_OP (multiset butir sama, urutan beda):
     - O/sub_1/daerah_kabupaten_kota (ID 243, 10 butir)
     - Y/sub_2/daerah_kabupaten_kota (ID 378, 6 butir)
     - FF/sub_3/daerah_kabupaten_kota (ID 492, 9 butir)
- 9 atom TASK-233 sudah benar; JANGAN diubah.
- Gate saat ini hijau; test paritas masih memakai whitelist SECONDARY_RESIDUALS (D/3–D/4).

## GATE 0 — minta keputusan owner (jangan menebak)
D1. Placeholder D/3: A) normalisasi JSON "---" -> "" (placeholder = kosong; REKOMENDASI);
    B) salin "---" ke DB; C) biarkan dan whitelist di test.
D2. D/4 pusat: A) pisahkan DB per tingkat sesuai JSON (REKOMENDASI); B) kolaps JSON ke DB.
D3. Flag kosong: A) hitung ulang formula untuk 492 atom, tulis hanya 10 mismatch (REKOMENDASI);
    B) perbaiki hanya 8 flag True.
D4. Order-only O/Y/FF: A) NO_OP tanpa mutasi (REKOMENDASI); B) paksa urutan DB mengikuti JSON.
D5. Token: SETUJU TASK-235 <token>; catat token + sha256 di apply manifest, status, dan laporan.
Jika token belum ada: BERHENTI setelah Fase 0. Jangan menulis DB/JSON.

## FASE & GATE
- Fase 0: read-only. Reproduksi 16 atom dari inventory; cocokkan ID/kategori/nilai; susun manifest
  per-record (`atom`, `field`, `lama -> baru`, `alasan`, `disposisi`); tetapkan formula
  kosong = (teks_umum kosong AND n_butir == 0). Gate 0: 16/16 berdisposisi; D1–D5 + token; nol mutasi.
- Fase 1: buat scripts/sync_uu23_residual_baseline.py (dry-run default, --backup, --apply).
  Dry-run harus menunjukkan 10 flag + 5 konten/representasi + 3 NO_OP, 0 atom lain.
  Backup JSON (bila D1=A) + baris kewenangan/butir terdampak + manifest sha256.
  Uji jalur negatif: atom tidak ketemu, ID ganda, target di luar 16, nilai tak terduga -> gagal sebelum tulis.
  Gate 1: diff terbatas 16 atom; 0 tulis; backup terbaca.
- Fase 2: --apply setelah token. Verifikasi 10/10 flag konsisten; D/4 terpisah; D/3 sesuai D1;
  3 NO_OP tidak berubah; count 32/164/492/579 tetap; 0 butir berubah; 0 atom lain berubah
  (hash before/after); dry-run ulang 0 pending; audit presence mismatch 0.
  Gate 2: 16/16 sesuai disposisi; paritas 492/492; idempoten; audit presence 0.
- Fase 3: hapus SECONDARY_RESIDUALS; paritas 492 atom harus 0 diff (order-insensitive);
  tambah test konsistensi kosong 492 atom; perbarui dokumentasi pipeline + status + gate repo.
  Gate 3: test menggigit saat drift/flag disimpangkan; make gate hijau; dokumentasi tertaut.

## BATASAN KERAS
- Jangan mengubah 9 atom TASK-233; target hanya 16 atom residual.
- Jangan mengubah butir; fokus teks_umum, flag kosong, dan pemisahan D/4.
- JSON kanonik hanya boleh diubah bila D1=A; backup + diff + persetujuan.
- Jangan menjalankan ulang loader TASK-233 untuk seluruh 492 atom.
- Jangan memakai TRUNCATE atau load_uu23_to_postgres.py.
- Backup + manifest sha256 + dry-run default + --apply + token owner sebelum mutasi.
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- Jangan mengklaim "0 mismatch" tanpa menjalankan audit dan test yang relevan.

## PERINTAH TERSEDIA
cd /home/aseps/MCP
.venv/bin/python scripts/sync_uu23_residual_baseline.py --dry-run        # setelah Fase 1
.venv/bin/python scripts/sync_uu23_residual_baseline.py --backup
.venv/bin/python scripts/sync_uu23_residual_baseline.py --apply --token "SETUJU TASK-235 <token>"
.venv/bin/python scripts/sync_uu23_residual_baseline.py --check-idempotence
.venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 3
.venv/bin/python scripts/audit_uu23_lampiran.py
.venv/bin/python -m pytest tests/uu23_relational_parity_test.py -q
make tasks-check && make lint
make gate

## ARTEFAK
- storage/reports/task-235_manifest.json
- storage/reports/task-235_dryrun.json
- storage/reports/task-235_apply_manifest.json
- storage/reports/task-235_idempotence.json
- storage/reports/task-235_report.md
- storage/backups/task-235-residual-<timestamp>/
- workspace/evaluasi-uu23-2014/docs/sesi-235-hasil.md

## DEFINISI SELESAI
- 16/16 atom berdisposisi: 8 flag True->False, 2 teks D/4 diisi, 1 D/4 dipisah, 2 D/3 sesuai D1, 3 NO_OP.
- kosong konsisten 492/492 atom.
- Paritas isi 492/492 atom (order-insensitive), tanpa whitelist.
- Audit presence mismatch 0 (dari 10).
- Count 32/164/492/579 tetap; 0 butir berubah; 0 atom lain berubah.
- Dry-run kedua 0 perubahan; backup + token sha256 tercatat.
- make test-uu23-parity dan make gate hijau; laporan + status diperbarui.

## MULAI DENGAN
Fase 0 read-only: reproduksi 16 atom dari storage/reports/task-235_inventory.json, cocokkan ID
dan nilai JSON/DB, lalu tulis storage/reports/task-235_manifest.json beserta ringkasan.
Setelah itu BERHENTI di Gate 0 dan ajukan D1–D5 beserta token.
```

---

## 3. Catatan penggunaan

- Paste blok di atas ke sesi baru; jangan mencampur dengan TASK-233/234.
- Fase 0 read-only; jangan meminta `--apply` sebelum token.
- Rekomendasi default: D1=A, D2=A, D3=A, D4=A.
- Jika owner memilih D1=B/C atau D4=B, catat konsekuensinya di manifest dan status report.
