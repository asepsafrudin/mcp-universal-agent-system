# Prompt Siap Tempel — Sesi TASK-218

> Salin blok di bawah ini ke sesi baru Command Code.

```text
Lanjutkan proyek Evaluasi UU 23/2014 di /home/aseps/MCP.

KONTEKS
- TASK-216 Fase 5 dan TASK-217 Fase 4 sudah SELESAI.
- Matriks 802 record sudah TERBIT (public/assets + arsip, HTTP 200, PII 0).
- Master 802 record; KL-28 bersih 7 record (030–036); 99/99 Jatim (147 kemunculan).
- Jangan mengubah/mempublikasikan ulang matriks kecuali lewat gate dan backup.

TUGAS SESI INI
TASK-218 — analisis & pemetaan 242 record Bagian III (Apendiks Residu) matriks redline
untuk menentukan pemetaan ke pasal/ayat UU 23/2014 atau disposisi resmi lain.

BACA DULU (urutan ini)
1. workspace/evaluasi-uu23-2014/docs/sesi-analisis-residu-bagian-iii.md
2. tasks/02_completed/TASK-218-analisis-pemetaan-residu-bagian-iii.md
3. tasks/05_status_reports/TASK-218-status.md
4. workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.json
5. workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv
6. storage/reports/matriks_komparasi_residu_v4.json

ANCHOR ARSIP
http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html#bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal

INVENTARIS AWAL (read-only)
- Total 242 record BATANG_TUBUH.
- P1 EXPLICIT_PASAL 13; P2 BAB_ONLY 77; P3 NO_LOCUS 103; P4 NO_OP 49.
- 29 record tanpa rujukan_pasal.
- CSV sudah berisi kolom id_usulan, dokumen_sumber, rujukan_pasal, bab_label,
  pasal_dalam_teks, klasifikasi_awal, prioritas, ringkas_usulan, status_triage, catatan.

LANGKAH
1. Ajukan keputusan D1–D5 dan TUNGGU jawaban sebelum mutasi:
   D1 granularitas: Pasal / Pasal+ayat / Pasal+naskah_asli_ref.
      Rekomendasi: Pasal + ayat bila eksplisit; fallback Pasal.
   D2 49 no-op: tetap di residu / subbagian "Tetap Dipertahankan" / keluarkan.
      Rekomendasi: tetap di residu dengan label NO_OP.
   D3 multi-target: satu pasal utama + pasal_terkait / pecah record.
      Rekomendasi: satu utama + daftar terkait.
   D4 out-of-scope: tetap residu berlabel / apendiks "di luar UU 23".
      Rekomendasi: tetap residu + label alasan.
   D5 publikasi: langsung setelah Gate 3 / tahan sampai Gate 4 + sign-off.
      Rekomendasi: tahan sampai Gate 4 + sign-off pemilik.

2. Setelah D1–D5: Fase 1 triase P1 (13) + P2 (77).
   - Verifikasi nomor pasal terhadap storage/reports/uu23_2014_naskah_asli.json.
   - Setiap mapping wajib punya kutipan record + kutipan baseline + confidence
     HIGH/MEDIUM/LOW. Multi-target isi pasal_terkait.
   - LOW/ambiguous jangan dipaksa.

3. Fase 2: triase P3 (103) + P4 (49); target 242/242 berdisposisi
   (MAPPED_PASAL / MAPPED_BAB / NO_OP / OUT_OF_SCOPE / AMBIGUOUS).

4. Fase 3: patch hanya record yang disetujui (rujukan_pasal / naskah_asli_ref /
   substansi_sumber). Jangan ubah target_uu23 atau 560 record lain.
   Regenerasi residu + matriks; lint master/skema/batch; diff per record;
   pastikan 99/99 Jatim dan PII 0.

5. Fase 4: backup bertimestamp, publish public/assets + arsip, segarkan checklist
   html_line, verifikasi HTTP 200 / arsip=public / PII 0. Publikasi hanya setelah
   Gate 4 dan persetujuan pemilik.

GUARDRAIL
- Read-only sampai D1–D5 dijawab.
- Jangan menyentuh record di luar 242 residu.
- Jangan mengubah target_uu23 (semua sudah BATANG_TUBUH).
- Backup sebelum patch; tanpa sudo; artefak ke storage/.
- Jangan publikasikan tanpa gate.

DELIVERABLE
- task-218-triage.csv (inventaris terisi disposisi/pasal/confidence).
- task-218-mapping.json (id → pasal/ayat + bukti + confidence).
- task-218-diff.json + laporan Fase 3/4.
- Matriks + arsip terbaru hanya setelah Gate 4.

MULAI DENGAN: membaca 6 berkas di atas, merangkum temuan, lalu mengajukan D1–D5.
Jangan langsung memetakan atau mengubah data.
```
