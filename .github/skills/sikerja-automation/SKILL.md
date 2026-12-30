---
name: sikerja-automation
description: Otomatisasi pengisian laporan kinerja harian SIKERJA Kemendagri via Playwright dan spreadsheet.
version: 2.1.0
---
# 📋 SIKERJA Kemendagri Automation & Reporting Pipeline

SOP otomatisasi laporan kinerja harian pada portal **SIKERJA Kemendagri**
(`https://sikerja.kemendagri.go.id/`). Sejak 2026-11-29 seluruh logika berada di
`workspace/sikerja_kemendagri/core/` dengan **satu entrypoint produksi**:
`run_laporan.py`.

---

## 1. Arsitektur & Komponen

1. **Sumber data (Google Spreadsheet)**
   - Dokumen: `"Laporan sikerja 2026"` — ID `1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk`
   - Tab: `data`, `Mei` … `Desember`
   - Service Account: `config/credentials/google/asepsafrudin/sa-new-mcp-unified.json`
2. **Sinkronisasi tab → JSON**: `scripts/fetch_sikerja_sheet.py <Tab>`
   → `workspace/sikerja_kemendagri/data/<tab>.json`
3. **Entrypoint produksi**: `workspace/sikerja_kemendagri/run_laporan.py`
   - Mode: `--offline` (validasi data) · `--dry-run` (diff vs portal) · bawaan = eksekusi penuh
   - `--settle`, `--retry-unverified`, `--quarantine-dir`, `--threshold`, `--skp-min-score`, `--state`
4. **Kredensial**: `SIKERJA_USER_ASEP` / `SIKERJA_PASSWORD_ASEP` dari
   `config/env/.env.integrations`, dibaca oleh `sikerja_credentials.py` (fail-closed,
   tanpa nilai default). Rotasi kredensial tercatat sebagai pengingat di TASK-340 §3a.
5. **Laporan & artefak**: `storage/sikerja/reports/`, karantina di
   `storage/sikerja/quarantine/`, manifest pembersihan di `storage/sikerja/cleanup/`.

> Skrip lama (`pipeline_sikerja.py`, `sikerja_injector.py`, `validator.py`,
> `scripts/sikerja_injector.py`, `scripts/inject_oktober_sikerja.py`) hanyalah
> pembungkus tipis. Injeksi nyata mensyaratkan `--live`.

---

## 2. Struktur Data Entri (5 Kolom)

| No | Header | Deskripsi |
|---|---|---|
| 1 | `Uraian Tugas` | Butir SKP/tupoksi yang harus cocok dengan `<select id="urtug">` |
| 2 | `Tanggal, Jam Mulai` | `YYYY-MM-DD HH:mm[:ss]` |
| 3 | `Tanggal, Jam Selesai` | `YYYY-MM-DD HH:mm[:ss]` |
| 4 | `Keterangan Pekerjaan` | Narasi mentah kegiatan |
| 5 | `Perbaikan Keterangan Pekerjaan` | Narasi formal (EYD) yang diinjeksikan |

> [!IMPORTANT]
> **Aturan integritas (ditegakkan `core/loader.py`)**:
> 1. **Strict Ingestion** — baris tanpa `Uraian Tugas` / `Keterangan Pekerjaan` /
>    jam **dilewati** (`SKIP_EMPTY_*`). Tidak ada narasi dummy.
> 2. **Future-Date Guard** — jam selesai melewati WIB sekarang → `SKIP_FUTURE`.
> 3. **SKP fail-closed** — uraian tanpa opsi dropdown yang cocok → `SKIP_UNMAPPED`
>    (tidak pernah memilih opsi pertama secara diam-diam).
> 4. **Idempotensi lintas status** — rekaman di tab Belum/Disetujui/Ditolak
>    dihitung "sudah ada". Tabel `table_disetujui` tidak memiliki kolom
>    `Aktivitas` di indeks 0 (kolom `Tanggal, Jam Mulai`, `Uraian Tugas`, dan
>    `Keterangan Pekerjaan` bergeser ke indeks `0, 2, 3`), sehingga `core/portal.py`
>    (`JS_SCRAPE_TABLE`) wajib memetakan kolom berdasarkan header `thead th` secara
>    dinamis. Jika pratinjau `--dry-run` tetap melaporkan `Belum ada` padahal data
>    sudah disetujui di portal, **hentikan sebelum injeksi live** dan periksa
>    pemetaan kolom atau gunakan dataset khusus tanggal baru (mis. `desember-YYYY-MM-DD.json`).
> 5. **Sukses = `VERIFIED`** — dibuktikan sapuan ulang; `INJECTED` bukan sukses.

---

## 3. Langkah Operasional (SOP)

### Langkah 1 — Sinkronisasi tab bulan berjalan
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/fetch_sikerja_sheet.py November
# hasil: /home/aseps/MCP/workspace/sikerja_kemendagri/data/november.json
```

### Langkah 2 — Audit data tanpa menyentuh portal
```bash
/home/aseps/MCP/.venv/bin/python \
  /home/aseps/MCP/workspace/sikerja_kemendagri/run_laporan.py \
  --json /home/aseps/MCP/workspace/sikerja_kemendagri/data/november.json --offline
```
Menampilkan jumlah baris valid, alasan `SKIP_*`, dan menulis laporan ke
`storage/sikerja/reports/`.

### Langkah 3 — Pratinjau selisih terhadap portal
```bash
/home/aseps/MCP/.venv/bin/python \
  /home/aseps/MCP/workspace/sikerja_kemendagri/run_laporan.py \
  --json /home/aseps/MCP/workspace/sikerja_kemendagri/data/november.json --dry-run
```
Memastikan inventaris tab status terbaca dan jumlah "belum ada" wajar.

### Langkah 4 — Eksekusi + verifikasi
```bash
/home/aseps/MCP/.venv/bin/python \
  /home/aseps/MCP/workspace/sikerja_kemendagri/run_laporan.py \
  --json /home/aseps/MCP/workspace/sikerja_kemendagri/data/november.json --settle 8
```
Status akhir per baris: `VERIFIED` / `UNVERIFIED` / `FAILED` / `SKIP_UNMAPPED` /
`ALREADY_PRESENT`. Record `UNVERIFIED` masuk karantina — **jangan** menaikkan
`--retry-unverified` sebelum menaikkan `--settle`.

### Langkah 5 — Audit state (opsional)
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/workspace/sikerja_kemendagri/state_tool.py stats
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/workspace/sikerja_kemendagri/state_tool.py verify
```

### Pembersihan rekaman uji (fail-closed)
```bash
# lihat kandidat (bawaan dry-run, tidak menghapus)
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/clean_sikerja_test_records.py \
  --marker "[TEST UJI INJEKSI]"
# eksekusi: manifest ditulis lebih dulu, hapus satu per satu + verifikasi
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/clean_sikerja_test_records.py \
  --marker "[TEST UJI INJEKSI]" --apply
```

### Penanganan kendala portal
- Pre-flight `server_ready` + laporan `ABORTED` bila portal tidak merespons.
- Jeda antar entri `--pause` (bawaan 3 s), jeda verifikasi `--settle` (bawaan 5 s).
- Kegagalan tersimpan sebagai laporan + karantina, bukan traceback di tengah batch.

---

## 4. AI Logbook Auto-Filler (Groq)

- Engine: `workspace/sikerja_kemendagri/groq_logbook_processor.py`
- Model: `openai/gpt-oss-120b` via Groq API (`GROQ_API_KEY` dari `config/env/.env.ai`).
- **Keluaran divalidasi terhadap `DAFTAR_TUGAS`** — kalimat di luar daftar ditolak
  (fail-closed), bukan ditulis ke sheet.
- Penulisan kolom A & E memakai `values.batchUpdate` (satu permintaan per baris).

```bash
# pratinjau (bawaan dry-run)
/home/aseps/MCP/.venv/bin/python \
  /home/aseps/MCP/workspace/sikerja_kemendagri/groq_logbook_processor.py --tab November
# menulis ke spreadsheet
... --tab November --apply
```

---

## 5. MCP Tools — status jujur

Tidak ada tool MCP native (`sikerja_sync_sheet`, `sikerja_get_status`,
`sikerja_inject_laporan`) di repo ini. Klaim lama pada skill/TASK-302 tidak pernah
terimplementasi; seluruh operasi dijalankan sebagai CLI di atas. Bila diperlukan,
usulan pembungkus MCP dicatat pada laporan Fase 5 (bukan bagian pekerjaan ini).

---

## 6. Pipeline pembentukan data (sejak 2026-11-29)

Rantai **berkas mentah → `data/<periode>.json`** dijalankan sebelum injeksi. Empat CLI
(seluruhnya di `scripts/sikerja/`, tanpa menyentuh portal):

| # | Perintah | Keluaran |
|---|---|---|
| 1 | `build_raw_index.py --sumber <folder> --periode "November 2026"` *(tambahkan `--rekursif` bila berkas tersebar di subfolder)* | `storage/sikerja/source/<slug>-raw/index.json` (+ `tanpa-slot.json` saat generator dijalankan) |
| 2 | `import_srikandi_events.py --periode "November 2026"` | `<slug>-raw/srikandi-events.json` (DB dibuka `mode=ro`) |
| 3 | `build_laporan_dataset.py --index … --tambahan … --pilihan … --keluaran data/<periode>.json` | `data/<periode>.json` + `<slug>-raw/penempatan.json` + `<slug>-raw/tanpa-slot.json` |
| 4 | `export_dataset.py --data … --penempatan … --tanpa-slot … --keluaran <dir>` | `.xlsx` (3 sheet) · `.docx` · `.md` (+ PDF via LibreOffice) |

**Keputusan manusia** disimpan pada `<slug>-raw/pilihan-slot.json`: `pilihan` (blok yang
diperebutkan), `dokumentasi_saja` (undangan yang tidak dihadiri), `jam_per_hari`
(override jam dari lampiran jadwal), `tambahan_acara` (kegiatan berbasis keputusan
pemilik data, mendukung field `perbaikan` untuk redaksi Kolom E), `perbaikan_kalimat`
(override redaksi Kolom E per `YYYY-MM-DD|PAGI` atau `YYYY-MM-DD|SIANG`), dan
`rembuk_rutin` (konvensi acara mingguan).

**Invariant yang dijaga:**

1. Taksonomi `config/sikerja/taksonomi-skp.json` → kolom A = teks kanonik dropdown (uji drift).
2. 2 blok/hari kerja (08.00–12.00, 13.00–16.00); kelebihan → `tanpa-slot.json`, bukan dibuang.
3. Nomor `XXX` = **draf**: kolom E menulis "berdasarkan dokumen draf", lampiran tidak diambil.
4. Substansi diambil verbatim dari body surat; berhenti di akhir kalimat/penanda penutup,
   dipotong pada batas kata (uji regresi `tests/test_sikerja_substansi.py`).
5. Validasi wajib sesudahnya: `run_laporan.py --json data/<periode>.json --offline`
   (target 0 baris tanpa penjelasan).

---

## 7. Aturan Penyusunan Kolom E (`Perbaikan Keterangan Pekerjaan`)

1. **Struktur kalimat korespondensi:** `[kata kerja kanonik Opsi SKP] + [jenis naskah] dari [penanda tangan/unit penerbit] perihal [perihal utuh] + [untuk pelaksanaan tanggal ... (jika ada)] + [sesuai surat Nomor ...]`. Dilarang membocorkan kalimat pembuka body surat (`(daftar terlampir)`, `sehubungan dengan...`, `pada: hari : ...`), singkatan informal, kata terpotong, atau apostrof (`'`).
2. **Berkas `.docx` edit & naskah bernomor `/XXX/` atau `/XXXX/`:** Dipahami sebagai **rancangan yang sedang disusun**; **dilarang memakai Opsi 1**; wajib memakai **Opsi 7** (*Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan*).
3. **Peran pada rancangan regulasi/kebijakan** (*Permendagri, Kepmendagri, SE Mendagri*, dsb.): Posisi pemilik data adalah **membantu** (bukan pemrakarsa/penyusun utama dari nol), sehingga redaksi Kolom E memakai *"membantu melakukan telaah legal drafting dan perbaikan/koreksi naskah rancangan..."*.
4. **Foto surat di WhatsApp (`WhatsApp Image ...`):** Diperlakukan sebagai **laporan penyampaian/pengiriman fisik dokumen ke tujuan di luar Ditjen Bina Bangda** (**Opsi 7**), dengan tanggal dan blok (PAGI/SIANG) mengikuti *timestamp* foto.
5. **Multi-berkas pada topik yang sama:** Boleh masuk ke lebih dari satu slot selama memakai **Uraian Tugas (Opsi SKP) yang berbeda**.
