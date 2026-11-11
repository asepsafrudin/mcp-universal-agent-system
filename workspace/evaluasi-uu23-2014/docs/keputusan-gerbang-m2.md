# Keputusan Gerbang M2 — Konformansi Atomik Lampiran UU 23/2014

> **Status:** **FINAL** (TASK-207 Fase 3, 2026-10-17). Read-only — tidak ada mutasi dataset.
> **Dasar:** keputusan pemilik **#20** (scope P-A + metrik M2), definisi kelas
> [`definisi-metrik-gerbang-3-kelas.md`](definisi-metrik-gerbang-3-kelas.md), dan bukti eksekusi
> Fase 1–2 TASK-207. Handoff: [`sesi-task-207-redefinisi-metrik.md`](sesi-task-207-redefinisi-metrik.md).

## 1. Keputusan

**GO — gate M2 LULUS.**

`%SAMA` gerbang dihitung hanya atas atom komparabel yang *best-usulan*-nya berkelas
`VERBATIM`, `VERBATIM_SEBAGIAN`, atau `TIDAK_BERUBAH`. Dengan target ≥0,90:

| Metrik | Nilai | Status |
| :--- | ---: | :--- |
| Denominator gerbang | **75 atom** (`VERBATIM` 41 + `VERBATIM_SEBAGIAN` 33 + `TIDAK_BERUBAH` 1) | — |
| **Quote-fidelity (gate M2)** | **100,0%** (75/75) | **LULUS** (≥0,90) |
| Strict whole-cell (pendamping) | **56,0%** (42/75) | dilaporkan, bukan gate |
| Skenario terburuk tinjauan manual | **97,3%** (73/75) | tetap LULUS |

Keputusan ini **tidak** menurunkan target 0,90 dan **tidak** memindahkan sel tak-konforman
keluar denominator: 75 atom adalah himpunan komparabel berkelas setia, dan metrik lama
(30,7% / 54,3% / 140 atom) tetap terbit berdampingan sebagai pembanding.

## 2. Bukti kunci

| Bukti | Nilai |
| :--- | ---: |
| Klasifikasi sel aditif | **891/891** — `VERBATIM` 61 · `VERBATIM_SEBAGIAN` 42 · `TIDAK_BERUBAH` 6 · `USULAN_BARU` 453 · `COVERAGE` 329 |
| Rekonsiliasi peta | **891 = 61+42+182+271+6+42+287** (identik Fase 1) |
| Regresi metrik lama | **30,7%** (43/140) ketat · **54,3%** (76/140) longgar · **140** atom komparabel |
| Regresi klasifikasi lama | 61/42/271/182/48/287 · proyeksi **140 → 74 / 56,8%** |
| `USULAN_BARU` (metrik perubahan) | 140 atom · 453 sel (62 komparabel) |
| Coverage-only | 275 atom · 329 sel (`KOSONG` 287 · `PLACEHOLDER` 42) |
| Drift | 4 (tidak berubah dari TASK-205) |
| Mismatch JSON↔PG | 11 (tidak berubah; di luar scope TASK-207) |

**Snapshot beku (2026-10-17):**

| Berkas | SHA-256 |
| :--- | :--- |
| `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` | `1992b9cafd3f98e6ea20efe80983ac7d64e8dc8ba3dd61498d0b04c144d85363` |
| `storage/reports/matriks_komparasi_lampiran_uu23.json` | `27ea2b4cd06e2a23f0e8bd8c5261bb206f3ac0b5d928d27ad35f3d8729e913b1` |

## 3. Syarat & batasan yang mengikat

1. **Tinjauan manual wajib** atas `DAERAH-06-051` dan `DAERAH-02-093` sebelum model komparasi
   dibangun. Keduanya tetap di denominator sampai hasil tinjauan; skenario terburuk (keduanya
   dinilai tidak setia) tetap memberi **97,3% ≥ 0,90**, sehingga tidak membatalkan keputusan.
2. **Strict whole-cell 56,0% tidak boleh diklaim sebagai kesetiaan verbatim.** Angka itu adalah
   metrik pendamping; yang menjadi gate adalah quote-fidelity.
3. **`USULAN_BARU` adalah metrik perubahan**, bukan kegagalan. Tambahan di dalam
   `VERBATIM_SEBAGIAN` (rata-rata 29,4 token) dilaporkan terpisah.
4. **Kelas tidak disimpan ke dataset** (keputusan C5). Bila kelak disimpan: `.bak` + dry-run +
   `--apply` + persetujuan eksplisit pemilik.
5. Populasi gerbang tetap **297 record `LAMPIRAN_URUSAN` / 492 atom**; baseline PG tetap
   **492 · 164/164/164**.

## 4. Konsekuensi

- **Tahanan Fase 5 TASK-206 DILEPAS** — Fase 5 boleh dijalankan dengan metrik M2.
- Remediasi Fase 2–4 TASK-206 (placeholder, drift, sinkronisasi JSON↔PG) **tetap diperlukan**
  untuk higiene data, tetapi **bukan penghalang gate** M2.
- Setelah Fase 5 selesai, usulan task implementasi model komparasi 3-tingkat dapat diajukan;
  klaim kesetiaan model wajib memakai kerangka 3 kelas ini.

## 5. Reproduksi

```bash
cd /home/aseps/MCP
.venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 3
.venv/bin/python scripts/classify_kewenangan_sources.py
```

Artefak: `storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}` (memuat tabel
sebelum/sesudah) dan `storage/reports/klasifikasi_sumber_kewenangan_uu23.{json,md}`.

---

*Keputusan dieksekusi oleh agen TASK-207 Fase 3 atas mandat keputusan pemilik #20.*
