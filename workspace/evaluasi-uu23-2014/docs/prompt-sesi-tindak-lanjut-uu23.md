# Prompt Sesi Tindak Lanjut UU 23/2014

**Dibuat:** 2026-10-18
**Konteks:** Tindak lanjut TASK-220. Tiga prompt di bawah siap ditempel ke sesi baru.
**Urutan rekomendasi:** TASK-222 (Fase 0–2) → TASK-221 (Fase 0–1) → approval batch → TASK-223.

> **Catatan 2026-10-18 (pasca-TASK-222):** Prompt C di bawah sudah digantikan oleh
> [`prompt-sesi-223-katalog-resolver.md`](./prompt-sesi-223-katalog-resolver.md).
> Gunakan prompt baru tersebut; Prompt C tidak memuat kondisi pasca-apply dan
> 10 record `PERLU_DECISION_OWNER`.

---

## Prompt A — TASK-222 (rekomendasi sesi pertama)

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-222 (Remediasi 43 Record SALAH_SEGMENTASI).

## Baca dulu (urutan wajib, jangan mulai sebelum selesai)
1. tasks/04_backlog/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md
2. tasks/05_status_reports/TASK-222-status.md
3. workspace/evaluasi-uu23-2014/docs/sesi-222-remediasi-segmentasi.md
4. storage/reports/katalog_usulan_lampiran_uu23.json
5. storage/reports/gap_lampiran_uu23_keputusan.json
6. storage/reports/rekonsiliasi_gap_lampiran_uu23.json
7. storage/reports/matriks_komparasi_lampiran_uu23.json
8. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json

Setelah membaca, rekonsiliasi klaim brief dengan kondisi repo nyata (git log/status, jumlah record, artefak). Laporkan selisih sebelum bertindak.

## Kondisi awal (terverifikasi)
- Master: 787 record (444 BATANG_TUBUH, 274 LAMPIRAN_URUSAN, 69 KAJIAN_NARATIF).
- Baseline lampiran: 33 bidang (32 eksisting + 1 LINTAS), 164 sub-urusan.
- TASK-220 selesai: 274/274 record terpetakan/terklasifikasi; 164/164 sub berstatus.
- Katalog TASK-220: 43 record SALAH_SEGMENTASI = 28 bertarget + 15 tanpa target.
- Belum ada mutasi. Master/baseline/matriks terbit READ-ONLY sampai persetujuan eksplisit.
- Audit fragmen --strict: P1 0, P2 2, P3 37, exit 0.

## Keputusan yang sudah disetujui (jangan tanya lagi)
- D1: definisi gap STRICT; status ketiga TIDAK_RELEVAN tersedia (tetapi tidak dipakai di TASK-220).
- D2: keluaran temuan + catatan singkat per bidang.
- D3: katalog usulan baru READ-ONLY; belum perubahan skema.
- D4: keluaran markdown internal; tidak ada publikasi publik/HTML.
- Owner menyetujui rekomendasi TASK-220 dan memecah tindak lanjut menjadi TASK-221/222/223.

## Target sesi ini
1. Fase 0: susun manifest remediasi 43 baris (id, field lama, field baru, alasan, kutipan verbatim).
2. Fase 1: dry-run + validasi target + collision check + hitung delta coverage.
3. Fase 2: susun paket persetujuan owner.
JANGAN apply pada sesi ini kecuali owner memberi persetujuan eksplisit di dalam sesi.

## Fase & gate
- Fase 0: manifest 43/43 lengkap. Gate: 0 kosong, 0 record menggantung.
- Fase 1: dry-run 43/43 tervalidasi. Gate: 0 tabrakan, delta dilaporkan.
- Fase 2: paket persetujuan. Gate: persetujuan eksplisit owner.
- Fase 3 (hanya bila disetujui): backup → --apply → audit --strict P1=0 → rekon 787 → laporan sebelum/sesudah.

## Batasan keras
- Bahasa Indonesia untuk dokumen, komentar, dan commit.
- Tanpa sudo. Python lewat /home/aseps/MCP/.venv/bin/python.
- Hanya ubah field segmentasi: bidang_urusan, sub_bidang_urusan, bila perlu naskah_asli_ref/sub_urusan_baseline.
- Jangan menulis ulang bunyi_rekomendasi_saran/usulan_norma_baru.
- Jangan menyentuh record BATANG_TUBUH/KAJIAN_NARATIF.
- Mutasi wajib: backup bertimestamp → dry-run → --apply → persetujuan.
- Jangan mencampur dengan atomisasi TASK-221.
- Storage isolation: artefak/laporan → storage/reports/; skrip → workspace/evaluasi-uu23-2014/scripts/.

## Perintah yang tersedia
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint

## Definisi selesai sesi ini
- 43/43 record punya manifest + keputusan + bukti.
- 28/28 target tervalidasi; 15/15 record tanpa target berkeputusan eksplisit (BIARKAN/REKLASIFIKASI/PERLU_DECISION_OWNER).
- Dry-run diff dan delta coverage dilaporkan.
- Nol mutasi dataset sebelum persetujuan.
- Gate repo hijau; audit --strict P1=0.
```

---

## Prompt B — TASK-221 (setelah TASK-222 Fase 0–2)

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-221 (Atomisasi Hulu 41 Sub Prioritas).

## Baca dulu (urutan wajib)
1. tasks/04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md
2. tasks/05_status_reports/TASK-221-status.md
3. workspace/evaluasi-uu23-2014/docs/sesi-221-atomisasi-hulu.md
4. storage/reports/gap_lampiran_uu23.md
5. storage/reports/status_sub_urusan_uu23.json
6. storage/reports/gap_lampiran_uu23_bukti_hulu.json
7. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json
8. storage/reports/katalog_usulan_lampiran_uu23.json

Setelah membaca, rekonsiliasi klaim brief dengan kondisi repo nyata dan laporkan selisih sebelum bertindak.

## Kondisi awal (terverifikasi)
- 41 sub ADA_MASUKAN dengan bukti hulu, 0 record master.
- Prioritas 1: C (9 sub, matriks Kementerian PU) + I (4 sub, matriks Badan Pangan Nasional).
- Prioritas 2: N (2), H (6), R (6).
- Prioritas 3: X (3), F (2), B (2), O (1), W (1), AA (1), V (1), E (2), Q (1).
- Master 787; baseline 33/164; audit --strict P1=0.
- Belum ada mutasi.

## Target sesi ini
1. Fase 0: skema staging + validator + aturan ID/dedupe.
2. Fase 1: atomisasi pilot C + I (13 sub).
3. Bila waktu memungkinkan: lanjut Fase 2 (N + H + R) secara read-only.
JANGAN apply ke master pada sesi ini. Fase 5 hanya setelah persetujuan owner.

## Fase & gate
- Fase 0: skema + validator. Gate: tersedia; nol mutasi.
- Fase 1: C + I. Gate: 13/13 sub lengkap; 0 duplikat; kutipan verbatim cocok.
- Fase 2: N + H + R. Gate: 14/14 teratomisasi atau TIDAK_DAPAT_DIPECAH + alasan.
- Fase 3: X/F/B/O/W/AA/V/E/Q. Gate: 14/14 teratomisasi/beralasan.
- Fase 4: dry-run diff + paket intake. Gate: 41/41 akuntabel; owner setuju.
- Fase 5 (hanya bila disetujui): backup → --apply → audit P1=0 → rekon.

## Batasan keras
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- Fase 0–4 READ-ONLY; jangan menyentuh master.
- Setiap record wajib punya kutipan verbatim + dokumen + halaman + instansi + bidang + sub.
- Jangan mengarang teks. Bukti kolektif yang tidak bisa dipecah dicatat TIDAK_DAPAT_DIPECAH, bukan dipaksakan.
- Jangan membuat sub-urusan baru; itu scope TASK-223.
- Jangan menyentuh BATANG_TUBUH/KAJIAN_NARATIF.
- Storage isolation: staging/laporan → storage/; skrip → workspace/evaluasi-uu23-2014/scripts/.

## Perintah yang tersedia
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint

## Definisi selesai sesi ini
- Skema staging + validator tersedia.
- 13/13 sub C+I punya staging record lengkap dan unik.
- Laporan coverage pilot + daftar sub yang belum.
- Nol mutasi master/baseline/matriks.
- Gate repo hijau; audit --strict P1=0.
```

---

## Prompt C — TASK-223 (katalog + resolver)

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-223 (Katalog Usulan BARU & Perbaikan Resolver).

## Baca dulu (urutan wajib)
1. tasks/04_backlog/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md
2. tasks/05_status_reports/TASK-223-status.md
3. workspace/evaluasi-uu23-2014/docs/sesi-223-katalog-dan-resolver.md
4. storage/reports/katalog_usulan_lampiran_uu23.json
5. storage/reports/rekonsiliasi_gap_lampiran_uu23.json
6. storage/reports/status_sub_urusan_uu23.json
7. workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py
8. storage/reports/matriks_komparasi_lampiran_uu23.json

Setelah membaca, rekonsiliasi klaim brief dengan kondisi repo nyata dan laporkan selisih sebelum bertindak.

## Kondisi awal (terverifikasi)
- 30 kelompok BARU (32 record): 8 DIUSULKAN_PRIORITAS, 15 DIUSULKAN, 7 PARKING_LOT.
- 26 record VARIAN_NOMENKLATUR; 43 SALAH_SEGMENTASI (scope TASK-222).
- Tiga kelemahan resolver: sub-global lintas bidang, sub nama duplikat, belum multi-sub.
- Baseline 33/164; master 787; matriks terbit READ-ONLY.
- Belum ada perubahan skema/matriks.

## Target sesi ini
1. Fase 0: validasi 30 kelompok + disposisi final.
2. Fase 1: ringkasan 8 usulan prioritas.
3. Fase 2: patch resolver di branch terpisah + regression test 274 record.
4. Fase 3: dry-run matriks + diff; JANGAN menimpa matriks terbit tanpa persetujuan.

## Fase & gate
- Fase 0: 30/30 berdisposisi + alasan.
- Fase 1: 8/8 ringkasan prioritas.
- Fase 2: regression test lulus; record yang sudah benar tidak berubah.
- Fase 3: dry-run diff terdokumentasi; nol penimpaan tanpa approval.

## Batasan keras
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- Jangan mengubah baseline atau menambah sub ke Lampiran.
- Katalog BARU tetap READ-ONLY; belum perubahan skema.
- Patch generator di branch terpisah; jangan menimpa matriks terbit tanpa gate.
- Setiap usulan wajib punya kutipan verbatim + instansi + bidang induk.
- Storage isolation: laporan → storage/reports/; skrip → workspace/evaluasi-uu23-2014/scripts/.

## Perintah yang tersedia
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint

## Definisi selesai sesi ini
- 30/30 kelompok berdisposisi final + alasan.
- 8/8 ringkasan prioritas tersedia.
- Patch resolver lulus regression test dan tidak mengubah record yang sudah benar.
- Dry-run diff matriks terdokumentasi.
- Nol perubahan skema/publikasi; gate repo hijau.
```

---

## Catatan penggunaan

- Paste satu prompt per sesi; jangan menggabungkan TASK-222 apply dan TASK-221 apply dalam satu batch.
- Untuk sesi yang hanya ingin analisis, gunakan Prompt B atau C dan berhenti sebelum fase mutasi.
- Semua prompt mengasumsikan artefak TASK-220 sudah ada di `storage/reports/`.
- Bila owner ingin langsung menyetujui apply di sesi yang sama, tambahkan kalimat: "Owner menyetujui apply batch ini" dan tetap jalankan backup + dry-run + audit.
