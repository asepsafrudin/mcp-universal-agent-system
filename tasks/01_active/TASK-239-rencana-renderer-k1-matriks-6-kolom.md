# TASK-239: Rencana Renderer K1 Matriks 6 Kolom (Audit Tampilan K1)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — F1–F4 selesai dan terbit 2026-10-21; menunggu verifikasi visual owner.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Audit Tampilan K1
**Terkait:** TASK-238 · [`docs/prompt-sesi-240-enrichment-baseline-semantik.md`](../../workspace/evaluasi-uu23-2014/docs/prompt-sesi-240-enrichment-baseline-semantik.md)

**Target Komponen:**
- Peta presentasi: `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl` (read-only)
- Master atomik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (read-only)
- Baseline Lampiran: `storage/reports/matriks_komparasi_lampiran_uu23.json` (read-only)
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Renderer: `scripts/render_matriks_html.py` · Publisher: `scripts/publish_public.py`
- Arsip: `workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py`

---

## 1. Latar Belakang

Audit tampilan `http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html#bagian-k1-kajian-eksplisit`
(75 kartu K1, publikasi TASK-238) menunjukkan kartu naratif hanya memuat 5 baris
(judul, pertimbangan, dasar hukum, bidang, sumber) dan tidak memenuhi konsep kolom
`No | Lokus Usulan | Naskah Asli Eksisting UU 23/2014 | Pertimbangan Pengusul & Sumber Verifikasi`.

**Bukti audit (75 record K1, 2026-10-21):**

| Temuan | Angka |
| :--- | ---: |
| `lokus` di peta presentasi = `—` | 75/75 |
| `rujukan_pasal` terisi | 0/75 |
| Kartu dengan "Dasar hukum: —" | 37/75 |
| Kartu yang menampilkan `substansi_sumber` sebagai "dasar hukum" (salah label) | 38/75 |
| `bidang_urusan` terisi | 74/75 |
| `sub_bidang_urusan` terisi | 46/75 |
| `pokok_masalah` terisi | 51/75 |
| `bunyi_rekomendasi_saran` terisi | 73/75 |
| Pertimbangan terpotong `_clip(900)` | 7/75 |
| Judul terpotong `_clip(170)` | 23/75 |
| `keterangan` terisi tapi tak tampil | 12/75 |
| `isu_strategis` terisi tapi tak tampil | 48/75 |
| `kewenangan` (pusat/provinsi/kab-kota) terisi tapi tak tampil | 21/75 |
| `kolom_tambahan` (rata-rata 2.257 char) tak tampil | 14/75 |
| `halaman_sumber` terisi tapi tak tampil | 75/75 |
| K1-001 `SARM-DAERAH-02-074` → baseline bidang `CC` ESDM: `kab_kota` = `—` pada 5/5 sub-urusan | 1 sampel terbukti |

**Kelayakan join baseline (sudah diuji):**

- Bidang K1 → baseline Lampiran via `canon_norm`/`norm_key` yang **sudah ada** di generator: **74/75 cocok**
  (gagal: `SARM-DAERAH-06-059` tanpa `bidang_urusan`).
- Sub-bidang K1 → `nama_sub_urusan` baseline: exact **1/46**, fuzzy ≥0,80 **+2/46** → **tidak layak** dijadikan kunci.
- Baseline memiliki lubang: `Ketenagalistrikan` tanpa `kewenangan_eksisting`.

---

## 2. Tujuan

1. Mengubah tampilan K1 dari kartu naratif menjadi **baris matriks** yang konsisten dengan format I/II.
2. Menampilkan 4 kolom konsep: No · Lokus Usulan · Naskah Asli Eksisting UU 23/2014 ·
   Pertimbangan Pengusul & Sumber Verifikasi, plus kolom data kajian lain berlebar luas.
3. Menghilangkan pemotongan teks (900/170 char) dan salah label "Dasar hukum".
4. Menjaga zero-loss: 778 record tetap tampil tepat sekali; 75 baris K1 tetap utuh.

## 3. Ruang Lingkup

**Termasuk (setelah rencana disetujui):**
- Kontrak kolom + aturan derivasi lokus/inferensi untuk K1.
- Join baseline Lampiran per bidang + penanda tingkat kewenangan.
- Renderer tabel 6 kolom K1 tanpa pemotongan, dengan fallback tampilan bertumpuk.
- Gate 75 baris + regresi 778 + uji HTTP kanal arsip.

**Di luar lingkup:**
- Mengubah master atomik / peta presentasi.
- Reklasifikasi record antar-bagian (I/II/K1–K4).
- Menambah status verifikasi baru (belum ada ledger-nya; hanya menampilkan yang tersedia).
- Menyentuh K2/K3/K4 selain memastikan tidak ada regresi.

## 4. Subtasks (rencana fase)

- [x] **239-F1 — Kontrak kolom + aturan lokus/inferensi.**
  Output dokumen kontrak (tanpa kode): definisi 6 kolom, pemetaan field master → kolom,
  aturan status lokus (`EKSPLISIT` / `INFERENSI-BIDANG` / `TANPA-LOKUS`), aturan sub-bidang
  sebagai *label pengusul* (bukan kunci baseline), dan aturan label "Sumber Verifikasi".
  Gate: kontrak disetujui owner sebelum F2. → `docs/239-F1-kontrak-kolom-k1.md`; 4 keputusan owner disetujui 2026-10-21.
- [x] **239-F2 — Join baseline + penanda tingkat kewenangan.**
  Output modul lookup K1 (bidang → `canon_norm` → `bidang_map`), render 3 tingkat
  Pusat/Provinsi/Kab-Kota per sub-urusan, penanda tingkat yang disorong usulan
  (sumber: `kewenangan_pusat/provinsi/kab_kota`), dan penanda eksplisit
  "belum terpetakan di baseline" untuk lubang data.
  Gate: 74/75 baris punya blok eksisting; 1 baris tanpa bidang diberi flag, bukan crash.
- [x] **239-F3 — Renderer tabel 6 kolom tanpa pemotongan.**
  Output renderer K1 berbasis tabel (bukan kartu): No+badge `KAJIAN (non-normatif)`,
  Lokus, Eksisting, Pertimbangan penuh, Data Kajian Lain (`<details>`), Pengusul & Sumber.
  Mitigasi visual: `table-layout: fixed`, layout bertumpuk < 1200px, border/badge pembeda dari I/II.
  Gate: 0 pemotongan `_clip` pada K1; 6 kolom tampil; aksesibilitas dasar (th scope, ringkasan collapsible).
- [x] **239-F4 — Gate 75 baris + regresi 778.**
  Output uji: jumlah baris K1 = 75, total record = 778 tanpa duplikasi/hilang,
  diff terhadap publikasi TASK-238, HTTP 200 kanal `/arsip/`, PII 0, pytest hijau.
  Gate: laporan gate + persetujuan owner sebelum publikasi ulang.
  Status: G1–G8 **lulus** (`storage/reports/task-239-gate-k1.md`), pytest 27 passed, ruff bersih;
  **dipublikasikan 2026-10-21 09:15** (backup `storage/backups/task-239-20261021_091504`);
  matriks arsip 200 · 1.860.049 B · 75 baris K1 · 778 ID · PII 0.

## 5. Acceptance Criteria

- [x] Task ini selesai **tanpa** perubahan kode sampai rencana F1–F4 disetujui.
- [x] Setiap fase punya gate terukur dan bukti eksekusi terdokumentasi.
- [x] K1 menampilkan 6 kolom konsep; tidak ada teks terpotong.
- [x] Lokus K1 memakai status keyakinan; sub-bidang pengusul tidak diklaim sebagai posisi baseline.
- [x] Baseline yang kosong ditandai eksplisit (bukan `—` ambigu).
- [x] Rekonsiliasi 778 dan 75 baris K1 terjaga; PII kanal publik 0.

## 6. Dependensi

- Depends on: TASK-238 (renderer strict + publikasi) — selesai; menunggu verifikasi owner.
- Blocks: publikasi ulang matriks arsip (hanya setelah 239-F4 lulus).

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| K1 dikira norma redline karena mirip I/II | Badge `KAJIAN (non-normatif)` + border/warna beda + catatan "tidak menambah norma redline" |
| Sub-bidang pengusul diklaim sebagai lokus baseline | Kunci join hanya bidang (74/75); sub-bidang tampil sebagai kutipan berlabel |
| Baseline berlubang (mis. Ketenagalistrikan) | Label "belum terpetakan di baseline" + daftar residu |
| 4–6 kolom pecah di layar kecil | `table-layout: fixed` + layout bertumpuk < 1200px |
| Renumber `K1-xxx` memutus anchor | Anchor stabil berbasis `id_usulan`; nomor tampilan tidak dijadikan kunci |
| Record tanpa bidang (`SARM-DAERAH-06-059`) | Status `TANPA-LOKUS` + fallback kolom eksisting kosong bertanda |
| Regresi 778 saat refactor | Gate F4 + diff terhadap publikasi TASK-238 + uji pytest |

## 8. Perintah Penting

```bash
P=/home/aseps/MCP/.venv/bin/python
# audit ulang angka K1 (read-only)
$P workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py --help

# renderer (dry-run, hanya setelah F3 disetujui)
$P workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py --dry-run --output-dir /tmp/matriks-k1
$P -m pytest workspace/evaluasi-uu23-2014/tests -q

# verifikasi kanal
curl -sS -o /dev/null -w '%{http_code}\n' http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html
```

## 9. Referensi

- **Kontrak kolom F1 (draf):** `workspace/evaluasi-uu23-2014/docs/239-F1-kontrak-kolom-k1.md`
- Publikasi terakhir: `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html` (TASK-238)
- Peta presentasi: `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl`
- Baseline Lampiran: `storage/reports/matriks_komparasi_lampiran_uu23.json`
- Naskah asli UU 23/2014: `storage/reports/uu23_2014_naskah_asli.json`
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py` (`k1_card`, `load_lampiran_baseline`, `_teks_levels_eksisting`, `verif_cell`, `source_line`)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Task dibuat dari audit tampilan K1; rencana fase F1–F4 disusun; belum ada perubahan kode |
| 2026-10-21 | ACTIVE | agent | 239-F1 draf kontrak kolom selesai (`docs/239-F1-kontrak-kolom-k1.md`); 4 keputusan menunggu owner; belum ada kode |
| 2026-10-21 | ACTIVE | agent | F1 disetujui (4 opsi rekomendasi). F2+F3 diterapkan di generator & renderer; pytest 27 passed; gate G1–G6 + PII lulus; publikasi menunggu persetujuan |
| 2026-10-21 | ACTIVE | agent | F4 selesai: gate G1–G8 lulus, ruff bersih, pytest 27 passed; backup `task-239-20261021_091504`; publish + arsip; HTTP 200 (1.860.049 B, 75 baris K1, 778 ID, PII 0). Menunggu verifikasi visual owner |
| 2026-10-21 | ACTIVE | agent | Revisi layout pasca-gate: `postprocess` membungkus `<table>` ber-atribut; CSS K1 `overflow-wrap` + badge wrap; `code` footer wrap. G9 lulus (1440px 0 overflow/0 page scroll; 390px kartu bertumpuk). Terbit ulang 1.860.336 B |
| 2026-10-21 | ACTIVE | agent | Revisi C3/C5: target-first (15 baris 1 tingkat), hapus baris "Tingkat target" & duplikasi ringkas/lengkap (0 duplikat), sanitasi C5 (0 `**`/backtick). pytest 28 passed; snapshot `task-239-prefix-20261021_093858`; terbit 1.641.242 B |
| 2026-10-21 | ACTIVE | agent | Konsolidasi 5 kolom: "Data Kajian Lain" dihapus (kewenangan 31/31 & isu 27/48 duplikat); tipe perubahan → C2; 14 kolom asli + 10 substansi unik → C4 (Pertimbangan 23%→34%, 401px). pytest 28 passed; snapshot `task-239-5kol-20261021_095553`; terbit 1.607.485 B |
| 2026-10-21 | ACTIVE | agent | Placeholder PII dibersihkan: NIP dibuang sebelum render (`clean_pii_text`) di C6 dan verif_cell; `«NIP/NIK teredaksi»` 141 → 0. pytest 30 passed; snapshot `task-239-pii-20261021_100310`; terbit 1.603.814 B |
| 2026-10-21 | ACTIVE | agent | Judul K1 menjadi "KAJIAN EKSPLISIT (NARATIF LAMPIRAN)" + komposisi 73 bidang · 1 tanpa · 1 campuran batang tubuh; anchor lama dipertahankan. pytest 31 passed |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
