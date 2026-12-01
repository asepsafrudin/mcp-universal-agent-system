# TASK-341: Laporan SIKERJA Harian 1 Desember 2026 (Jalur A — Dataset Lokal)

**Dibuat:** 2026-12-01
**Status:** OPEN — **MODE AKUMULASI** (injeksi live DITAHAN atas keputusan pemilik data,
2026-12-01 11:31 WIB). Data dikumpulkan beberapa hari ke depan, tanpa `--dry-run`/live.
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

### Tahap 0 — Baseline read-only — ✅ SELESAI (2026-12-01 11:26–11:28 WIB)
- [x] `git status -sb && git log -n 5 --oneline` → branch `main`, ahead 246, HEAD `303e998`
- [x] `make sikerja-check` → **EXIT=0**; state 34 (SUCCESS 29 / FAILED 5); `duplicates: 0`
- [x] Kredensial `SIKERJA_USER_ASEP`/`SIKERJA_PASSWORD_ASEP` **ada & non-kosong** (nilai tidak dicetak)
- [x] `import playwright` → **1.58.0**
- [x] Konfirmasi read-only `Desember!A1:F5` → 47 baris; kolom A/D/E baris 2–47 **kosong 100%**
- [x] Bukti blocker: `storage/sikerja/checks/bukti-b1-ekspor-desember-apa-adanya.json`
      (`0/46`, `46 × SKIP_EMPTY_URAIAN`, exit 2) dan `bukti-b2-uji-future-guard.json` (`2 × SKIP_FUTURE`)

### Tahap 1 — Dataset lokal
- [x] Narasi blok pagi: "menerima undangan melalui WhatsApp lalu mengagendakan" + path berkas bukti
- [x] Bukti surat diverifikasi OCR (Tesseract `ind` + Google Vision + crop 4–5×):
      Nomor **100.4.2/2606/Biro Hukum**, perihal **Undangan Rapat**, acara **Selasa 1 Des 2026 13.00 WIB**
- [x] Kolom A = opsi kanonik **1** (verbatim); kolom E formal tanpa apostrof/tanda kurung tanggal
- [x] Tulis `data/desember-2026-12-01.json` → **2 baris** (08.00–12.00 dan 13.00–16.00)
- [x] **Disposisi mengikuti rapat diterima** — bukti: tangkapan layar grup WhatsApp "Bagian PUU"
      pukul **11.36 WIB**, "Mas asep hadir" oleh **Lady Diana Handayani, MH**; transkripsi di
      `storage/sikerja/bukti/2026-12-01-disposisi-irh/ringkasan-bukti-wa.md`
- [x] Jam selesai blok siang **16.00** (jam kantor) — instruksi pemilik data, bukan karangan

### Tahap 2 — Validasi & pratinjau
- [x] Snapshot state + dataset ke `storage/sikerja/backups/` (`*-20261201T112947.json`, `*-114650*.json`)
- [x] `--offline` pra-12.00 → `1 × SKIP_FUTURE` (1 baris saat itu), exit 2 — gerbang waktu, bukan cacat data
- [x] `--offline` 11.46 (2 baris) → `2 × SKIP_FUTURE`, struktur 5 kolom & opsi 1/7 sah, tanpa apostrof
- [ ] `--offline` pasca-12.00 → penunggu `logs/sikerja/gate-1200-*.log`
- [ ] `--offline` pasca-16.00 → wajib exit 0, 0 `SKIP_*` — penunggu `logs/sikerja/gate-1600-*.log`
- [ ] `--dry-run` → **DITUNDA** (butuh login; tidak diminta pada mode akumulasi)

### Tahap 3 — Persetujuan → ⏸ DITUNDA
- [~] Keputusan pemilik data 2026-12-01 11:31 WIB: **tidak usah live**, data dikumpulkan beberapa hari

### Tahap 4 — Live + verifikasi → ⏸ DITAHAN
- [~] Tidak dieksekusi. Tidak ada `POST /transaksi/add_pekerjaan_without_file/`
- [~] `VERIFIED`/`ALREADY_PRESENT` baru relevan setelah injeksi disetujui

### Tahap 5 — Bukti & penutupan
- [x] Register akumulasi: `storage/reports/sikerja-akumulasi-desember-2026.md`
- [ ] `state_tool.py stats` + `verify` final (saat periode akumulasi ditutup)
- [ ] `python3 scripts/maintenance/sync_tasks_manifest.py`
- [ ] `make sikerja-check` + commit atomik (Bahasa Indonesia)

---

## 5. Acceptance Criteria

- [ ] Setiap berkas harian `--offline` exit 0, 0 `SKIP_*`, valid = jumlah blok yang disetujui.
- [ ] Tidak ada baris ber-jam selesai masa depan (Future-Date Guard dihormati; jam tidak dikarang).
- [ ] Register `storage/reports/sikerja-akumulasi-desember-2026.md` mutakhir per hari.
- [ ] `state_tool verify` → `duplicates: 0` (diperiksa saat periode akumulasi ditutup).
- [ ] Snapshot dataset/state tersimpan di `storage/sikerja/backups/`.
- [ ] Tidak ada injeksi live, tidak ada penulisan ke Google Spreadsheet, `core/*` tidak berubah.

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
| 2026-12-01 11:26–11:28 | Tahap 0 SELESAI | Cline | Baseline terverifikasi: `make sikerja-check` **EXIT=0**, playwright 1.58.0, kredensial ada, tab `Desember` 47 baris (A/D/E kosong), B1 `0/46 → 46×SKIP_EMPTY_URAIAN exit 2`, B2 `2×SKIP_FUTURE`, B3 OneDrive hanya bahan 23–26 Nov & DB SRIKANDI 0 baris Desember 2026. |
| 2026-12-01 11:29 | Dataset blok pagi ditulis | Cline | Narasi: menerima undangan via WhatsApp lalu mengagendakan. Bukti `undangan peserta IRH 1 Desember 2026.pdf` di-OCR (Tesseract+Vision+crop): Nomor **100.4.2/2606/Biro Hukum**, perihal **Undangan Rapat**, acara Selasa 1 Des 2026 13.00 WIB. Opsi kanonik **1**. `data/desember-2026-12-01.json` = 1 baris 08.00–12.00. `--offline` pra-12.00 → `1×SKIP_FUTURE` (exit 2, gerbang waktu). |
| 2026-12-01 11:31 | Strategi diubah | Pemilik data | **"tidak usah live, kita kumpulkan data saja dulu selama beberapa hari ke depan"** → Tahap 3 & 4 ditahan; `--dry-run`/injeksi dibatalkan; beralih ke **mode akumulasi** (lihat §8). |
| 2026-12-01 11:40 | Disposisi mengikuti rapat | Pemilik data | Diterima **disposisi untuk mengikuti** Rapat Persiapan dan Pemenuhan Data Dukung IRH Tahun 2027 (surat No. 100.4.2/2606/Biro Hukum). Bukti disposisi berupa **teks WhatsApp** — tidak ada lembar disposisi/SRIKANDI; penanganan bukti dicatat di `storage/sikerja/bukti/2026-12-01-disposisi-irh/README.md`. |
| 2026-12-01 11:44 | Keputusan dikunci | Pemilik data | **Disetujui** ("setuju"): (1) blok siang memakai **opsi kanonik 7**; (2) rencana bukti disposisi level 3 (screenshot + ekspor chat + konfirmasi), target naik ke level 1/2; (3) kalimat kolom D/E sebagaimana disusun. **Sisa blocker:** jam selesai riil rapat. |
| 2026-12-01 11:46 | Blok siang ditulis + bukti disposisi masuk | Pemilik data | Bukti disposisi = tangkapan layar grup WA **Bagian PUU** 11.36 WIB, "Mas asep hadir" oleh **Lady Diana Handayani, MH** (transkripsi: `storage/sikerja/bukti/2026-12-01-disposisi-irh/ringkasan-bukti-wa.md`). Jam selesai **16.00** ditetapkan pemilik data sebagai **jam kantor**. Dataset menjadi **2 baris** (opsi 1 & 7). `--offline` 11:46 → `2 × SKIP_FUTURE` (gerbang waktu). Penunggu 16.00: `logs/sikerja/gate-1600-20261201T114650.log`. |

---

## 8. Mode akumulasi (berlaku sejak 2026-12-01 11:31 WIB)

| Aspek | Ketentuan |
|---|---|
| Tujuan | Mengumpulkan dataset harian `data/desember-2026-12-DD.json` tanpa menyentuh portal |
| Validasi | Hanya `--offline`; wajib `EXIT=0` & `0 SKIP_*` **setelah** jam selesai blok terlewati (WIB) |
| Injeksi live | **DILARANG** sampai pemilik data memberi persetujuan eksplisit baru |
| `--dry-run` | Tidak dijalankan (butuh login; tidak diminta) |
| Google Spreadsheet | Read-only (Jalur A), tidak ditulis |
| Register harian | `storage/reports/sikerja-akumulasi-desember-2026.md` |
| Aturan isi | Kolom A verbatim taksonomi; D = narasi apa adanya; E = formal (tanpa apostrof/kurung tanggal); maks 2 baris/hari |
| Larangan tetap | Mengarang jam/uraian/nomor; menurunkan `--threshold`/`--skp-min-score`; `groq_logbook_processor.py --apply` |

**Cara melanjutkan:** pemilik data mengirim 6 butir per blok (jam mulai riil, jam selesai riil,
uraian apa adanya, nomor surat, perihal, bukti pendukung) → operator menulis berkas harian →
`--offline` → catat di register. Tanpa butir 3, operator **berhenti dan bertanya**.
