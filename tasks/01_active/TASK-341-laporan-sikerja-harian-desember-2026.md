# TASK-341: Laporan SIKERJA Harian 1 Desember 2026 (Jalur A — Dataset Lokal)

**Dibuat:** 2026-12-01
**Status:** OPEN — menunggu narasi kegiatan riil dari pemilik data
**Priority:** HIGH
**Assignee:** Cline (operator pipeline) + aseps (pemilik data SIKERJA)
**Terkait:** TASK-302, `.agents/skills/sikerja-automation/SKILL.md`,
`storage/reports/sikerja-prompt-sesi-2026-12-01.md`

---

## 1. Latar

Pemilik data ingin mencoba membuat laporan kinerja **hari ini (Selasa, 1 Desember
2026)** dan menginjeksinya ke portal SIKERJA Kemendagri. Berbeda dari periode
November 2026 yang dibangun dari 67 berkas mentah, hari ini **tidak tersedia bahan
mentah apa pun**, sehingga dipilih **Jalur A**: dataset lokal satu hari yang disusun
dari narasi pemilik data. Google Spreadsheet **tidak** ditulis pada task ini.

---

## 2. Baseline terverifikasi (2026-12-01, 11.19 WIB)

| Aspek | Hasil | Bukti |
|---|---|---|
| Tab `Desember` | 47 baris = 1 header + 46 slot (2 blok/hari s.d. 31-12-2026 13.00–16.00); kolom **A/D/E kosong 100%** | `values.get Desember!A1:F300` |
| Slot hari ini | baris 2 (08.00–12.00), baris 3 (13.00–16.00) | idem |
| Dataset lokal | belum ada `desember.json`; hanya november/oktober/september/single_record | `ls data/` |
| OneDrive `PUU BANGDA/PUU 2026/Desember` | hanya berkas 23–26 Nov (LSDP, notulensi moderator, Supd II) | `find -newermt` |
| DB SRIKANDI | `srikandi_surat` = 1 baris uji `TEST/001/2026` (15-09-2026); 0 surat diterima Desember 2026 | `sqlite mode=ro` |
| Gerbang mutu | `make sikerja-check` (106 tes + smoke offline) | TASK-302 log 2026-11-29 |

---

## 3. Jalur data (mengikat)

- **Sumber injeksi:** `workspace/sikerja_kemendagri/data/desember-2026-12-01.json`
  (format `{"values": [[5 header], [baris…]]}`).
- Google Spreadsheet: **read-only** — tidak ditulis, tidak dijadikan sumber.
- `groq_logbook_processor.py --apply` **tidak** dijalankan (mengisi A & E dari
  kolom D yang kosong).
- Kolom A = teks kanonik `config/sikerja/taksonomi-skp.json`; kolom E = rumusan
  formal EYD yang diinjeksikan; kolom D = narasi apa adanya pemilik data.

---

## 4. Checklist pelaksanaan

### Tahap 0 — Baseline read-only
- [ ] `git status -sb && git log -n 5 --oneline`
- [ ] `make sikerja-check` (catat exit code)
- [ ] Kredensial `SIKERJA_USER_ASEP`/`SIKERJA_PASSWORD_ASEP` **ada** (tanpa mencetak nilai)
- [ ] `import playwright` OK
- [ ] Konfirmasi read-only `Desember!A1:F5` (kolom A/D/E kosong)

### Tahap 1 — Dataset lokal (butuh narasi)
- [ ] Narasi blok pagi: jam mulai, jam selesai, kegiatan, nomor surat, perihal, bukti
- [ ] Narasi blok siang: idem
- [ ] Kolom A = opsi kanonik; kolom E = formal tanpa apostrof/tanda kurung tanggal
- [ ] Tulis `data/desember-2026-12-01.json` (hanya blok yang jam selesainya sudah lewat)

### Tahap 2 — Validasi & pratinjau
- [ ] `run_laporan.py --offline` → exit 0, 0 `SKIP_*`, valid = jumlah blok disetujui
- [ ] Snapshot `sikerja_sync_state.json` + dataset ke `storage/sikerja/backups/`
- [ ] `run_laporan.py --dry-run` → rekaman portal, `missing`, `ALREADY_PRESENT`, tab status
- [ ] Hentikan bila `missing` jauh melebihi jumlah baris / tab status tak terbaca

### Tahap 3 — Persetujuan
- [ ] Ajukan `--settle 8 --pause 4 --retry-unverified 0` + jam eksekusi per blok
- [ ] Persetujuan eksplisit "YA, INJEKSI" tercatat di sesi

### Tahap 4 — Live + verifikasi
- [ ] `run_laporan.py --settle 8 --pause 4 --retry-unverified 0` (log ke `logs/sikerja/`)
- [ ] Laporkan per status: `VERIFIED`/`UNVERIFIED`/`FAILED`/`SKIP_*`/`ALREADY_PRESENT`
- [ ] `UNVERIFIED` → karantina; naikkan `--settle` sebelum `--retry-unverified`

### Tahap 5 — Bukti & penutupan
- [ ] `state_tool.py stats` + `state_tool.py verify` (`duplicates: 0`)
- [ ] Tulis `storage/reports/sikerja-harian-2026-12-01.md`
- [ ] `python3 scripts/maintenance/sync_tasks_manifest.py`
- [ ] `make sikerja-check` + commit atomik `feat(sikerja): laporan harian 1 Desember 2026 terinjeksi (Jalur A)`

---

## 5. Acceptance Criteria

- [ ] `--offline` exit 0, 0 `SKIP_*`, jumlah baris valid = jumlah blok yang disetujui.
- [ ] `--dry-run` bersih; `missing` sesuai jumlah baris.
- [ ] Setiap baris berakhir `VERIFIED` (atau `ALREADY_PRESENT` bila memang sudah ada).
- [ ] `state_tool verify` → `duplicates: 0`.
- [ ] Bukti lengkap: laporan rekonsiliasi, log live, snapshot dataset/state.
- [ ] Tidak ada penulisan ke Google Spreadsheet dan tidak ada perubahan `core/*`.

---

## 6. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Tab `Desember` kosong dijadikan sumber → 46 × `SKIP_EMPTY_*`, exit 2 | Jalur A: sumber = dataset lokal; Spreadsheet hanya dibaca |
| Inject blok yang jam selesainya belum lewat (`SKIP_FUTURE`) | Tunggu 12.00/16.00 WIB, atau pakai jam selesai riil (bukan karangan) |
| Narasi kosong → dorongan mengisi dummy | Strict Ingestion + larangan narasi dummy; agent berhenti dan bertanya |
| Apostrof `'` memicu HTTP 500 | Sanitasi kolom E: "Jumat", tanpa apostrof |
| Opsi SKP ambigu (dua opsi kembar) | Override `pemetaan_uraian_tugas` → value `757022` |
| `INJECTED` disalahartikan sukses | Sukses hanya `VERIFIED` (sapuan ulang) |

---

## 7. Log perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-12-01 | OPEN | Cline | Task dibuat bersama prompt sesi `storage/reports/sikerja-prompt-sesi-2026-12-01.md`. Baseline: tab `Desember` kosong di A/D/E, tidak ada bahan mentah 1 Des 2026, SRIKANDI 0 surat Desember. Jalur A dipilih pemilik data. |
