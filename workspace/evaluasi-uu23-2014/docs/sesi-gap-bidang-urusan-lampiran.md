# Sesi Baru — Gap Bidang/Sub-Urusan Lampiran UU 23/2014 & Usulan Urusan Baru

**Tanggal disiapkan:** 2026-10-18
**Task:** `tasks/04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md`
**Sifat:** Fase 0 selesai (read-only). **D1–D4 disetujui 2026-10-18** — mulai dari Fase 1.

---

## 0. Baca dulu (urutan wajib)

1. `tasks/04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md` — ruang lingkup & fase
2. `tasks/05_status_reports/TASK-220-status.md` — status ringkas
3. `storage/reports/gap_lampiran_uu23.json` — inventaris Fase 0
4. `storage/reports/matriks_komparasi_lampiran_uu23.json` — baseline 33 bidang/164 sub-urusan
5. `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` — 274 record lampiran
6. `storage/reports/audit-fragmen-lanjutan.md` §10 — kondisi dataset pasca-TASK-219 (787 record)

---

## 1. Kondisi awal (fakta Fase 0)

| Item | Nilai |
| :--- | ---: |
| Bidang baseline | **33** (32 eksisting + 1 `LINTAS URUSAN/…`) |
| Sub-urusan baseline | **164** |
| Record `LAMPIRAN_URUSAN` | **274** |
| — `LAMPIRAN_VALID` | 181 |
| — `USULAN_SUB_BARU` | 44 |
| — `REVIEW` | 49 |
| Record terpetakan (exact+fuzzy) | **152** |
| Record tidak terpetakan | **122** |
| Sub-urusan tanpa record | **75** |
| Bidang tanpa record | **7** |
| Nama bidang di luar baseline | **11** |

Bidang tanpa record: Ketenteraman & Ketertiban Umum, Pemberdayaan Perempuan &
Pelindungan Anak, Pangan, Koperasi/UKM, Penanaman Modal, Kepemudaan & Olahraga,
Persandian.

> Angka 75/122 adalah **batas atas**, bukan kesimpulan. Pipeline lama menyebut 181 valid;
> pencocokan nama hanya 152. Selisih inilah yang harus direkonsiliasi.

---

## 2. Pertanyaan yang harus dijawab

1. Sub-urusan mana yang **benar-benar** tidak punya masukan (bukan karena salah nama)?
2. Apakah 7 bidang kosong itu nyata, atau masukannya tersegmentasi ke bidang lain?
3. Usulan mana yang **benar-benar baru** (bidang/sub-urusan yang belum ada di lampiran)?
4. Dari yang baru: mana yang layak diusulkan, mana varian nomenklatur, mana cacat segmentasi?

---

## 3. Fase kerja (bergate)

| Fase | Isi | Gate |
| :--- | :--- | :--- |
| 1 | Rekonsiliasi `kelas_lampiran` vs pencocokan nama vs resolver baseline | Tabel 274 record konsisten + daftar konflik |
| 2 | Verifikasi gap 164/164 (cek hulu, uji sampel, 7 bidang kosong) | 164/164 berstatus + bukti |
| 3 | Katalog usulan baru (`BARU`/`VARIAN`/`SALAH_SEGMENTASI`) | Setiap usulan berstatus + kutipan |
| 4 | Laporan + decision paper | Disetujui owner |

---

## 4. Keputusan (DISETUJUI)

- **D1 = strict + `TIDAK_RELEVAN`** — gap hanya bila nol record setelah verifikasi manual.
- **D2 = temuan + catatan singkat per bidang** — tanpa naskah kebijakan penuh.
- **D3 = katalog usulan baru read-only** — belum dijadikan perubahan skema.
- **D4 = markdown internal** — tidak ada publikasi kanal publik/HTML.

Tidak ada pertanyaan terbuka. Mulai langsung dari Fase 1.

---

## 5. Perintah kerja

```bash
cd /home/aseps/MCP

# inventaris ulang (read-only, aman dijalankan kapan saja)
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/inventory_gap_lampiran.py

# gate task
make tasks-check && make lint

# audit integritas dataset (harus tetap P1=0)
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
```

---

## 6. Basis data yang tidak boleh berubah tanpa persetujuan

- `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (787 record)
- `storage/reports/matriks_komparasi_lampiran_uu23.json` (baseline)
- Matriks terbit + `public/assets/*`

Semua mutasi wajib: backup + dry-run + `--apply` + persetujuan eksplisit.
