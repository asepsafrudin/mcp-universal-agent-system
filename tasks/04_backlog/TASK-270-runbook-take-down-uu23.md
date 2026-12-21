# TASK-270: Runbook Take-Down & Bukti Pelaksanaan

**Dibuat:** 2026-10-22
**Status:** BACKLOG — runbook + timer + dry-run; drill nyata belum (diparkir 2026-12-21)
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `docs/runbook-take-down.md`
- `storage/reports/`

---

## 1. Latar Belakang

Eksposur bersifat sementara. Tanpa runbook dan bukti, risiko layanan tertinggal terbuka setelah rapat selesai.

## 2. Ruang Lingkup

- Urutan take-down: tunnel → service → verifikasi port → kredensial → log.
- Bukti: keluaran `ss -tuln`, status unit, uji akses dari luar.
- Pengingat waktu dan penanggung jawab eksekusi.

## 3. Langkah

1. Tulis runbook langkah-per-langkah.
2. Uji sekali di staging sebelum rapat.
3. Setelah rapat: eksekusi, simpan bukti bertanggal di `storage/reports/`.

## 4. Kriteria Selesai

- [ ] Runbook diuji minimal sekali.
- [x] Bukti take-down tersimpan dan dapat diperiksa.
- [ ] Hostname tidak lagi dapat diakses dari luar.

## 5. Risiko

- Langkah terlewat sehingga port tetap terbuka.
- Tidak ada bukti sehingga tidak dapat diaudit.

## 6. Hasil (2026-10-23)

- Runbook: `docs/runbook-take-down.md`.
- Otomatisasi: `evaluasi-uu23-takedown.timer` → `scripts/take_down_uu23.py`.
- Dry-run diuji: tunnel healthy, port 8086 loopback, policy allow, bukti
  `storage/reports/takedown-uu23-<timestamp>.{json,md}` ditulis.
- Deadline D5: **2026-10-29 11:16 WIB (Kamis)** — diperpanjang dari
  2026-10-24 demi uji coba multi-pengguna (keputusan 2026-10-23 15:40 WIB).
- Belum: drill nyata (stop + reaktivasi) dan verifikasi hostname mati setelah
  timer benar-benar berjalan.

## 7. Perubahan D5 (2026-10-23 15:40 WIB)

- D5 semula **2026-10-24 11:16 WIB** → menjadi **2026-10-29 11:16 WIB**.
- Alasan: eksposur perlu diuji oleh beberapa pengguna (laptop + HP + pendaftar
  baru via Satria) sebelum take-down.
- `evaluasi-uu23-takedown.timer` diperbarui (`OnCalendar=2026-10-29 11:16:00`),
  `daemon-reload` + timer di-restart; `NextElapseUSecRealtime` terverifikasi
  **Thu 2026-10-29 11:16:00 WIB**.
- Service take-down belum pernah dieksekusi (`InvocationID` kosong); situs tetap
  aktif saat perubahan dilakukan.
