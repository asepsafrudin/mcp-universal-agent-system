# TASK-332: Triage Higiene 35 Tugas Aktif

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — 0 tugas ditutup (tidak ada bukti lengkap), 23 ditandai `WAITING_VERIFICATION`, 2 dijadikan `PARTIAL` eksplisit
**Priority:** MEDIUM
**Assignee:** Cline
**Terkait:** manifest `tasks/tasks_manifest.json`, `make tasks-check`

---

## 1. Latar belakang

Rekomendasi awal menyebut 5 tugas (156, 157, 163, 276, 318) dapat ditutup. Pemeriksaan status
**lengkap** (bukan potongan teks) mengubah kesimpulan tersebut.

## 2. Temuan yang mengubah rencana

| Tugas | Klaim status lama | Fakta | Tindakan |
|---|---|---|---|
| `TASK-156`, `TASK-157`, `TASK-163` | `ACTIVE ✅` | **checklist 0/13 dicentang** pada ketiganya; tidak ada bukti eksekusi | **Tidak ditutup** → `WAITING_VERIFICATION`, perlu bukti pemilik |
| `TASK-276` | `SELESAI — fase 1–4 + 2b` | masih ada **sisa impor pasal-level UU 6/2023, 1/2026, 9/2015** | `PARTIAL` eksplisit |
| `TASK-318` | `PARTIAL` karena `CREATEDB` | blocker itu **tidak lagi berlaku** (verifikasi restore memakai klaster sementara, TASK-331); sisa nyata = observasi dua malam backup terjadwal | `PARTIAL` dengan sisa yang tepat |
| 19 tugas (`TASK-237…255`, `257`) | `ACTIVE — … menunggu verifikasi owner` | pekerjaan konten sudah terbit, menunggu verifikasi manusia | `WAITING_VERIFICATION` |

**Kesimpulan:** tidak ada tugas yang layak ditutup hari ini. Menutup 156/157/163 akan "mengesahkan"
pekerjaan yang tidak punya jejak checklist.

## 3. Hasil triage

| Status | Jumlah | Isi |
|---|---|---|
| `WAITING_VERIFICATION` | **23** | 3 tugas ber-`✅` tanpa checklist + 19 tugas konten yang menunggu verifikasi owner |
| `PARTIAL` | **4** | `TASK-267`, `TASK-270`, `TASK-276`, `TASK-318` (semua dengan sisa pekerjaan tertulis) |
| `ACTIVE` | **7** | `TASK-109`, `208`, `209`, `296`, `297`, `298`, `269` |
| `IN_PROGRESS` | **1** | `TASK-302` (SIKERJA) |
| Total | **35** | tidak ada perubahan jumlah; hanya klasifikasi yang jujur |

## 4. Bukti

| Perintah | Hasil |
|---|---|
| hitung status `01_active` | `{ACTIVE: 7, WAITING_VERIFICATION: 23, PARTIAL: 4, IN_PROGRESS: 1}` |
| `python3 scripts/maintenance/sync_tasks_manifest.py` | active 35, completed 202 (tidak ada drift) |
| `make tasks-check` | 3 passed |

## 5. Tindak lanjut yang disarankan

1. Verifikasi `TASK-156/157/163` oleh pemilik (SATRIA session persistence, read-activity-log, RBAC PDP)
   lalu tutup dengan bukti, atau isi checklist bila memang belum selesai.
2. Batch 19 tugas konten: verifikasi visual/editorial oleh pemilik (bukan pekerjaan agen).
3. `TASK-318`: tutup setelah dua malam backup terjadwal menghasilkan `{"ok": true}`.
