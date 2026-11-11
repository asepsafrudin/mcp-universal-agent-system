# Prompt Sesi TASK-225 — Audit HTML Arsip Matriks, Klaster 2 Huruf G (Tenaga Kerja)

**Dibuat:** 2026-10-19
**Menggantikan:** tidak ada (tindak lanjut TASK-224).
**Konteks:** Master 787 record dan Markdown matriks sudah diperbarui sampai TASK-224.
HTML arsip `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`
masih merupakan ekspor lama (2026-10-18 16:41) sehingga menampilkan warning sub-urusan
yang sudah tidak berlaku.

---

## 1. Temuan pra-audit (read-only)

| Artefak | SHA256 | Keterangan |
| :--- | :--- | :--- |
| Master `sarmak_master_atomik.json` | `9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8` | 787 record, pasca-TASK-224 |
| Markdown matriks | `feaddcae116729bcd8ac5bc4f2c524e914515c7d9a1e5d7cac11a65d2aadddd4` | 316/274/69/128, pasca-TASK-224 |
| HTML arsip | `2b948fab4d9944fd4797a21c94399b435097ecfeebf2c1b8860b96fa75ee4dce` | stale, 2026-10-18 16:41 |
| `public/assets/…redline.html` | `2b948fab…4dce` | byte-identik dengan arsip |
| `storage/reports/…redline.html` | `2b948fab…4dce` | byte-identik dengan arsip |

### Huruf G — Tenaga Kerja

| Metrik | HTML arsip | Markdown terbaru |
| :--- | ---: | ---: |
| Baris | **25** | **24** |
| Header | `(25 Butir Usulan)` | `(24 Butir Usulan)` |
| Warning `⚠` | **13** | **9** |

**Baris 4–6 yang dilaporkan owner:**

| No | ID | HTML arsip (stale) | Markdown terbaru |
| :--: | :--- | :--- | :--- |
| 4 | `SARM-DAERAH-08-160` | ⚠ teks rekomendasi mentah | **Pelatihan Kerja dan Produktivitas Tenaga Kerja** |
| 5 | `SARM-DAERAH-08-161` | ⚠ teks rekomendasi mentah | **Penempatan Tenaga Kerja** |
| 6 | `SARM-DAERAH-08-162` | ⚠ teks rekomendasi mentah | **Pengawasan Ketenagakerjaan** |

Ketiganya sudah benar di master (`bidang_urusan: TENAGA KERJA`) dan di Markdown terbaru.
Warning di HTML adalah artefak ekspor lama, bukan bug resolver saat ini.

### Sebab perubahan 25 → 24

| Arah | ID | Posisi baru |
| :--- | :--- | :--- |
| Keluar G | `SARM-DAERAH-10-016` | C / Penataan Ruang |
| Keluar G | `SARM-KL-35-004` | N / Pengendalian Penduduk |
| Masuk G | `SARM-DAERAH-10-019` | G / Penempatan Tenaga Kerja |

Bersih: 25 − 2 + 1 = **24**. Ini konsekuensi remap TASK-222/223, bukan kehilangan record.

### Klasifikasi warning Huruf G

- **3 warning stale** (harus hilang setelah regenerasi): `08-160`, `08-161`, `08-162`.
- **2 warning milik record yang sudah keluar G** (harus hilang dari G):
  `10-016` (→ C), `KL-35-004` (→ N).
- **8 warning sah non-baseline** (dipertahankan):
  `KL-07-001`, `KL-07-002`, `KL-18-001` s.d. `KL-18-006`.
- **1 warning baru di Markdown** yang tidak ada di HTML:
  `KL-18-007` — HTML lama menampilkan `Pemberdayaan Sosial` (pinjaman lintas bidang);
  resolver TASK-223 FIX4 kini menandainya non-baseline. Ini perubahan yang diharapkan.

---

## 2. Pipeline HTML resmi

```bash
cd /home/aseps/MCP

# (1) Regenerasi HTML dari Markdown terbaru (redaksi PII aktif secara default)
.venv/bin/python scripts/render_matriks_html.py

# (2) Publikasi ke kanal publik (salin ke public/assets + index + PII scan)
.venv/bin/python scripts/publish_public.py

# (3) Arsip: pertahankan konvensi TASK-219 (salinan byte-identik public/assets)
cp public/assets/matriks-komparasi-perubahan-uu23-redline.html \
   storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html

# Opsional — hanya jika owner meminta sidebar arsip:
# .venv/bin/python scripts/redact_html_dir.py \
#   --src public/assets --dst storage/reports/arsip_html_publik --section arsip
```

Catatan:
- `render_matriks_html.py` menulis `storage/reports/matriks-komparasi-perubahan-uu23-redline.html`.
- `publish_public.py` menyalin ke `public/assets/…`; **`sha256`/`bytes` di
  `public/manifest.json` tidak otomatis diperbarui** — perbarui eksplisit setelah verifikasi.
- Halaman matriks sudah punya `nav#toc` sendiri. Konvensi TASK-219: publik = arsip
  (sha256 identik). Jangan jalankan `redact_html_dir.py` untuk halaman ini kecuali
  owner meminta sidebar tambahan; jika dipakai, gate berubah menjadi "konten sama,
  arsip ber-`sbnav`", bukan hash identik.
- Jangan menjalankan generator Markdown (`generate_matriks_komparasi_redline_v4.py`)
  pada sesi ini kecuali audit menemukan Markdown yang juga stale. Markdown sudah pasca-TASK-224.

---

## 3. Fase & gate

### Fase 0 — Audit rekonsiliasi (read-only)
- [ ] 0.1 Verifikasi hash master/Markdown/HTML dan klasifikasi 3 warning stale.
- [ ] 0.2 Verifikasi 25→24 dan tiga record pindah (10-016, KL-35-004, 10-019).
- [ ] 0.3 Verifikasi 9 warning sah di Markdown G dan status `KL-18-007`.
- [ ] 0.4 Susun matriks audit per baris (24 baris G).
- **Gate 0:** owner menyetujui regenerasi/publikasi dan token; 0 keputusan menggantung.

### Fase 1 — Regenerasi HTML (setelah token)
- [ ] 1.1 Backup HTML storage, `public/assets`, arsip, dan `public/manifest.json`.
- [ ] 1.2 Jalankan `render_matriks_html.py`.
- [ ] 1.3 Diff HTML baru vs HTML stale; klasifikasikan setiap perubahan.
- [ ] 1.4 Verifikasi 787 ID unik, 24 baris G, 0 warning stale 08-160/161/162,
      9 warning sah, dan tidak ada ID hilang.
- **Gate 1:** 0 entitas hilang; 3 warning stale hilang; warning sah tetap; PII scan bersih.

### Fase 2 — Publikasi & arsip
- [ ] 2.1 Jalankan `publish_public.py`.
- [ ] 2.2 Perbarui `sha256` dan `bytes` item
      `matriks-komparasi-perubahan-uu23-redline` di `public/manifest.json`.
- [ ] 2.3 Salin byte-identik ke arsip (konvensi TASK-219). Jalankan
      `redact_html_dir.py` hanya jika owner meminta sidebar arsip.
- [ ] 2.4 Verifikasi `public/assets` = arsip (sha256 identik), `nav#toc` ada,
      PII scan bersih.
- **Gate 2:** publik = arsip; manifest cocok; 0 PII; rute baca 200.

### Fase 3 — Audit konten Huruf G
- [ ] 3.1 Audit 24 baris G: ID, sub-urusan, status warning, instansi, ID anchor.
- [ ] 3.2 Pastikan baris 4–6 menampilkan sub yang benar, bukan teks rekomendasi mentah.
- [ ] 3.3 Pastikan 8 warning sah tetap dan `KL-18-007` dijelaskan.
- [ ] 3.4 Cek baris G lain yang berpotensi salah label (bukan hanya 4–6).
- **Gate 3:** 24/24 baris G terverifikasi; 0 warning stale; 0 label salah.

### Fase 4 — Laporan & papan task
- [ ] 4.1 Tulis laporan audit + diff + hash sebelum/sesudah.
- [ ] 4.2 Perbarui status task dan manifest.
- [ ] 4.3 Jalankan `make tasks-check` dan `make lint`.
- **Gate 4:** laporan tersedia; gate repo hijau; tidak ada perubahan master/baseline.

---

## 4. Batasan keras

- Jangan mengubah master, baseline 33/164, atau isi rekomendasi/norma pada sesi audit ini.
- Jangan menghapus warning sah non-baseline; bedakan stale vs usulan sub baru.
- Backup HTML storage, `public/assets`, arsip, dan manifest sebelum menulis.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- `workspace/` dan `storage/` di-ignore git; jangan mengklaim commit untuk HTML hasil render.
- Jangan membuka kembali TASK-222/223/224; jangan mencampur TASK-221.
- Token owner wajib sebelum regenerasi/publikasi.

---

## 5. Artefak yang harus dihasilkan

- `storage/reports/task-225_preaudit_html_klaster2_g.json` (sudah ada, read-only)
- `storage/reports/task-225_html_diff.json`
- `storage/reports/task-225_html_diff.md`
- `storage/reports/task-225_audit_report.md`
- `storage/backups/task-225-html-<timestamp>/`
- `storage/backups/task-225-public-<timestamp>/`
- `workspace/evaluasi-uu23-2014/docs/sesi-225-hasil.md`

---

## 6. Keputusan Gate 0 yang harus diminta

- **P1.** Setujui regenerasi HTML dari Markdown terbaru? (ya/tidak)
- **P2.** Setujui publikasi ke `public/assets` + arsip + update manifest? (ya/tidak)
- **P3.** Setujui konsekuensi 25→24 dan perpindahan 10-016/35-004/10-019? (ya/tidak)
- **P4.** Konfirmasi 9 warning sah di G dipertahankan; `KL-18-007` dijelaskan sebagai
  non-baseline. (ya/tidak)
- **P5.** Token persetujuan: `SETUJU TASK-225 <token>`; catat token + sha256 di laporan.

Jika token belum diberikan, **berhenti setelah Fase 0** dan jangan regenerasi/publikasi.

---

## 7. Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-225 (Audit & Regenerasi HTML Arsip Matriks — Klaster 2 Huruf G Tenaga Kerja).

## Baca dulu (urutan wajib, jangan mulai sebelum selesai)
1. workspace/evaluasi-uu23-2014/docs/prompt-sesi-225-audit-html-klaster2-huruf-g.md
2. tasks/04_backlog/TASK-225-audit-regenerasi-html-klaster2-huruf-g-uu23.md
3. tasks/05_status_reports/TASK-225-status.md
4. storage/reports/task-225_preaudit_html_klaster2_g.json
5. workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md
6. storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html
7. public/assets/matriks-komparasi-perubahan-uu23-redline.html
8. public/manifest.json
9. scripts/render_matriks_html.py
10. scripts/publish_public.py
11. scripts/redact_html_dir.py
12. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json (READ-ONLY)

## Kondisi awal terverifikasi
- Master 787 record; SHA256 9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8.
- Markdown matriks pasca-TASK-224; SHA256 feaddcae116729bcd8ac5bc4f2c524e914515c7d9a1e5d7cac11a65d2aadddd4; 316/274/69/128.
- HTML arsip stale; SHA256 2b948fab4d9944fd4797a21c94399b435097ecfeebf2c1b8860b96fa75ee4dce; dibuat 2026-10-18 16:41.
- public/assets dan storage/reports HTML byte-identik dengan arsip.
- Huruf G: HTML 25 baris/13 warning; Markdown 24 baris/9 warning.

## Temuan khusus yang wajib dilaporkan
- Baris 4-6 (SARM-DAERAH-08-160/161/162) di HTML masih warning stale; master dan Markdown sudah benar:
  - 08-160 -> Pelatihan Kerja dan Produktivitas Tenaga Kerja
  - 08-161 -> Penempatan Tenaga Kerja
  - 08-162 -> Pengawasan Ketenagakerjaan
- Header 25->24 dijelaskan oleh: 10-016 -> C, KL-35-004 -> N, 10-019 -> G (25-2+1=24).
- 8 warning sah non-baseline di G: KL-07-001/002, KL-18-001..006.
- KL-18-007 adalah warning baru non-baseline (HTML lama menampilkan "Pemberdayaan Sosial").
- Jangan menghapus warning sah; bedakan stale vs usulan sub baru.

## Gate 0 — minta keputusan owner
P1. Setujui regenerasi HTML dari Markdown terbaru? (ya/tidak)
P2. Setujui publikasi ke public/assets + arsip + update manifest? (ya/tidak)
P3. Setujui konsekuensi 25->24 dan perpindahan 10-016/35-004/10-019? (ya/tidak)
P4. Konfirmasi 9 warning sah di G dipertahankan; KL-18-007 dijelaskan. (ya/tidak)
P5. Token: SETUJU TASK-225 <token>; catat token + sha256.
Jika owner belum memberi token, BERHENTI setelah Fase 0. Jangan regenerasi/publikasi.

## Fase & gate
- Fase 0: audit rekonsiliasi read-only; 24 baris G; 0 keputusan menggantung. Gate: token.
- Fase 1: backup HTML storage/public/assets/arsip/manifest; regenerasi; diff; 787 ID; 24 baris G; 0 warning stale; 9 warning sah.
- Fase 2: publish_public; update sha256/bytes manifest; salin byte-identik ke arsip (konvensi TASK-219); publik=arsip; PII bersih.
- Fase 3: audit 24 baris G; baris 4-6 benar; warning sah tetap.
- Fase 4: laporan, status task, make tasks-check && make lint.

## Batasan keras
- Jangan mengubah master, baseline 33/164, atau teks rekomendasi/norma.
- Jangan menghapus warning sah non-baseline.
- Backup HTML/public/assets/arsip/manifest sebelum menulis.
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- workspace/ dan storage/ di-ignore git; jangan klaim commit untuk HTML hasil render.
- Jangan membuka kembali TASK-222/223/224 atau mencampur TASK-221.
- Token owner wajib sebelum regenerasi/publikasi.

## Perintah tersedia
cd /home/aseps/MCP
.venv/bin/python scripts/render_matriks_html.py
.venv/bin/python scripts/publish_public.py
cp public/assets/matriks-komparasi-perubahan-uu23-redline.html storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html
# Opsional, hanya jika owner minta sidebar arsip:
# .venv/bin/python scripts/redact_html_dir.py --src public/assets --dst storage/reports/arsip_html_publik --section arsip
make tasks-check && make lint

## Artefak yang harus dihasilkan
- storage/reports/task-225_html_diff.json
- storage/reports/task-225_html_diff.md
- storage/reports/task-225_audit_report.md
- storage/backups/task-225-html-<timestamp>/
- storage/backups/task-225-public-<timestamp>/
- workspace/evaluasi-uu23-2014/docs/sesi-225-hasil.md

## Definisi selesai
- 3 warning stale hilang; baris 4-6 benar; header G 24 butir.
- 787 ID unik; 0 entitas hilang; 9 warning sah dipertahankan.
- public/assets = arsip; manifest sha256/bytes cocok; PII bersih.
- Master/baseline tidak berubah; tasks-check dan lint hijau; laporan tersedia.
```
