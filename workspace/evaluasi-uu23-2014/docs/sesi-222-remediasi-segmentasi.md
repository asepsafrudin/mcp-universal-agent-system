# Sesi TASK-222 — Remediasi 43 Record `SALAH_SEGMENTASI`

**Tanggal disiapkan:** 2026-10-18
**Task:** `tasks/04_backlog/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md`
**Sifat:** Tindak lanjut TASK-220. Fase 0–2 read-only; Fase 3 mutasi setelah persetujuan.

---

## 0. Baca dulu (urutan wajib)

1. `tasks/04_backlog/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md`
2. `tasks/05_status_reports/TASK-222-status.md`
3. `storage/reports/katalog_usulan_lampiran_uu23.json` — 28 bertarget + 15 tanpa target
4. `storage/reports/gap_lampiran_uu23_keputusan.json` — alasan + kutipan per record
5. `storage/reports/rekonsiliasi_gap_lampiran_uu23.json` — tampilan tiga sudut pandang
6. `storage/reports/matriks_komparasi_lampiran_uu23.json` — baseline target
7. `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` — record target (read-only)

## 1. Kondisi awal

- 43 record `SALAH_SEGMENTASI`: 28 dapat dikoreksi ke sub baseline; 15 tanpa target (field terpotong, label tingkat bidang, meta restrukturisasi).
- Belum ada mutasi.
- Katalog dan overlay keputusan sudah tervalidasi kutipannya.

## 2. Fase dan gate

| Fase | Isi | Gate |
| :--- | :--- | :--- |
| 0 | Manifest 43 baris: id, field lama, field baru, alasan, kutipan | 43/43 lengkap |
| 1 | Dry-run + validasi target + collision check + delta | 0 tabrakan; delta dilaporkan |
| 2 | Paket persetujuan owner | Persetujuan eksplisit |
| 3 | Backup + apply + audit + laporan | 28 koreksi; 15 keputusan; P1=0; 787 |

## 3. Batasan keras

- Tanpa `sudo`; Python lewat `.venv/bin/python`.
- Hanya ubah field segmentasi: `bidang_urusan`, `sub_bidang_urusan`, bila perlu `naskah_asli_ref`/`sub_urusan_baseline`.
- Jangan menulis ulang `bunyi_rekomendasi_saran`/`usulan_norma_baru`.
- Jangan menyentuh `BATANG_TUBUH`/`KAJIAN_NARATIF`.
- Mutasi wajib: backup → dry-run → `--apply` → persetujuan.
- Jangan mencampur dengan atomisasi TASK-221.

## 4. Perintah kerja

```bash
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint
```

## 5. Definisi selesai

- 43/43 record punya keputusan + bukti; 0 menggantung.
- 28 koreksi terpasang; 15 record berkeputusan eksplisit.
- Tidak ada teks rekomendasi/norma yang berubah.
- Backup tersedia; audit P1=0; rekon 787.
- Laporan sebelum/sesudah per record.
