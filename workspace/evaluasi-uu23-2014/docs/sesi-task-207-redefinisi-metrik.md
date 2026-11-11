# Sesi TASK-207 — Redefinisi Metrik Gerbang Konformansi (3 Kelas)

> **Status:** **SELESAI** (Fase 1–3, 2026-10-17) — definisi & peta kelas terkunci di
> [`docs/definisi-metrik-gerbang-3-kelas.md`](definisi-metrik-gerbang-3-kelas.md);
> pelaporan 3 kelas + regresi metrik lama sudah diimplementasikan; keputusan gate ada di
> [`keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md) (**GO**; tahanan Fase 5 TASK-206 dilepas).
> **Baca ini lebih dulu** sebelum menyentuh `scripts/audit_atom_lampiran_uu23.py`.

## 1. Kesimpulan kajian — mengapa masih dibutuhkan

| # | Pertanyaan | Bukti (terverifikasi 2026-10-17) | Kesimpulan |
| :-: | :--- | :--- | :--- |
| 1 | Apakah metrik 3 kelas sudah diimplementasikan? | `scripts/audit_atom_lampiran_uu23.py` **masih** hanya memakai `SAMA_EKSAK/KANDUNGAN/MIRIP/SEBAGIAN` + `BEDA`; tidak ada `VERBATIM`/`TIDAK_BERUBAH`/`USULAN_BARU` | **Belum** |
| 2 | Apakah keputusan #20 masih berlaku? | `docs/keputusan.md` #20 = **P-A + M2**; `docs/pertimbangan-gerbang-ketat.md` berstatus **DIPUTUSKAN**; tidak ada keputusan pembatalan | **Ya** |
| 3 | Apakah gerbang lama masih deadlock? | Re-run `--phase 2`: **30,7% ketat** (43/140) · **54,3% longgar** · proyeksi re-label **56,8%** vs target **0,90** | **Ya** |
| 4 | Apakah perubahan dataset #27/#28 mengubah populasi gerbang? | `LAMPIRAN_URUSAN` tetap **297 record / 492 atom**; klasifikasi tetap **891 sel** (61/42/271/182/48/287) | **Tidak** |
| 5 | Apakah ada task lain yang menggantikannya? | TASK-206 Fase 1 hanya **merekomendasikan** metrik baru; TASK-206 Fase 5 **ditahan** menunggu TASK-207 | **Tidak** |

**Kesimpulan:** TASK-207 tetap **prasyarat** Fase 5 TASK-206. Yang berubah hanyalah angka dataset
(master 837 → 825), **bukan** populasi gerbang atau kelas sel.

## 2. Perubahan konteks sejak task dibuat (2026-10-16 → 2026-10-17)

| Item | Saat task dibuat | Sekarang | Dampak ke TASK-207 |
| :--- | :--- | :--- | :--- |
| Master | 837 record | **825** (#27) | Tidak langsung — populasi gerbang sama |
| Target | 454 / 297 / 86 | **445 / 297 / 83** | `LAMPIRAN_URUSAN` **tetap 297** |
| Duplikat | 14 record | **0** (#27) | Tidak ada record LAMPIRAN yang dihapus |
| Arah pindah | — | **11 `RELOKASI`** (#28) | 1 record LAMPIRAN (`DAERAH-06-112`); teks sel tidak berubah |
| Klasifikasi sel | 61/42/271/182/48/287 | **identik** (re-run 2026-10-17 16:20) | Mapping lama tetap valid |
| TASK-206 Fase 1 | baru selesai | artefak lengkap; **checklist task belum ditandai** | Jangan bangun ulang; pakai artefak |

> **Catatan papan task:** status report TASK-206 masih menulis Fase 1 `0/2`, padahal artefak
> `classify_kewenangan_sources.py` + laporannya sudah ada dan angka di atas tereproduksi. Sesi
> TASK-207 **tidak perlu** menunggu koreksi papan; gunakan artefak sebagai bukti.

## 3. Angka terverifikasi (read-only, 2026-10-17)

```bash
cd /home/aseps/MCP
.venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 2   # menulis laporan JSON, dataset tidak disentuh
.venv/bin/python scripts/classify_kewenangan_sources.py          # menulis 2 laporan klasifikasi
```

| Metrik | Nilai |
| :--- | ---: |
| Record `LAMPIRAN_URUSAN` | **297** |
| Atom (unit analisis) | **492** |
| Terpetakan ke sub-urusan resmi | **181** |
| Tidak terpetakan (sub-urusan baru) | **116** |
| Atom komparabel (metrik lama) | **140** |
| Konformansi ketat / longgar | **30,7%** (43/140) · **54,3%** (76/140) |
| Level drift | **4** (2 kab→prov, 2 prov→kab) |
| Mismatch JSON↔PG | **11** |
| Sel `kewenangan_*` | **891** (297×3) |
| Kelas sel | `KUTIPAN_VERBATIM` 61 · `KUTIPAN_SEBAGIAN` 42 · `RUMUSAN_USULAN` 271 · `TANPA_BASELINE` 182 · `PLACEHOLDER` 48 · `KOSONG` 287 |
| Proyeksi re-label (uji "lulus kosmetik") | 140 → **74 atom**, ketat **56,8%** |

## 4. Keputusan yang harus diambil di awal sesi (C1–C5)

| # | Pertanyaan | Opsi | Status / rekomendasi |
| :-: | :--- | :--- | :--- |
| **C1** | `KUTIPAN_SEBAGIAN` (42 sel) masuk kelas apa? | (a) `VERBATIM` dengan sub-metrik `SEBAGIAN` · (b) `USULAN_BARU` | **DISETUJUI (a)** — `VERBATIM_SEBAGIAN`; denominator tetap, tambahan dilaporkan terpisah (§4.1) |
| **C2** | `TANPA_BASELINE` (182 sel) masuk kelas apa? | (a) `USULAN_BARU` · (b) dikeluarkan total | **DISETUJUI (a)** — sub-urusan baru tidak punya baseline; dinilai sebagai perubahan, bukan galat |
| **C3** | `PLACEHOLDER` (48) & `KOSONG` (287) | (a) coverage-only, keluar dari denominator · (b) `TIDAK_BERUBAH` | **DISETUJUI (a)** — coverage-only; **tidak** diduplikasi ke kelas lain, tidak masuk denominator |
| **C4** | Sumber label `TIDAK_BERUBAH` | (a) record `tipe_perubahan = TETAP_DIPERTAHANKAN` + penanda teks ("tetap", "tidak berubah") · (b) hanya tipe record | **DIFINALKAN (a)** — carve-out **6 sel** dari `PLACEHOLDER`; sel generik tetap coverage-only |
| **C5** | Apakah kelas disimpan ke dataset? | (a) tidak (default) · (b) field baru | **DIFINALKAN (a)** — kelas hidup di laporan |

### 4.1 Analisis C1 — `KUTIPAN_SEBAGIAN` (data 2026-10-17)

**Metode:** cross-tab kelas sel × status audit atom; hitung token baseline yang hilang/bertambah;
uji heuristik level drift pada 33 atom yang memakai sel ini sebagai *best usulan*.
(Skrip analisis read-only; angka dapat direproduksi dari `run_phase1` + `measure_conformance`.)

**Fakta:**

| Fakta | Nilai |
| :--- | ---: |
| Sel `KUTIPAN_SEBAGIAN` | **42** (pusat 17 · provinsi 17 · kab/kota 8) |
| Menjadi *best usulan* untuk atom komparabel | **33** (pusat 15 · provinsi 11 · kab/kota 7) |
| Status atom | **32 `SAMA_SEBAGIAN`** · 1 `SAMA_KANDUNGAN` · **0 `BEDA`** |
| Rata-rata token baseline hilang | **1,9 token** |
| Rata-rata token tambahan | **29,4 token** |
| Sel dengan baseline hilang >20% | **2 / 33** (maks. 23%: `DAERAH-06-051`, `DAERAH-02-093`) |
| Terdeteksi drift tingkat (heuristik) | **0 / 33** |

**Interpretasi:** kelas ini **dominan “kutipan baseline + tambahan”**, bukan formulasi bebas.
Contoh: `KL-19-002` mengutip butir a–f lalu menambah “Desain Besar Olahraga Nasional”;
`DAERAH-04-027` menggabungkan beberapa butir baseline (tokcov 1,0; skor string rendah karena panjang).

**Dampak skor (C1 terisolasi; C2/C3 sudah disetujui):**

| Opsi | Denominator | SAMA | Skor | Catatan |
| :--- | ---: | ---: | ---: | :--- |
| (a) `VERBATIM`, **strict whole-cell** | 74 | 42 | **56,8%** | gate **gagal** 0,90; jujur, tetapi menghukum tambahan |
| (a) `VERBATIM`, **quote-fidelity** (tokcov ≥0,80) | 74 | 74 | **100%** | denominator tetap; menilai bagian kutipan, tambahan dilaporkan terpisah |
| (b) `USULAN_BARU` (keluar denominator) | 41 | 41 | **100%** | **lulus kosmetik**: 33 atom problematik dikeluarkan |

**Rekomendasi (DISETUJUI 2026-10-17): C1 = (a) `VERBATIM` dengan sub-kelas `VERBATIM_SEBAGIAN`.**
- Denominator tetap **74**; **jangan** pindahkan 33 atom ke `USULAN_BARU` — itu persis “lulus kosmetik”
  yang diperingatkan laporan klasifikasi §5.
- Sajikan **dua metrik berdampingan**: `strict whole-cell` (56,8%) dan `quote-fidelity` (100%).
- Gate M2 memakai **quote-fidelity** (target 0,90), dengan syarat: 2 sel >20% hilang
  (`DAERAH-06-051`, `DAERAH-02-093`) **wajib tinjauan manual**; bila keduanya gagal → 72/74 = **97,3%**.
- Tambahan (rata-rata 29,4 token) dilaporkan sebagai volume `USULAN_BARU` di dalam sel, bukan kegagalan
  kesetiaan.
- Bila pemilik memilih **strict whole-cell**, terima **NO-GO 56,8%** dan rencanakan normalisasi/pemotongan
  kutipan sebelum model dibangun.

**Alasan menolak (b) `USULAN_BARU`:** 32/33 atom sudah `SAMA_SEBAGIAN`; rata-rata hanya 1,9 token
baseline hilang; 0 drift. Memindahkannya ke `USULAN_BARU` akan menaikkan skor dari 56,8% ke 100%
**hanya dengan mengeluarkan sel yang dipermasalahkan** — bukan menambah kebenaran.

> **Catatan pasca-C4:** setelah carve-out `TIDAK_BERUBAH` (6 sel, 1 atom), denominator final menjadi
> **75 atom**; strict **42/75 = 56,0%**, quote-fidelity **75/75 = 100,0%**. Angka 74/56,8% di atas
> adalah simulasi C1 terisolasi sebelum C4.

## 5. Peta kelas lama → kelas gerbang (aditif; total wajib 891)

| Kelas lama | Jumlah | Kelas gerbang usulan | Masuk denominator? |
| :--- | ---: | :--- | :---: |
| `KUTIPAN_VERBATIM` | 61 | `VERBATIM` | **Ya** |
| `KUTIPAN_SEBAGIAN` | 42 | `VERBATIM_SEBAGIAN` — **C1 disetujui** | **Ya** |
| `RUMUSAN_USULAN` | 271 | `USULAN_BARU` | Tidak |
| `TANPA_BASELINE` | 182 | `USULAN_BARU` — **C2 disetujui** | Tidak |
| `PLACEHOLDER` | 48 | **6** `TIDAK_BERUBAH` (C4) + **42** coverage-only (C3) | 6 ya; 42 tidak |
| `KOSONG` | 287 | coverage-only — **C3 disetujui** | Tidak |
| **Total** | **891** | | |

**`TIDAK_BERUBAH` adalah kelas turunan, bukan kelas lama.** Enam record LAMPIRAN bertipe
`TETAP_DIPERTAHANKAN` memiliki 18 sel, tetapi hanya **6 sel** yang merupakan penegasan eksplisit
“Tidak berubah” (`DAERAH-08-089` & `DAERAH-08-090`, 3 tingkat masing-masing). Keenam sel itu
**dikeluarkan dari `PLACEHOLDER`** (48 → 42), bukan diduplikasi. Sisa 12 sel mengikuti kelasnya
sendiri: 2 `KUTIPAN_SEBAGIAN` (`02-096/097` pusat), 4 `RUMUSAN_USULAN` (`02-099` + provinsi
`02-096/097`), 3 `KOSONG` (`08-176`), 3 `PLACEHOLDER` generik.

> **Gate Fase 1 wajib membuktikan:** 61+42+271+182+6+42+287 = **891**; tidak ada sel hilang;
> selisih apa pun = gagal gate.

## 6. Rencana fase (dari TASK-207, diperbarui)

### Fase 1 — Definisi + pemetaan (read-only) — SELESAI 2026-10-17
- ✅ C1–C5 ditetapkan; definisi lengkap di [`definisi-metrik-gerbang-3-kelas.md`](definisi-metrik-gerbang-3-kelas.md).
- ✅ Tabel pemetaan aditif: **891 = 61+42+182+271+6+42+287**.
- ✅ Gate denominator baseline **75 atom**; quote-fidelity **100,0%**; strict **56,0%**.
- **Gate:** total 891 utuh; C1–C5 eksplisit; tanpa mutasi dataset. **LULUS.**

### Fase 2 — Implementasi pelaporan (read-only terhadap dataset) — SELESAI 2026-10-17
- ✅ `classify_cell()` menjadi **sumber tunggal** presedensi §2 dan dipakai
  `audit_atom_lampiran_uu23.py` **dan** `classify_kewenangan_sources.py`.
- ✅ Pelaporan `%SAMA` per kelas & per tingkat, denominator eksplisit, `USULAN_BARU` dan coverage terpisah.
- ✅ **Metrik lama dipertahankan** berdampingan (30,7% / 54,3% / 140 atom) dan direproduksi identik.
- **Hasil:** klasifikasi sel **891/891** = `VERBATIM` 61 + `VERBATIM_SEBAGIAN` 42 + `TIDAK_BERUBAH` 6 +
  `USULAN_BARU` 453 + `COVERAGE` 329 · denominator **75 atom** · quote-fidelity **100,0%** (75/75) ·
  strict whole-cell **56,0%** (42/75) · `USULAN_BARU` 140 atom/453 sel · coverage 275 atom/329 sel.
- **Gate:** `ruff` bersih; skrip jalan; kedua metrik terbit; angka lama identik. **LULUS.**

### Fase 3 — Laporan + keputusan — SELESAI 2026-10-17
- ✅ Laporan baru terbit dengan tabel **sebelum/sesudah** (`storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}`).
- ✅ Keputusan tertulis: [`keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md) — **GO**
  (quote-fidelity 100,0%; skenario terburuk 97,3%); dicatat sebagai keputusan **#29**.
- ✅ **Tahanan Fase 5 TASK-206 dilepas**; TASK-207 ditutup.
- **Gate:** laporan + keputusan; Fase 5 dapat dimulai. **LULUS.**

## 7. Alat & artefak (jangan bangun ulang)

| Artefak | Fungsi |
| :--- | :--- |
| `scripts/audit_atom_lampiran_uu23.py` | gerbang audit `--phase 1\|2\|3`; `run_phase1()` → `ctx` (`rec_map`, `unmapped`, `atoms`, `cell`, `lampiran_records`, …) |
| `scripts/classify_kewenangan_sources.py` | klasifikasi 6 kelas + `kelas_x_tipe_perubahan`; menulis laporan (bukan dataset) |
| `storage/reports/klasifikasi_sumber_kewenangan_uu23.{json,md}` | sebaran kelas, proyeksi 56,8%, rekomendasi 3 kelas |
| `storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}` | baseline metrik lama |
| `docs/pertimbangan-gerbang-ketat.md` | dasar keputusan P-A + M2 |
| `config/schemas/sarmak_atomik.schema.json` | skema; field kelas **tidak** diperlukan untuk default |

## 8. Guardrail

- Default **read-only** terhadap dataset; kelas hidup di laporan.
- Bila kelak menyimpan kelas ke dataset: `.bak` + dry-run + `--apply` + **persetujuan eksplisit**.
- Jangan mengubah populasi gerbang (297 record / 492 atom) atau baseline PG (492 / 164-164-164).
- Jangan menghapus metrik lama; keduanya harus tampil berdampingan.
- Interpreter `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`); proyek tidak dilacak git.
- Gate repo: `make gate` (atau minimal `make tasks-check` + `make lint` + `pytest`).

## 9. Bukti yang harus dikutip saat sesi selesai

1. Tabel pemetaan dengan total **891 = 891** dan keputusan C1–C5 tertulis.
2. Output `--phase 2` **sebelum** dan **sesudah** (metrik lama identik; metrik baru muncul).
3. `%SAMA` per kelas & per tingkat; denominator gerbang eksplisit; `USULAN_BARU` terpisah.
4. `ruff` bersih + `make gate` hijau.
5. Keputusan go/no-go + status TASK-206 Fase 5 (dilepas/ditahan).

## 10. Risiko

| Risiko | Mitigasi |
| :--- | :--- |
| "Lulus kosmetik" (memindahkan sel keluar denominator) | Metrik lama tetap terbit; mapping C1–C5 eksplisit; total 891 diuji |
| `TIDAK_BERUBAH` diisi dari placeholder | C4(a): hanya sel non-placeholder/non-kosong; laporkan jumlah |
| Metrik baru tetap gagal 0,90 | Fase 3 menulis blokir terukur; jangan menurunkan target diam-diam |
| Perubahan dataset berikutnya menggeser angka | Bekukan hash master + snapshot saat mulai; catat di laporan |
| Tumpang tindih dengan TASK-206 Fase 2–4 | TASK-207 hanya metrik/pelaporan; remediasi data tetap di TASK-206 |

## 11. Titik mulai

```bash
cd /home/aseps/MCP
.venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 2 | tee /tmp/task207-before.txt
.venv/bin/python scripts/classify_kewenangan_sources.py
# lalu baca §4–§5 dokumen ini, tetapkan C1–C5, dan mulai Fase 1.
```
