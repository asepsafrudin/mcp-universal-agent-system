# TASK-302: Otomatisasi & Integrasi SIKERJA Kemendagri (AI Logbook Processor & Srikandi Bridge)

**Dibuat:** 2026-10-28  
**Status:** IN_PROGRESS  
**Priority:** HIGH  
**Assignee:** Antigravity  

---

## Deskripsi

Mendokumentasikan, mengevaluasi, dan mengembangkan integrasi menyeluruh sistem pelaporan kinerja harian pada portal **SIKERJA Kemendagri** (`https://sikerja.kemendagri.go.id/`). Sistem ini mencakup sinkronisasi data dua arah Google Spreadsheet ("Laporan sikerja 2026"), engine AI lokal Groq (`groq_logbook_processor.py`) untuk perumusan logbook SKP cerdas dan narasi birokrasi baku (PUEBI/EYD), pipeline injeksi Playwright otomatis, serta perancangan integrasi surat masuk/disposisi Srikandi (*Zero-Input Logbook*).

---

## Konteks & Status Baseline

1. **Workspace & Repositori:**
   - Workspace Utama: `/home/aseps/MCP/workspace/sikerja_kemendagri/`
   - File Konfigurasi: `/home/aseps/MCP/workspace/sikerja_kemendagri/.env`
   - Agent Skill Resmi: `/home/aseps/MCP/.agents/skills/sikerja-automation/SKILL.md`
   - Cache Terpusat: `/home/aseps/MCP/workspace/sikerja_kemendagri/data/oktober.json`

2. **Integrasi Aktif Saat Ini:**
   - **Google Spreadsheet:** ID `1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk` (Tab: "Oktober").
   - **Kredensial Service Account:** `config/credentials/google/asepsafrudin/sa-new-mcp-unified.json`.
   - **Browser Automation:** Playwright (Chromium headless/headed) dengan bypass/penanganan SweetAlert (`window.del(id)`) dan modal `#loadprosess`.
   - **MCP Native Tools:** **tidak tersedia.** Klaim lama (`sikerja_sync_sheet`, `sikerja_get_status`, `sikerja_inject_laporan` di `core/mcp-unified/tools/browser/sikerja_tools.py`) tidak pernah terimplementasi — diverifikasi 2026-11-29 (`grep` = 0 hasil). Seluruh operasi dijalankan sebagai CLI (`run_laporan.py`, `state_tool.py`).
   - **Engine AI Lokal:** `workspace/sikerja_kemendagri/groq_logbook_processor.py` menggunakan model `openai/gpt-oss-120b` via Groq API.
   - **Status Data:** 40 entri kegiatan bulan Oktober 2026 (1–28 Oktober) sukses terinjeksi ke portal SIKERJA (*Tahap Belum diperiksa*).

3. **Aturan Integritas Ketat (Strict Ingestion Policy):**
   - **DILARANG** mengisi kegiatan dengan teks default dummy jika uraian/keterangan pada baris sumber kosong. Baris kosong wajib di-skip!
   - **Future Date Guard:** Dilarang menginjeksi kegiatan dengan jam selesai melampaui waktu sekarang (`record_dt > now_wib`).
   - Eksekusi menggunakan interpreter `.venv`: `/home/aseps/MCP/.venv/bin/python`. Dilarang menggunakan `sudo`.

---

## Acceptance Criteria

- [ ] (Wajib) Menjalankan pengujian sintaks/skrip dengan Python virtual environment (`.venv`).
- [ ] Verifikasi menyeluruh kesiapan engine lokal `groq_logbook_processor.py` (konektivitas Groq API dan integrasi Google Spreadsheet).
- [ ] Validasi struktur tab `November` pada Google Spreadsheet untuk persiapan periode berikutnya.
- [ ] Desain arsitektur pipeline *Zero-Input Logbook* yang menghubungkan feed korespondensi Srikandi (`srikandi_fetch_surat`) dengan generator narasi kegiatan harian.
- [ ] Dokumentasi lengkap langkah operasional dan mitigasi kendala portal SIKERJA di skill dan task log.

---

## Subtasks

- [ ] **302-A: Audit & Validasi Lingkungan Lokal Engine Groq Logbook**
  - Uji koneksi Groq API (`openai/gpt-oss-120b`) dan pembacaan credential di `workspace/sikerja_kemendagri/.env`.
  - Verifikasi sanitasi input prompt agar tidak memicu error rate limit atau over-token.
- [ ] **302-B: Pengujian End-to-End Eksekusi `groq_logbook_processor.py`**
  - Jalankan dry-run / tes perumusan logbook pada baris kosong terarah di tab uji coba atau baris sisa Oktober 2026.
  - Pastikan Kolom A (`Uraian Tugas`) dan Kolom E (`Perbaikan Keterangan Pekerjaan`) terisi narasi formal yang tepat sesuai SKP.
- [ ] **302-C: Verifikasi Kesiapan Tab November 2026 & Sinkronisasi Berkala**
  - Pastikan tab `November` tersedia di Google Spreadsheet `1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk`.
  - Jalankan sinkronisasi awal menggunakan `scripts/fetch_sikerja_sheet.py November` dan simpan cache di `workspace/sikerja_kemendagri/data/november.json`.
- [ ] **302-D: Perancangan Arsitektur Integrasi Srikandi Bridge (Zero-Input Logbook)**
  - Petakan metadata surat Srikandi (Nomor Surat, Hal, Asal Surat, Disposisi, Tanggal Masuk) ke format logbook SIKERJA.
  - Buat alur konversi otomatis kegiatan: Analisis Naskah Surat Masuk -> Rekomendasi Uraian Tugas SKP -> Perbaikan Narasi Pekerjaan.

---

## Dependensi

- Depends on: None (Berdiri sendiri di atas skill `sikerja-automation`)
- Blocks: None

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Portal SIKERJA down / timeout saat tanggal cut-off akhir bulan | Terapkan proteksi `check_server_status(page)`, jeda request per entri minimal 4 detik, dan simpan log gagal ke file khusus. |
| Pengisian baris kosong menghasilkan data dummy | Patuhi *Strict Ingestion Policy*: Lewati baris tanpa data mentah, jangan isi dummy otomatis. |
| Entri terkirim di masa depan (waktu belum lewat) | Terapkan *Future Date Guard* berbasis waktu WIB sebelum form submit. |
| Kuota / Rate-limit Groq API saat memproses batch besar | Terapkan throttling / jeda antar baris serta fallback cache jika ada baris yang telah diproses sebelumnya. |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-28 | IN_PROGRESS | Antigravity | Task diinisiasi dan didokumentasikan berdasarkan status baseline integrasi Oktober 2026 |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase 2 (satu sumber logika) selesai:** logika dipindah ke paket `core/` (guard, loader, matcher, skp, state, portal, runner, compat); `run_laporan.py` menjadi entrypoint produksi; Strict Ingestion + Future-Date Guard + pemetaan SKP fail-closed aktif; 5 runner lama jadi shim (`--live` wajib); 29 tes inti + `make sikerja-check`. Bukti: `storage/reports/sikerja-fase2-core-logic-2026-11-29.md` |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase 3 (idempotensi) selesai:** sapuan seluruh tab status via inventaris DOM, `slot` key (tanggal+jam mulai+uraian) untuk deteksi duplikat & verifikasi, state legacy diarsipkan ke `_legacy` (57 entri, backup tersedia), CLI `state_tool.py` (`stats`/`archive-legacy`/`verify`). 52 tes inti. Bukti: `storage/reports/sikerja-fase3-idempotensi-2026-11-29.md` |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase 4 (verifikasi hasil) selesai:** `INJECTED` tidak lagi dihitung sukses; `classify_save_response` menilai respons terstruktur (JSON/HTML/empty), `verify_injection` membuktikan per-record (slot → kemiripan), state SUCCESS hanya ditulis setelah terbukti, sisa tak terbukti → `UNVERIFIED` + karantina + retry opt-in (`--retry-unverified`, bawaan 0). 68 tes inti. Bukti: `storage/reports/sikerja-fase4-verifikasi-hasil-2026-11-29.md` |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase 5 (kebersihan operasional) selesai:** `clean_sikerja_test_records.py` ditulis ulang (dry-run bawaan, manifest sebelum aksi, navigasi ulang, verifikasi pasca-hapus, JS terparameter, artefak ke storage); `groq_logbook_processor.py` memvalidasi keluaran vs `DAFTAR_TUGAS`, dry-run via CLI, tulis `batchUpdate`, laporan ringkas; `sync_gdrive.py` menulis ke storage; SKILL 2.0.0 + PROJECT.md + klaim MCP dikoreksi. 87 tes. Bukti: `storage/reports/sikerja-fase5-kebersihan-operasional-2026-11-29.md` |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase data (berkas mentah → dataset November) selesai:** 4 CLI baru (`build_raw_index.py`, `import_srikandi_events.py`, `build_laporan_dataset.py`, `export_dataset.py`), taksonomi SKP resmi (`config/sikerja/taksonomi-skp.json` + `docs/03-development/taksonomi-skp.md`), OCR 300 DPI + urut halaman + gerbang keterbacaan, penandaan draf (`XXX`), substansi body surat + klausa "tentang", 2 blok/hari + `tanpa-slot.json`, ekspor XLSX/DOCX/PDF/MD. Hasil: 34 baris, 34/34 valid `--offline`, 0 `SKIP_*`. 12 tes (taksonomi + regresi substansi) di `make sikerja-check`. Bukti: `storage/reports/sikerja-november-2026-rekonsiliasi.md` §1–§18 + `sikerja-sesi-2026-11-29-handover.md` |
| 2026-11-29 | IN_PROGRESS | Cline | **Fase injeksi November — Tahap 0/1/2 selesai (belum live):** preflight (kredensial ada tanpa dicetak, Playwright 1.58.0 + chromium-1208, portal `GET /` 200 / `/admin` 303, health check exit 1 dengan 3 masalah di luar jalur SIKERJA), snapshot state+dataset ke `storage/sikerja/backups/` (sha256 tercatat, `diff` identik), `--offline` 34/34 exit 0, **`--dry-run` bersih**: portal 0 rekaman, `missing_before` 34 (sama dengan jumlah baris, kriteria henti tidak terpicu), 0 `ALREADY_PRESENT`, 0 duplikat slot, 16 tabel status terbaca; state terbukti tidak berubah saat dry-run (hash identik). **Live menunggu persetujuan pemilik data.** Bukti: `storage/reports/sikerja-november-2026-preflight-dryrun.md` + `logs/sikerja/dryrun-20261129T203755.log` |

| 2026-11-29 | IN_PROGRESS | Cline | **Injeksi live November — PARTIAL (bukan DONE):** eksekusi `--settle 8 --pause 4 --retry-unverified 0` (8,5 menit, hard-stop 1500 s) → **5/34 tersimpan** (baris 4, 6, 19, 29, 31 di tab "Tahap Belum diperiksa"), **29/34 `SKIP_UNMAPPED`** (dropdown portal memuat dua entri SKP bertekst sama: opsi `2.` dan `8.` sama-sama skor 0.98 → margin 0 < `MIN_MARGIN` 0.02 → fail-closed), **0 duplikat & 0 loop**; 5 baris berstatus `FAILED` di state karena `_is_save_response` hanya menerima `POST …/transaksi/home2/add` sehingga respons tak terdeteksi (data tetap masuk). **Idempotensi terbukti:** probe dry-run pasca-live → `ALREADY_PRESENT: 5`, `missing: 29` (tidak akan terinjeksi ulang); `state_tool verify` → `duplicates: 0`, `untracked_remote: 5`. Blocker menunggu keputusan pemilik: opsi SKP benar untuk 29 baris + izin perbaikan `core/skp.py`/`core/portal.py`. Bukti: `storage/reports/sikerja-november-2026-injeksi.md`, `logs/sikerja/live-20261129T2040.log` |

| 2026-11-29 | IN_PROGRESS | Cline | **Injeksi November SELESAI 34/34 (status runner OK, missing 0, duplikat 0):** tiga akar masalah ditemukan & dibereskan — (A) dropdown `#urtug` memuat dua opsi bertekst identik (ID `757022`/`757016`) → override `pemetaan_uraian_tugas` di `config/sikerja/taksonomi-skp.json` + pengait `core/skp.py::load_peta_uraian()` + parameter `peta` (4 tes); (B) endpoint simpan nyata `POST /transaksi/add_pekerjaan_without_file/` (JSON `status:1`) tidak dikenali → `SAVE_PATHS` + dukungan `status` int di `classify_save_response` (3 tes), durasi 29 baris turun dari ±29 menit ke 3 menit 20 detik; (C) apostrof `Jum'at` memicu HTTP 500 deterministik → `Jum'at→Jumat`/`jum'at→jumat` (2 penggantian, `diff` hanya 2 baris, snapshot `november-20261129T211804-preApostrof.json`). Bukti akhir: dry-run `ALREADY_PRESENT: 34`/`missing: 0`; `state_tool verify` `remote_total: 34`/`duplicates: 0`; `make sikerja-check` 106 tes lulus. **Sisa:** 5 entri state masih `FAILED` (warisan eksekusi pertama, datanya sudah ada di portal) → butuh fitur `reconcile` berbasis bukti bila ingin state 34 `SUCCESS`. Bukti: `storage/reports/sikerja-november-2026-injeksi.md` §10 + `docs/03-development/sikerja-portal-quirks.md` |

| 2026-11-29 | IN_PROGRESS | Cline | **Usulan pematangan backend terdokumentasi:** `docs/09-proposals/23-pematangan-backend-pelaporan-sikerja.md` — 4 celah terbukti sesi ini (tanpa jalur rekonsiliasi state → 5 entri `FAILED` padahal data ada; tanpa guard payload → apostrof memicu HTTP 500; endpoint/selector hardcoded; tanpa telemetri per baris → log 0 byte 8 menit) dipetakan ke 12 usulan berprioritas (C1–C4, D1–D7, E1–E6) dengan roadmap 5 fase ber-gate, DoD F1, matriks keterlacakan temuan→usulan, serta **prompt pembuka sesi lanjutan** di §9. Belum ada kode produksi yang diubah. |

