# Alur Kerja — Evaluasi UU 23/2014

**Versi:** 1.0 (2026-10-22)
**Terkait:** TASK-268 · [spesifikasi-sistem.md](spesifikasi-sistem.md) · [kesiapan-audit-forensik.md](kesiapan-audit-forensik.md)

---

## 1. Gambaran alur

```
bahan mentah  →  atomisasi  →  master  →  gerbang mutu  →  turunan  →  kanal baca
(storage/)      (batch)      (jsonl)     (lint, atestasi)  (HTML, dashboard)  (HTTP)
```

Setiap panah adalah perpindahan yang **tercatat**: berkas sumber ber-hash,
master ber-hash, dan setiap koreksi punya skrip + backup.

## 2. Tahap 1 — Pembekuan bahan

```bash
cd /home/aseps/MCP/workspace/evaluasi-uu23-2014
python3 scripts/stage_inputs.py --force
```

- Menyalin sumber kanonik dari `storage/processed/…` dan `config/schemas/…` ke
  `inputs/` (71 berkas COPY, 3 REF per 2026-10-22).
- Menulis `inputs/SOURCES.json`: 76 entri berisi `source`, `dest`, `sha256`,
  `status`, `bytes` — inilah bukti integritas tingkat berkas.
- `inputs/` bersifat **snapshot beku**: jangan disunting tangan.

## 3. Tahap 2 — Atomisasi dan master

Bahan dipecah menjadi butir usulan (satu baris = satu butir) ke dalam batch per
squad, lalu direkonsiliasi menjadi master:

- `storage/processed/saran_masukan_atomik/json/batch_*.jsonl` (8 berkas)
- `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl` (814 baris)

Master diturunkan dari batch. **Koreksi selalu dilakukan pada batch dan master
sekaligus lewat skrip**, bukan dengan menyunting master langsung.

## 4. Tahap 3 — Gerbang mutu

```bash
# skema kanonik (27 field, aturan enum/pattern/anyOf + relasi status)
python3 tools/upstream/lint_sarmak_atomik.py \
  /home/aseps/MCP/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl

# atestasi HITL
python3 review/validate_attestations.py storage/attestations/*.jsonl
```

Hasil yang diharapkan (2026-10-22):
`✅ Seluruh 814 record LOLOS validasi skema kanonik` dan
`5 sah · 0 bermasalah · GATE LULUS`.

Lint menegakkan antara lain: `status_record=DIGABUNG` wajib punya `digabung_ke`
menunjuk record aktif; `status_record=FRAGMEN` wajib punya `fragmen_dari`; dan
setiap record wajib punya minimal satu field substansi terisi.

## 5. Tahap 4 — Turunan

```bash
python3 scripts/build_doc_manifest.py      # manifests/dokumen_sumber.json
python3 scripts/build_dashboard_status.py  # storage/reports/dashboard_status.json
python3 scripts/build_landing_enduser.py   # pratinjau statis design/landing-enduser.html
```

- `build_doc_manifest.py` — 44 dokumen; menyimpan `sha256_bersih` per dokumen
  dan ringkasan per artefak komparasi.
- `build_dashboard_status.py` — ringkasan untuk `/internal`: jumlah, sebaran
  target/kategori/status, artefak, HITL, mutu (lint), dan `master_sha256`.
- `build_landing_enduser.py` — menyuntik payload ke berkas untuk pratinjau
  `file://`. Pada layanan, payload **dihitung saat request** oleh
  `serve/peta_data.py`, jadi hasil build ini bukan yang tayang.

## 6. Tahap 5 — Penyajian

```bash
python3 -m uvicorn serve.serve_reports:app --host 0.0.0.0 --port 8085
```

- `/` menyuntik payload live ke templat `design/landing-enduser.html`.
- `/api/usulan` & `/api/usulan/{id}` membaca indeks objek dari master.
- Tiga seksi statis di-mount dari `storage/reports/*_html_publik`.

## 7. Peran manusia (HITL)

| Peran | Tugas | Artefak |
|---|---|---|
| Penyusun | memeriksa butir, menetapkan lokus (pasal/BAB/bidang) | skrip `apply_*` |
| Verifikator | mengatestasi field wajib per dokumen | `storage/attestations/*.jsonl` |
| Auditor | memeriksa lineage dan riwayat koreksi | manifest, backup, skrip |

Atestasi menyimpan `sha256_master` dan `sha256_sumber`. Bila master berubah
karena dokumen **lain**, atestasi menjadi *stale* meski nilai field yang
diverifikasi tidak berubah. Jalan keluarnya `scripts/rebase_attestations.py`
yang menolak rebase bila ada field teratestasi yang berubah.

## 8. Alur koreksi data (pola baku)

Setiap koreksi mengikuti sembilan langkah yang sama:

1. Tulis `scripts/apply_<tujuan>.py`; docstring memuat masalah, perubahan, dan
   dampak angka.
2. Jalankan `--dry-run`; periksa daftar record yang akan tersentuh.
3. Backup otomatis ke `storage/backups/<nama>-<timestamp>/` (batch + master
   json + jsonl, dan strict-presentasi bila relevan).
4. Tambal **batch dan master sekaligus**.
5. Pastikan idempoten: menjalankan ulang menghasilkan `SKIP`.
6. Jalankan lint; jumlah error tidak boleh bertambah.
7. Bila hash master berubah: `python3 scripts/rebase_attestations.py
   --backup-master <master-sebelum> --apply`, lalu validasi atestasi.
8. `stage_inputs.py --force` → `build_doc_manifest.py` →
   `build_dashboard_status.py`.
9. Catat dampak angka sebelum→sesudah di laporan.

**Contoh nyata (sesi 2026-10-22):**

| Skrip | Perubahan | Dampak |
|---|---|---|
| `apply_reklasifikasi_daerah_06_081.py` | `DAERAH-06-081` Batang Tubuh → Lampiran Pangan | −1 BT, +1 Lampiran |
| `apply_pecah_kl_13_005.py` | pecah 1 → 3 record (Kominfo, Persandian, Penanaman Modal) | +2 record |
| `apply_gabung_kl_13_006_007.py` | gabungkan 2 lanjutan ke record induk | +2 DIGABUNG |
| `apply_digabung_ke_kl13.py` | lengkapi `digabung_ke` (konformansi skema) | 10 → 6 error |
| `apply_pecah_kl_17_002.py` | pecah 1 → 22 record per urusan | +21 record |
| `apply_bersihkan_artefak_lintas.py` | 6 artefak struktur → FRAGMEN; 4 record lintas diberi keterangan | aktif −6 |
| `apply_fragmen_placeholder_kalbar.py` | 24 penanda per-BAB → FRAGMEN | aktif −24 |

## 9. Alur perubahan tampilan

1. Sunting `design/landing-enduser.html` atau `serve/peta_data.py`.
2. Uji lokal: buka `file://` (agregat dari payload tersemat) dan
   `http://localhost:8085` (payload live).
3. Untuk perubahan data teks, ubah pembersih di `peta_data.py` agar berlaku
   seragam untuk daftar, detail, dan kartu.
4. Verifikasi: tanpa overflow pada 1600/1280/390, 0 kegagalan kontras,
   0 error konsol.

## 10. Definisi selesai per tahap

| Tahap | Selesai bila |
|---|---|
| Pembekuan | `SOURCES.json` terbarui, `stats.ABSEN = 0` |
| Gerbang | lint `LOLOS` dan atestasi `GATE LULUS` |
| Turunan | manifest & dashboard bergenerated_at baru, angka konsisten |
| Penyajian | rute publik 200, rute terlarang 404, payload live terbukti |
| Koreksi | idempoten, lint tidak memburuk, backup tersedia, dampak angka dicatat |
