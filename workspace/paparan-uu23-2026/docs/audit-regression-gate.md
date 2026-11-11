# Gate Regresi Audit Visual 199 Halaman

**Task:** TASK-291 (F0 epic TASK-290)  
**Status:** aktif  
**Sumber keputusan:** TASK-288 (`storage/reports/manual-visual-audit.{md,json}`)

---

## 1. Tujuan

Gate ini menjaga agar peningkatan mesin ekstraksi **tidak menambah false positive** pada 199 halaman yang sudah diaudit manusia, dan **tidak mempromosikan waiver secara senyap**. Tanpa gate, klaim perbaikan hanya bersifat naratif.

Prinsip: **ukur dulu, ubah kemudian.** Baseline dibekukan sebelum TASK-292–295 dijalankan.

---

## 2. Artefak

| Berkas | Isi |
| :--- | :--- |
| `storage/reports/audit-golden.json` | Korpus 199 halaman: disposisi primer/sekunder, flag, temuan, `expected`, `content_sha256` |
| `storage/reports/audit-baseline.json` | Snapshot metrik + sha256 sumber + kebijakan (`allowlist`, `declared_changes`), `snapshot_sha256` |
| `storage/reports/audit-regression.json` | Hasil gate terakhir (temuan + metrik saat ini) |
| `storage/reports/audit-regression.md` | Ringkasan manusia |
| `tests/fixtures/audit-golden/minimal/manual-visual-audit.json` | Fixture 3 halaman untuk uji hermetic |

Metrik yang dibekukan:
- `manual_audit`: jumlah halaman per disposisi + `action_pages`.
- `triage`: item per kode/subkode, per dokumen, dan **per halaman**.
- `pointers`: jumlah status L4 per halaman.
- `numeric_gate`: temuan per dokumen dan per halaman.
- `fidelity`: `chars`, `ratio`, `covered`, `counted` per dokumen.

---

## 3. Perintah

```bash
V=/home/aseps/MCP/.venv/bin/python
cd workspace/paparan-uu23-2026

# Sekali saja: bekukan golden + baseline
$V scripts/audit_regression.py snapshot

# Setiap kali mesin berubah
$V scripts/audit_regression.py check
$V scripts/audit_regression.py diff --json
```

`snapshot` menolak menimpa baseline yang ada. Gunakan `--force` **hanya** setelah perubahan baseline disetujui eksplisit.

---

## 4. Kode Keluar

| Exit | Arti | Tindakan |
| :---: | :--- | :--- |
| `0` | Tidak ada regresi | Lanjut |
| `2` | Regresi terdeteksi | Perbaiki atau tambahkan `allowlist` berbukti |
| `3` | Artefak sumber berubah tanpa deklarasi (`METRIC_DRIFT`) | Deklarasikan di `policy.declared_changes` atau jelaskan di laporan task |
| `4` | Baseline tidak ada/korup | Jalankan `snapshot` |

---

## 5. Kode Regresi

| Kode | Arti | Ambang |
| :--- | :--- | :--- |
| `NEW_DEFECT_ON_INTENDED` | Halaman `VERIFIED_INTENDED` mendapat kode temuan baru | Setiap kode baru per halaman |
| `WAIVER_SILENTLY_PROMOTED` | Halaman `WAIVER_JUSTIFIED` kehilangan seluruh temuan tanpa bukti baru | Baseline >0 → sekarang 0 |
| `COVERAGE_INFLATION` | Rasio cakupan naik tanpa tambahan teks digital | `Δratio > 0.001` dan `Δchars <= 0` |
| `ACTION_BACKSLIDE` | Jumlah halaman `ACTION_*` bertambah | Setiap kenaikan |
| `METRIC_DRIFT` | sha256 artefak sumber berubah | Setiap perubahan tak terdeklarasi |

`allowlist` menerima pola `doc:page:code`, `doc:page`, `doc`, atau `code`. Setiap entri **wajib** punya alasan tertulis di laporan task; allowlist bukan tempat menyembunyikan regresi.

---

## 6. Determinisme

- `audit-golden.json` menyimpan `generated_at`, tetapi `content_sha256` hanya dihitung dari isi halaman.
- `audit-baseline.json` menyimpan `snapshot_sha256` dari `golden_content_sha256 + source_hashes + metrics + policy`, **tanpa** timestamp.
- Dua `snapshot` berturut-turut menghasilkan `snapshot_sha256` identik (diuji di `tests/test_audit_regression.py`).
- `audit_golden` pada `source_hashes` memakai hash konten, bukan hash byte berkas, sehingga timestamp tidak memicu drift palsu.

---

## 7. Alur Kerja yang Disarankan

```text
1. snapshot                      # sebelum perubahan mesin
2. ubah kode + uji unit
3. check                         # harus exit 0
4. jika exit 3: deklarasikan perubahan artefak sumber
5. jika exit 2: perbaiki ATAU tambahkan allowlist + alasan
6. lampirkan audit-regression.md di laporan task
```

Gate ini **tidak** menggantikan review manusia. Ia hanya mencegah regresi yang sudah pernah dinilai manusia.

---

## 8. Batasan

- Tidak mengubah L0–L4 dan tidak memperbaiki temuan.
- Tidak memanggil model, OCR, atau jaringan.
- Tidak menilai kebenaran substansi hukum; itu tugas registry dan verifier L3.
