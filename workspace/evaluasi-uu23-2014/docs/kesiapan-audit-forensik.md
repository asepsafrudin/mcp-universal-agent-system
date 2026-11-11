# Kesiapan Audit Forensik — Evaluasi UU 23/2014

**Versi:** 1.0 (2026-10-22)
**Terkait:** TASK-268 · [spesifikasi-sistem.md](spesifikasi-sistem.md) · [alur-kerja.md](alur-kerja.md)

---

## 1. Prinsip

Sistem ini dirancang agar setiap angka yang tampil dapat **diturunkan ulang** dan
setiap perubahan dapat **dibatalkan**. Tiga sifat yang dijaga:

| Sifat | Cara dipenuhi |
|---|---|
| **Ketertelusuran** | setiap artefak punya sumber tertulis dan hash |
| **Reproduksibilitas** | seluruh turunan dihasilkan skrip, bukan suntingan tangan |
| **Keterbalikan** | setiap koreksi menyimpan backup sebelum menulis |

## 2. Lineage artefak

| Artefak | Asal | Bukti integritas | Penghasil |
|---|---|---|---|
| `inputs/SOURCES.json` | `storage/processed/…`, `config/schemas/…` | `sha256` per entri (76 entri) | `scripts/stage_inputs.py` |
| `inputs/master/sarmak_master_atomik.jsonl` | batch squad | hash master kanonik | `stage_inputs.py` |
| `inputs/schema/sarmak_atomik.schema.json` | `config/schemas/` | `sha256` di SOURCES | `stage_inputs.py` |
| `manifests/dokumen_sumber.json` | master | `sha256_bersih` per 44 dokumen | `scripts/build_doc_manifest.py` |
| `storage/reports/dashboard_status.json` | manifest + master | `master_sha256` | `scripts/build_dashboard_status.py` |
| `storage/attestations/*.jsonl` | keputusan verifikator | `sha256_master` + `sha256_sumber` | HITL |
| `storage/reports/strict-presentasi.jsonl` | master | — | `scripts/build_strict_final.py` |
| Payload `/` | master + baseline + naskah | `master_sha256` di footer | `serve/peta_data.py` |

**Hash master kanonik (per 2026-10-22):** `942b577476806b014865bf33…`
(sha256 `inputs/master/sarmak_master_atomik.json`). Nilai ini sama pada
dashboard, atestasi, dan footer halaman publik — diseragamkan pada sesi ini
sebelumnya sempat berbeda antara `.json` dan `.jsonl`.

## 3. Jejak perubahan

- **26 skrip koreksi** `scripts/apply_*.py`, masing-masing berdokumentasi
  (masalah → perubahan → dampak angka), mendukung `--dry-run`, dan idempoten.
- **238 direktori backup** di `/home/aseps/MCP/storage/backups/`, satu direktori
  per eksekusi koreksi, berisi batch + master json + jsonl (+ strict bila perlu).
- **20 skrip turunan** `build_*` dan **5 skrip audit** `audit_*`.

### Catatan perubahan sesi 2026-10-22

| Skrip | Perubahan | Dampak |
|---|---|---|
| `apply_reklasifikasi_daerah_06_081.py` | Batang Tubuh → Lampiran Pangan | 443→403 BT, 273→313 Lampiran |
| `apply_pecah_kl_13_005.py` | 1 → 3 record (+ Persandian, + Penanaman Modal) | 791→793 record |
| `apply_gabung_kl_13_006_007.py` | 2 record lanjutan → `DIGABUNG` | aktif −2 |
| `apply_digabung_ke_kl13.py` | lengkapi `digabung_ke` | lint 10→6 error |
| `apply_pecah_kl_17_002.py` | 1 → 22 record per urusan | 793→814 record |
| `apply_bersihkan_artefak_lintas.py` | 6 artefak → `FRAGMEN`; 4 record lintas berlabel | aktif −6 |
| `apply_fragmen_placeholder_kalbar.py` | 24 penanda per-BAB → `FRAGMEN` | aktif −24 |
| `rebase_attestations.py` (3×) | rebase hash master | atestasi tetap sah |

Hasil akhir: **814 record · 769 aktif · 39 fragmen · 6 digabung · lint 814/814 LOLOS**.

## 4. Atestasi HITL

- 1 dokumen teratestasi (`SARM_DAERAH_07_Kaltara`), **5 baris**, seluruhnya `SETUJU`.
- Validasi: `review/validate_attestations.py` → **5 sah · 0 bermasalah · GATE LULUS**.
- Aturan: atestasi mengikat `sha256_master` (versi dataset saat direview) dan
  `sha256_sumber` (berkas bersih). Bila master berubah karena dokumen lain,
  atestasi menjadi *stale* walau nilainya tidak berubah.
- Prosedur rebase menolak bila ada field teratestasi yang berubah — jadi rebase
  tidak dapat dipakai untuk "menghijaukan" perubahan substansi.

## 5. Rollback berjenjang

| Tingkat | Kapan | Perintah |
|---|---|---|
| **L1 — berkas** | koreksi salah tulis | salin balik dari `storage/backups/<nama>-<ts>/` |
| **L2 — dataset** | master/batch perlu kembali | `cp` backup → `python3 scripts/stage_inputs.py --force` |
| **L3 — turunan** | angka tidak konsisten | `build_doc_manifest.py` → `build_dashboard_status.py` → `build_landing_enduser.py` |
| **L4 — layanan** | kode bermasalah | hentikan proses; pulihkan `serve/serve_reports.py` dari backup |

Rollback harus diakhiri dengan lint + validasi atestasi, bukan hanya
mengembalikan berkas.

## 6. Temuan terbuka (jujur)

Ini yang **belum** siap bila audit eksternal penuh dilakukan hari ini:

| # | Temuan | Dampak | Tindak lanjut |
|---|---|---|---|
| A | **21 record aktif** (hasil pemecahan `KL-17-002`) belum ada di `strict-presentasi.jsonl` (780 dari 814) | matriks presentasi tidak memuat 21 usulan aktif | TASK-271 |
| B | Kode dan dataset **tidak terversikan git** (`workspace/` & `storage/` di-ignore) | tidak ada riwayat commit untuk kode; rollback bergantung berkas | keputusan pemilik |
| C | Tidak ada **append-only log** perubahan; jejak = skrip + backup + output konsol | urutan perubahan harus direkonstruksi | TASK-268 lanjutan |
| D | **PII** pada HTML yang akan tayang belum diaudit menyeluruh | risiko eksposur saat publikasi | TASK-264 |
| E | 238 direktori backup tanpa kebijakan retensi | pertumbuhan penyimpanan | perlu kebijakan |

## 7. Checklist auditor

```bash
cd /home/aseps/MCP/workspace/evaluasi-uu23-2014

# 1. Integritas snapshot
python3 -c "import json;d=json.load(open('inputs/SOURCES.json'));print(len(d['entries']),d['stats'])"

# 2. Gerbang skema
python3 tools/upstream/lint_sarmak_atomik.py \
  /home/aseps/MCP/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl

# 3. Gerbang atestasi
python3 review/validate_attestations.py storage/attestations/*.jsonl

# 4. Hash master kanonik
sha256sum inputs/master/sarmak_master_atomik.json
python3 -c "import json;print(json.load(open('storage/reports/dashboard_status.json'))['master_sha256'])"

# 5. Konsistensi angka
python3 -c "
import json;d=json.load(open('storage/reports/dashboard_status.json'))
s=d['summary'];print({k:s[k] for k in ('dokumen','record','record_aktif','fragmen','digabung')})"

# 6. Jejak koreksi
ls /home/aseps/MCP/storage/backups | wc -l
ls scripts/apply_*.py | wc -l
```

Kriteria lulus: langkah 2 `LOLOS`, langkah 3 `GATE LULUS`, langkah 4 dua nilai
identik, dan langkah 5 konsisten dengan halaman `/internal`.

## 8. Pernyataan kesiapan

| Tingkat audit | Status |
|---|---|
| Audit internal (penyusun/verifikator) | **siap** — seluruh artefak dapat ditelusuri |
| Audit teknis terbatas (lineage & rollback) | **siap dengan catatan** — temuan B & C |
| Audit eksternal penuh (forensik formal) | **belum** — temuan A, B, C, D harus ditutup |

Dokumen ini sengaja mencantumkan kekurangan agar penilaian dilakukan atas
keadaan sebenarnya, bukan atas klaim.
