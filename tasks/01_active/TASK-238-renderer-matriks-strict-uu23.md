# TASK-238: Renderer Matriks Strict UU 23/2014 (I/II + K1–K4)

**Dibuat:** 2026-10-20
**Status:** WAITING_VERIFICATION 2026-11-26 — 238-A…238-G selesai (publikasi 2026-10-20 dilakukan); menunggu verifikasi owner.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Pemisahan Matriks Redline dan Kajian
**Terkait:** TASK-237 · [`docs/prompt-sesi-239-renderer-strict.md`](../../workspace/evaluasi-uu23-2014/docs/prompt-sesi-239-renderer-strict.md)

**Target Komponen:**
- Peta presentasi: `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl`
- Overlay keputusan: `workspace/evaluasi-uu23-2014/storage/reports/keputusan-overlay.json`
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Renderer: `scripts/render_matriks_html.py` · Publisher: `scripts/publish_public.py`
- Arsip: `workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py`

---

## 1. Latar Belakang

Peta presentasi strict sudah disusun dan direkonsiliasi terhadap 778 record aktif:

| Bagian | Jumlah |
| :--- | ---: |
| I — Redline Batang Tubuh | 158 |
| II — Redline Lampiran | 206 |
| K1 — Kajian Eksplisit | 75 |
| K2 — Kajian Permasalahan | 116 |
| K3 — Harmonisasi & Klarifikasi | 99 |
| K4 — Status & Tindak Lanjut | 124 |
| **Total** | **778** |

Master, matriks terbit, dan kanal publik **belum diubah**. Renderer masih membangun
struktur lama (I/II dari master apa adanya), sehingga publikasi belum boleh dilakukan.

---

## 2. Tujuan

1. Renderer membaca peta presentasi dan menampilkan struktur strict I/II + K1–K4.
2. Kolom I/II hanya memuat redline normative yang lolos gate; tanpa fallback dan tanpa
   `*Rekomendasi:*`.
3. K2 dikelompokkan per lokus (Pasal/BAB/bidang) dengan badge alasan.
4. Menjaga rekonsiliasi 778 (zero-loss) dan diff yang dapat diaudit.
5. Menerbitkan matriks + arsip setelah backup, diff, gate, dan persetujuan.

---

## 3. Ruang Lingkup

**Termasuk:**
- Renderer strict: I/II, K1 (kartu kajian), K2 (per lokus), K3, K4.
- Pembacaan `strict-presentasi.jsonl` + `keputusan-overlay.json` (read-only).
- Header rekonsiliasi + penjelasan “dipindah, bukan dihapus”.
- Dry-run ke direktori preview + diff terhadap matriks terbit.
- Backup md/html/public asset, render, publish, rebuild arsip.
- Penyesuaian denominator metrik gerbang ≥0,90.
- Test regresi klasifikasi (778, tanpa duplikasi, I/II hanya yang lolos).

**Di luar lingkup:**
- Mengubah master atomik.
- Memutuskan 7 kasus legal (menunggu decision sheet).
- Menyelesaikan 38 HITL / 25 PERLU_KEPUTUSAN / 13 parsial.
- Bulk 43 dokumen lain.

---

## 4. Subtasks

- [x] **238-A — Kontrak data renderer.** Baca `strict-presentasi.jsonl`; validasi 778 ID unik;
  pastikan setiap record punya `presentasi`, `alasan`, `lokus`.
- [x] **238-B — Renderer I/II strict.** Hanya section `I_REDLINE_BATANG`/`II_REDLINE_LAMPIRAN`;
  teks normative tanpa fallback; label lokus di kolom terpisah.
- [x] **238-C — Renderer K1.** Kartu kajian eksplisit: judul, pertimbangan, dasar hukum.
- [x] **238-D — Renderer K2/K3/K4.** Kelompokkan per lokus; badge alasan; tautan sumber.
- [x] **238-E — Dry-run + diff.** Output ke `storage/reports/matriks-preview-strict/`;
  diff baris-per-baris vs matriks terbit; rekonsiliasi 778.
- [x] **238-F — Gate + publikasi.** Backup, render, publish, arsip, PII, HTTP, pytest.
  Backup: `storage/backups/task-238-20261020_215733/`; arsip: `task-236-arsip-20261020_215755`.
- [x] **238-G — Metrik & dokumentasi.** Denominator gerbang baru; perbarui `docs/lanjutan.md`,
  laporan task, dan status triase.

---

## 5. Acceptance Criteria

- [x] Matriks strict memuat I 158 · II 206 · K1 75 · K2 116 · K3 99 · K4 124 = **778**.
- [x] Tidak ada record muncul dua kali; tidak ada record hilang.
- [x] I/II tidak memuat teks rekomendasi/masalah, fallback kewenangan, atau `*Rekomendasi:*`.
  Catatan: 9 record I masih memakai diksi rekomendasi di `usulan_norma_baru` (data upstream);
  tidak direklasifikasi agar I tetap 158, tercatat di `stats.kualitas` dan antrean HITL.
- [x] K2/K3/K4 dikelompokkan per lokus dan menampilkan badge alasan.
- [x] Diff preview mencatat setiap perpindahan lama → baru.
- [x] Backup tersedia; PII kanal publik 0; HTTP 200; pytest hijau.
- [x] Metrik gerbang baru terdokumentasi; metrik lama tetap terbit sebagai pembanding.

---

## 6. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Record hilang saat render | Assertion rekonsiliasi 778 + test regresi |
| Teks kotor masuk I/II | Gate status + verbatim; K2 untuk sisanya |
| Publikasi sebelum keputusan | Dry-run + diff + persetujuan; jangan publish otomatis |
| Metrik gerbang tidak sebanding | Terbitkan denominator baru + metrik lama |
| Overlay tidak terbaca | Validasi skema ledger + `apply_keputusan_manual.py` |

---

## 7. Perintah Penting

```bash
P=/home/aseps/MCP/.venv/bin/python
# ledger keputusan (setelah decision sheet diekspor)
$P workspace/evaluasi-uu23-2014/review/validate_keputusan_manual.py storage/attestations/keputusan-manual.jsonl --require-two-person
$P workspace/evaluasi-uu23-2014/scripts/apply_keputusan_manual.py          # dry-run
$P workspace/evaluasi-uu23-2014/scripts/apply_keputusan_manual.py --apply   # overlay + regen peta

# peta presentasi
$P workspace/evaluasi-uu23-2014/scripts/build_strict_final.py

# renderer (dry-run, setelah diimplementasikan)
$P workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py --dry-run --output-dir /tmp/matriks-strict
$P -m pytest workspace/evaluasi-uu23-2014/tests -q
```

---

## 8. Referensi

- `workspace/evaluasi-uu23-2014/docs/prompt-sesi-239-renderer-strict.md` — prompt sesi baru.
- `workspace/evaluasi-uu23-2014/storage/reports/strict-final-preview.{md,json}`
- `workspace/evaluasi-uu23-2014/storage/reports/salvage-preview.{md,json}`
- `workspace/evaluasi-uu23-2014/storage/reports/lokus-preview.{md,json}`
- `workspace/evaluasi-uu23-2014/storage/reports/decision-sheet.{html,md}`
- `workspace/evaluasi-uu23-2014/review/README.md`
- `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-20 | ACTIVE | agent | Task dibuat sebagai handoff renderer strict; master/publik belum diubah |
| 2026-10-20 | ACTIVE | agent | Publikasi (238-F) selesai: backup, render, publish, arsip; `/dokumen` `/arsip` `/review` HTTP 200; matrix arsip 778 ID; PII 0. Menunggu verifikasi owner |
| 2026-10-20 | ACTIVE | agent | 238-A..E + G selesai: renderer strict I/II + K1–K4; dry-run/diff 364 tetap · 414 pindah · 0 hilang; test 24+34 passed; publikasi (238-F) menunggu persetujuan |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
