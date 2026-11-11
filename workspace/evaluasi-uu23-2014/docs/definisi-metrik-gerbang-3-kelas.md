# Definisi Metrik Gerbang 3 Kelas — Lampiran UU 23/2014

> **Status:** **FASE 1–3 SELESAI** (TASK-207, 2026-10-17). Read-only — tidak ada mutasi dataset.
> Implementasi: `classify_cell()` + blok `metrik_gerbang_3_kelas` di
> `scripts/audit_atom_lampiran_uu23.py`; regresi metrik lama identik. Keputusan gate:
> [`keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md) (**GO**).
> **Dasar:** keputusan **#20** (P-A + M2), laporan klasifikasi TASK-206 Fase 1, dan keputusan
> pemilik C1–C5. Handoff sesi: [`sesi-task-207-redefinisi-metrik.md`](sesi-task-207-redefinisi-metrik.md).

## 1. Scope (P-A)

Gerbang berlaku atas **seluruh 297 record `LAMPIRAN_URUSAN` = 492 atom**
(`(bidang, sub-urusan, tingkat)`), **bukan** daftar dokumen. Manifest tetap menjadi dimensi
pelaporan, bukan definisi populasi.

## 2. Definisi kelas gerbang

| Kelas | Definisi operasional | Perlakuan gerbang |
| :--- | :--- | :--- |
| `VERBATIM` | Sel menyalin teks naskah asli (eksak / containment / similarity ≥0,85) | **Denominator**; wajib setia |
| `VERBATIM_SEBAGIAN` | ≥80% token naskah asli terwujud **plus tambahan** (kutipan parsial, bukan formulasi bebas) | **Denominator**; menilai **bagian kutipan**; tambahan dilaporkan terpisah |
| `TIDAK_BERUBAH` | Record bertipe `TETAP_DIPERTAHANKAN` **dan** sel berisi penegasan eksplisit tanpa perubahan (`tidak berubah`, `tetap`, `tetap dipertahankan`, `tidak ada perubahan`) | **Denominator**; baseline non-kosong dianggap cocok secara semantik |
| `USULAN_BARU` | Formulasi baru by design: `RUMUSAN_USULAN` (271) + `TANPA_BASELINE` (182) | **Bukan** denominator; metrik perubahan terpisah |
| `KOSONG` | Field absen / string kosong (287 sel) | **Coverage-only** |
| `PLACEHOLDER` | Placeholder generik selain penegasan `TIDAK_BERUBAH` (42 sel setelah carve-out) | **Coverage-only** |

**Urutan klasifikasi (presedensi, wajib sama di semua skrip):**
`KOSONG` → `TIDAK_BERUBAH` (carve-out) → `PLACEHOLDER` → `TANPA_BASELINE` → `RUMUSAN_USULAN`
(baseline kosong atau token coverage <0,80) → `KUTIPAN_VERBATIM` → `KUTIPAN_SEBAGIAN`.

## 3. Keputusan C1–C5 (final)

| # | Keputusan | Status |
| :-: | :--- | :--- |
| **C1** | `KUTIPAN_SEBAGIAN` → **`VERBATIM_SEBAGIAN`** (sub-kelas `VERBATIM`), tetap di denominator; tambahan dilaporkan terpisah | **DISETUJUI** |
| **C2** | `TANPA_BASELINE` → **`USULAN_BARU`** (bukan galat) | **DISETUJUI** |
| **C3** | `PLACEHOLDER` + `KOSONG` → **coverage-only**; tidak diduplikasi ke kelas lain | **DISETUJUI** |
| **C4** | `TIDAK_BERUBAH` = carve-out **6 sel** dari record `TETAP_DIPERTAHANKAN` dengan penanda eksplisit; sel placeholder generik tetap coverage-only | **DIFINALKAN** (lihat §4) |
| **C5** | Kelas **tidak disimpan** ke dataset; hidup di laporan. Penulisan field butuh `.bak` + dry-run + `--apply` + persetujuan | **DIFINALKAN** |

## 4. Mengapa carve-out C4 diperlukan (temuan Fase 1)

6 record `TETAP_DIPERTAHANKAN` memiliki 18 sel, tetapi **tidak semuanya** berarti “tidak berubah”:

| Record | Sel | Temuan |
| :--- | :--- | :--- |
| `DAERAH-08-089`, `DAERAH-08-090` | 6 sel `Tidak berubah` | Penegasan eksplisit → **`TIDAK_BERUBAH`** |
| `DAERAH-02-096`, `DAERAH-02-097` (pusat) | 2 sel kutipan | Sudah `VERBATIM_SEBAGIAN`; **bukan** carve-out |
| `DAERAH-02-099` | 2 sel formulasi baru | Meski record `TETAP`, isinya usulan → **`USULAN_BARU`** |
| `DAERAH-08-176` | 3 sel kosong | `KOSONG` (coverage) |
| `DAERAH-02-096/097` lainnya | placeholder | `PLACEHOLDER` (coverage) |

Tanpa carve-out, 6 penegasan “tidak berubah” akan salah dihitung sebagai placeholder coverage-only.
Carve-out **mengeluarkan** 6 sel itu dari hitungan placeholder (48 → 42), bukan menduplikasinya.

## 5. Peta aditif (total wajib 891)

| Kelas lama | Jumlah | Kelas baru | Denominator? |
| :--- | ---: | :--- | :---: |
| `KUTIPAN_VERBATIM` | 61 | `VERBATIM` | **Ya** |
| `KUTIPAN_SEBAGIAN` | 42 | `VERBATIM_SEBAGIAN` | **Ya** |
| `TANPA_BASELINE` | 182 | `USULAN_BARU` | Tidak |
| `RUMUSAN_USULAN` | 271 | `USULAN_BARU` | Tidak |
| `PLACEHOLDER` | 48 | **6** `TIDAK_BERUBAH` + **42** coverage | 6 ya; 42 tidak |
| `KOSONG` | 287 | coverage | Tidak |
| **Total** | **891** | **891** | |

Rekonsiliasi: 61 + 42 + 182 + 271 + 6 + 42 + 287 = **891**.

## 6. Rumus gerbang

```
Denominator = atom komparabel yang best-usulan-nya berkelas
              {VERBATIM, VERBATIM_SEBAGIAN, TIDAK_BERUBAH}

Numerator (gate M2, target ≥0,90):
  VERBATIM            : status SAMA ketat (EKSAK/KANDUNGAN/MIRIP)
  VERBATIM_SEBAGIAN   : quote-fidelity (token coverage baseline ≥0,80)
  TIDAK_BERUBAH       : dianggap cocok bila baseline non-kosong

Metrik pendamping (wajib terbit, bukan gate):
  • strict whole-cell  = SAMA ketat atas seluruh denominator
  • USULAN_BARU        = jumlah/volume perubahan (bukan kegagalan)
  • coverage           = PLACEHOLDER + KOSONG (bukan denominator)
```

## 7. Baseline terukur (2026-10-17, master 825)

| Metrik | Nilai |
| :--- | ---: |
| Atom komparabel | 140 |
| Best-usulan `VERBATIM` | **41 atom** (semua SAMA ketat) |
| Best-usulan `VERBATIM_SEBAGIAN` | **33 atom** (32 `SAMA_SEBAGIAN`, 1 `SAMA_KANDUNGAN`) |
| Best-usulan `TIDAK_BERUBAH` | **1 atom** |
| Denominator gate M2 | **75 atom** (41 + 33 + 1) |
| Strict whole-cell | **42/75 = 56,0%** (gagal 0,90) |
| Quote-fidelity gate M2 | **75/75 = 100,0%** (lulus 0,90) |
| Jika 2 sel manual review gagal | **73/75 = 97,3%** (tetap lulus) |

**Manual review wajib:** `DAERAH-06-051` (23% token baseline hilang) dan `DAERAH-02-093` (23%).
Keduanya tetap di denominator sampai hasil review; bila terbukti tidak setia → `USULAN_BARU`/`BEDA`
sesuai temuan, dan skor dihitung ulang.

## 8. Aturan implementasi Fase 2

1. **Satu sumber klasifikasi.** Ekstrak logika klasifikasi menjadi fungsi bersama
   (mis. `classify_cell(...)`) dan pakai di `audit_atom_lampiran_uu23.py` **dan**
   `classify_kewenangan_sources.py`; jangan menduplikasi aturan.
2. Terapkan presedensi §2, termasuk carve-out `TIDAK_BERUBAH` sebelum placeholder.
3. Laporkan `%SAMA` **per kelas** dan **per tingkat**, denominator eksplisit, serta
   `USULAN_BARU` dan coverage terpisah.
4. **Pertahankan metrik lama** (30,7% / 54,3% / 140 atom) berdampingan sebagai pembanding.
5. Default **read-only**; tidak menulis kelas ke dataset.
6. Diff Fase 2 < 300 baris; `ruff` bersih; angka lama direproduksi identik.

## 9. Non-goals

- Tidak mengubah populasi 297 record / 492 atom.
- Tidak mengubah baseline PG (492 / 164-164-164).
- Tidak menormalisasi placeholder/kosong, tidak memperbaiki drift, tidak menyinkronkan JSON↔PG
  (itu TASK-206 Fase 2–4).
- Tidak menurunkan target 0,90 secara diam-diam.

## 10. Bukti reproduksi

```bash
cd /home/aseps/MCP
.venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 2
.venv/bin/python scripts/classify_kewenangan_sources.py
```

Angka §7 dihitung dari `run_phase1()` + `measure_conformance()` dengan presedensi §2
(cross-tab kelas × status; token coverage; carve-out C4).
