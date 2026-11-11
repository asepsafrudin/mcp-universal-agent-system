# Catatan Keputusan — Evaluasi UU 23 2014

Log keputusan agar pekerjaan panjang ini dapat dilacak tanpa membaca ulang percakapan.

## A. Keputusan yang sudah berlaku

| # | Tanggal | Keputusan | Alasan / konsekuensi |
| :-: | :--- | :--- | :--- |
| 1 | 2026-10-16 | Proyek dipisah mandiri di `workspace/evaluasi-uu23-2014` (slug, bukan spasi) | Spasi di path memecah shell/git/tooling; nama tampilan "Evaluasi UU 23 2014" tetap dipakai di dokumen |
| 2 | 2026-10-16 | Bahan = **snapshot beku disalin** + manifest hash (`inputs/SOURCES.json`) | Proyek mandiri & teraudit; duplikasi sadar, dibatasi pada bahan turunan (~19 MB) |
| 3 | 2026-10-16 | PDF mentah (42 MB pemda, 65 MB BPK) **dirujuk**, tidak disalin | Menghindari penggandaan data otoritatif; `--with-raw` tersedia bila perlu |
| 4 | 2026-10-16 | Kode bersama (resolver redline v4, router `evaluasi_uu23.py`) **dirujuk**, tidak difork | Mencegah fork logika; single source of truth |
| 5 | 2026-10-16 | Taksonomi = **dua sumbu**, bukan skema baru | Sumbu A (penandaan: miring/merah/bold) dari SOP doc 10; sumbu B (artefak komparasi) dari temuan audit |
| 6 | 2026-10-16 | Review manual berupa **atestasi mesin-terbaca**, bukan pengetikan ulang | Menjaga reproduktibilitas; verdict dapat diterapkan & dijalankan ulang |
| 7 | 2026-10-16 | Urutan kerja **per keluarga format** (naratif → matriks usulan → eksisting/redline) | Kesukaran ditentukan bentuk, bukan jumlah record |
| 8 | 2026-10-16 | ~~Gerbang ketat ≥0,90 **hanya** untuk dokumen ber-kolom eksisting/redline (7 dok, 98+33 lampiran)~~ → **direvisi #20** | Rumusan lama mengikat gerbang pada **daftar dokumen**, padahal skrip gerbang menyeleksi lewat `target_uu23 == LAMPIRAN_URUSAN` (297 record / 492 atom) dan tidak pernah membaca manifest — lihat `docs/pertimbangan-gerbang-ketat.md` |
| 9 | 2026-10-16 | **Harness review = generator HTML statis** (diputuskan pemilik) | Tanpa service/port baru; keluaran dapat diarsipkan, dibuka lokal, dan dipakai ulang |
| 10 | 2026-10-16 | **2 dokumen tak terpetakan diekstraksi ulang** (diputuskan pemilik) | Sumber mentah keduanya tersedia (lihat §B.5) |
| 11 | 2026-10-16 | **73 record `asal_instansi` kosong: perbaiki sumber** (diputuskan pemilik) | Locus presisi sudah teridentifikasi (lihat §B.1) |
| 12 | 2026-10-16 | **Namespace LTM proyek ini → `shared_legal`** (dikonfirmasi pemilik) | Pekerjaan lintas instansi (17 Pemda + 26 K/L); `puu:regulasi:pencari` terlalu sempit (peran agen pencari), `evaluasi_uu23` bukan taksonomi resmi. Namespace lama **tidak diubah** karena dipakai data historis korespondensi-server |
| 13 | 2026-10-16 | Harness review **terbangun & teruji**; Fase 2 dikerjakan lebih dulu dari Fase 1 (diputuskan pemilik) | Read-only, tidak memblokir; perbaikan data Fase 1 nanti diverifikasi lewat harness ini |
| 14 | 2026-10-16 | **Toolkit dipisah ke repo mandiri** `workspace/evaluasi-uu23-2014-toolkit` — **kode & metodologi saja, tanpa data**; privat dulu; agen menyiapkan lokal, pemilik yang push | Root `.gitignore` meng-absenkan `workspace/**` sehingga proyek ini tak dilacak git; memisahkan kode dari data mencegah dataset instansi/PII ikut ke remote. Preseden: repo ini sudah punya "self-contained sub-repositories" (`services/modular-mcp`, `services/whatsapp-bot-ai`) |
| 15 | 2026-10-16 | **Fase 0 dikerjakan sebelum Fase 1** (diputuskan pemilik) | Gerbang lint harus bermakna lebih dulu agar verifikasi pasca-mutasi sah; Fase 0 seluruhnya non-mutasi |
| 16 | 2026-10-16 | **Fase 1b = staging berkas bersih + entri manifest**, **bukan** ekstraksi ulang (diputuskan pemilik) | Rekognisi 2026-10-16 membuktikan `05` (75 record) & `29` (1 record) **sudah punya record di master**; yang hilang hanya berkas bersih klaster + entri manifest |
| 17 | 2026-10-16 | **Fase 1a dieksekusi** (go-ahead pemilik) | `asal_instansi` diperbaiki **di sumber** (`atomize_saran_kl_squad2.py`) lalu batch & master diregenerasi; diff = **hanya** `asal_instansi` (275 record); gerbang lint **hijau**; baseline PG 492 & 164/164/164 terjaga |
| 18 | 2026-10-16 | **Fase 1b = komponen ter-konsolidasi dipetakan ke BERKAS INDUK** (diputuskan pemilik, opsi A) | `05` & `29` adalah komponen konsolidasi by design; berkas berdiri-sendiri akan menduplikasi konten `06`/`28` dan menambah berkas ke snapshot beku. Manifest memetakan lewat prefiks nomor ID record + menandai `dikonolidasi_ke`. **Konsekuensi:** gerbang ketat ≥0,90 kini mencakup **8 dokumen** (dulu 7) — lihat §B.9 |
| 19 | 2026-10-16 | **Toolkit dirilis ke repo privat `asepsafrudin/evaluasi-uu-23-2014`** (dibuat pemilik), **lisensi Apache-2.0**, dan **push pertama dilakukan agen atas izin eksplisit pemilik** | Nama repo GitHub beda dari nama direktori lokal (`evaluasi-uu-23-2014` vs `evaluasi-uu23-2014-toolkit`). Toolkit **di-rebase di atas commit `LICENSE`** (bukan force-push) agar lisensi utuh & riwayat linear: `d589a9e` → `f35b9ff` → `622ac27` → `1724f1d` (HEAD). Push via credential helper (`config/env/.env.integrations`) sehingga token tidak masuk `.git/config`. Logika konsolidasi Fase 1b juga **diport ke salinan toolkit** dan diverifikasi menghasilkan manifest identik |
| 20 | 2026-10-16 | **Gerbang ketat: scope P-A + metrik M2** (diputuskan pemilik, dari `docs/pertimbangan-gerbang-ketat.md`) | **P-A:** scope gerbang = **seluruh 297 record `LAMPIRAN_URUSAN` (492 atom)**, bukan daftar dokumen — karena skrip gerbang tidak membaca manifest, "7 vs 8 dokumen" tidak mengubah pengukuran (`05`+`29` = 14/297 lampiran, **14/14 terpetakan**, ≤42 atom); daftar 8 dokumen turun pangkat menjadi **dimensi pelaporan**. **M2:** metrik diganti **3 kelas** — `VERBATIM` · `TIDAK_BERUBAH` · `USULAN_BARU` — dengan `%SAMA` dihitung **hanya atas dua kelas pertama**, sebab target ≥0,90 pada definisi lama **terbukti tak tercapai** (proyeksi terbaik 56,8%) dan rawan "lulus kosmetik". Eksekusi metrik → **TASK-207**; **Fase 5 TASK-206 ditahan** sampai metrik baru berlaku |
| 21 | 2026-10-16 | **Versi HTML per dokumen saran/masukan** — D1–D5 disetujui pemilik ("setuju") | **D1** unit = **43 berkas klaster** (per-nomor kanonik; `05`/`29` terkonsolidasi, `KL-02`/`KL-14` justru nol record). **D2** bentuk = **read-only + indeks** (bukan panel verdict/atestasi). **D3** publikasi lewat **`/public/assets/saran-masukan/`** (kanal korespondensi-server). **D4** **redaksi PII ya** (kanal publik; util `redact_pii` sudah ada). **D5** mulai dari **1 keluarga** (`NARATIF_TANPA_MATRIKS`) lalu lanjut. Eksekusi → **TASK-208**; prasyarat **P0**: buktikan keterjangkauan `/public` dari sisi Windows dengan 1 dokumen sebelum mass-generate |
| 22 | 2026-10-17 | **Kanal publikasi saran/masukan dialihkan ke server statis milik proyek** — revisi #21/D3, diputuskan pemilik | Kanal = `workspace/evaluasi-uu23-2014/serve/serve_reports.py` (FastAPI + `StaticFiles`, read-only) pada port **8085** terdaftar (`evaluasi-uu23-serve`), **bukan lagi** `/public/assets/saran-masukan/`. Non-goal TASK-208 "jangan bangun layanan/port baru" **dicabut eksplisit**. **D4 tetap**: hanya direktori **teredaksi** yang dilayani lewat jaringan. Seksi: `/dokumen/` (saran/masukan), `/arsip/` (matriks/laporan), `/review/` (harness HITL). Generator TASK-208 tetap; penerbitan+keterjangkauan → **TASK-209**. Pilot `/public` (Fase 2 TASK-208) **direvert** |
| 23 | 2026-10-17 | **TASK-210 Fase B — `KL-02` (Kemhan) dipromosikan ke produksi** (go-ahead pemilik: "setuju opsi 1") | 2 usulan `SARM-KL-02-001/002` (Pasal 10 ayat (1) & Pasal 49 ayat (3), `TETAP_DIPERTAHANKAN`) sebelumnya **hanya** hidup sebagai fixture uji (`test_consistency_sarmak.jsonl`) + Markdown hasil harness — bukan batch produksi — sehingga 0 record di master. Kini diterbitkan lewat generator deterministik **`scripts/batch_extract_pertahanan.py`** → **`batch_kl_pertahanan.jsonl`** (ditambahkan ke `BATCH_FILES`, 8→**9** batch). Verifikasi: master 837→**839** (diff = **+2 record saja**, 0 record lama berubah), `target_uu23` BATANG_TUBUH 454→**456** (LAMPIRAN 297 & KAJIAN 86 tetap), lint **LOLOS**, baseline PG **492 · 164/164/164** terjaga, manifest **44 dok / 839 record / 297 lampiran**, snapshot tersegarkan. **KL-14 (→ nol-butir sah)** + **isolasi output harness uji** masih menunggu keputusan pemilik |
| 24 | 2026-10-17 | **TASK-210 Fase B — `KL-14` didaftarkan `nol-butir sah`** (diputuskan pemilik: "memang hanya mereferensikan link ke berkas 15, tidak ada poin muatan") | Dokumen sumber `14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md` = surat pengantar 1 halaman tanpa butir usulan; matriks usulannya di berkas **15** (`SARM_KL_15`, 3 record — sudah di master). Mekanisme baru: registry **`NOL_BUTIR`** di `scripts/build_doc_manifest.py` → entri `dokumen_nol_butir` bertanda `nol_butir: true` + `merujuk_ke: KL_15` + `alasan` + `status_triase: TERVERIFIKASI_NOL_BUTIR`. Agregat record **tidak berubah** (44 dok / 839 rec / 297 lampiran) — nol-butir dicatat terpisah agar ≠ "lupa diekstraksi". Temuan samping: 10 berkas sumber lain juga 0-record, tetapi **by-design** (`front`/`narrative` yang dilipat ke berkas induk — mis. `08`→`KL_09`, `16`→`KL_17`, `20/21/22`→`KL_19`, `25`→`KL_26`, `32`→`KL_31`, `34/36`→`KL_35`, `15`→`DAERAH_16`), jadi tidak didaftarkan |
| 25 | 2026-10-17 | **Penutupan TASK-210 + 3 pembersihan** (go-ahead pemilik) | (a) **Isolasi output harness uji**: `scripts/test_architecture_consistency.py` kini menulis ke `storage/processed/saran_masukan_atomik/test_output/` — **tak lagi** ke path kanonik (`markdown/`, `json/`); mencegah penimpaan berkas produksi (mis. clean.md `DAERAH-16` yang dihasilkan squad5, 22 record). (b) **Label keluarga kanal `/dokumen/` disegarkan** (`build_doc_html.py --all --redact`) → halaman `KL-02` = `NARATIF_TANPA_MATRIKS` (dulu `TANPA_RECORD`), KL-14 tetap `TANPA_RECORD` (benar). (c) **Berkas rollback `*.pre-task210.bak` dihapus** (9 entri). (d) **TASK-210 diarsipkan** (`01_active` → `02_completed`; `tasks_manifest.json` → `completed_tasks`). Master tetap **839** · lint hijau · PG 492 terjaga |
| 26 | 2026-10-17 | **TASK-211 SELESAI — 11/11 berkas sumber tanpa record = `by-design (folding)`** (verifikasi atas instruksi pemilik) | Tujuh berkas sisa diverifikasi: `20/21/22_Kemenpora` (20 = **duplikat hulu** Berkas 19; 21/22 = surat pejabat & pengantar), `25_Kemenekraf` (**duplikat hulu** Berkas 26; stub 1.975 char vs 6.695), `32_BPOM` (surat pengantar → matriks Berkas 31), `34_BKKBN` (kajian akademik 230 hal → **narrative** Bagian III), `36_BKKBN` (surat jawaban → front). Bukti: `audit_folding_sumber.py` **11/11 `rows=0` & `folded=True`** + probe teks khas di container (termasuk `Tabel 3.1–3.25`, `Alternatif 3`, `BAB VI` untuk 34). Atestasi mesin-terbaca: `storage/attestations/arsip/TASK-211_folding_11_berkas.jsonl` (diarsipkan TASK-236) (11 entri, sha256 sumber & container). **Registry `NOL_BUTIR` tidak diperluas** — berkas ini komponen `front`/`narrative` di dalam dokumen ber-record, bukan dokumen mandiri di manifest; mendaftarkannya sebagai nol-butir akan salah makna. **Nol mutasi dataset.** |
| 27 | 2026-10-17 | **TASK-212 Fase B — dedup record ganda dieksekusi** (go-ahead pemilik: "go ahead") | **Akar:** fallback `build()` di `scripts/atomize_saran_kl_squad2.py` mengiterasi `atomize + narrative` tanpa dedup; `KL-17`/`KL-26` ada di kedua daftar dan extractor primernya kosong ⇒ pass kedua menerbitkan ID baru. **Fix:** `fallback_files = list(dict.fromkeys(out["atomize"] + out["narrative"]))` untuk kedua fallback. **Kontrol determinisme:** squad2/5 byte-identik; squad3 **−3** (`KL-26-004/005/006`), squad4 **−11** (`KL-17-012…022`), **0 added/changed**; hanya 2 `clean.md` berubah (`KL_17`, `KL_26`). **Re-baseline:** master **839 → 825** (`added=0`, `removed=14`, `changed existing=0`); target **445 BATANG · 297 LAMPIRAN · 83 KAJIAN**; lint **825 LOLOS**; auditor `audit_record_ganda.py` **exit 0**. **Baseline PG** `uu23_lampiran_kewenangan` **492 · 164/164/164** terjaga. **Manifest** **44 dok / 825 rec / 297 lampiran** · `tak_terpetakan=0` · `dikonolidasi=2` · `nol_butir=1`; snapshot `stage_inputs.py` **COPY 8**; kanal publik disegarkan: MD/HTML redline **825 butir**, `public/manifest.json` + index, arsip `serve/` :8085, dan **43 halaman dokumen** teredaksi (KL-17 = 11, KL-26 = 3). Berkas rollback `.pre-task212.bak` dihapus setelah gate hijau. |
| 28 | 2026-10-17 | **TASK-215 Fase B/C — Opsi A disetujui & diimplementasikan** (go-ahead pemilik: "go ahead" atas checklist D1–D6) | **D1** Opsi A: enum **`RELOKASI`** + field opsional **`pindah_ke`** (string). **D2** format alamat: `Pasal … / Lampiran … / Sub Bidang … / Sub Urusan …`. **D3** 4 guard lint: (1) `RELOKASI` wajib `pindah_ke`; (2) prefiks alamat wajib; (3) larangan instrumen luar UU 23; (4) larangan `pindah_ke` pada tipe non-RELOKASI. **D4** relabel **tier A (5) + D (6) = 11 record**; tier B (24 unik) tetap manual; tier C tidak disentuh. **D5** dieksekusi **setelah** dedup #27. **D6** mutasi bergerbang: dry-run → `.bak` → `--apply`, idempoten. **Bukti:** master **825 tetap** (`added=0`, `removed=0`, `changed=11`; field hanya `tipe_perubahan` + `pindah_ke`); `RELOKASI` **11** (1.3%); lint **825 LOLOS**; guard diuji 5 fixture (4 negatif + 2 positif); container `clean.md` **6 berkas** diselaraskan (label + baris `Arah Pindah`); halaman publik `KL-09` menampilkan `RELOKASI` + arah; PG **492 · 164/164/164**; `compile --apply` ulang → **master byte-identik** (deterministik); skema kanonik + mirror `inputs/schema` identik (`6a881ee2…`). |
| 29 | 2026-10-17 | **Gerbang M2 LULUS → GO; tahanan Fase 5 TASK-206 DILEPAS** (eksekusi #20, TASK-207 Fase 3) | Denominator **75 atom** (41 `VERBATIM` + 33 `VERBATIM_SEBAGIAN` + 1 `TIDAK_BERUBAH`); quote-fidelity **100,0%** (75/75) ≥0,90; skenario terburuk tinjauan manual (`DAERAH-06-051`, `DAERAH-02-093`) **97,3%** (73/75) tetap lulus. Strict whole-cell **56,0%** (42/75) tetap terbit sebagai pendamping — **bukan** gate. `USULAN_BARU` 140 atom/453 sel dan coverage 275 atom/329 sel dilaporkan terpisah; klasifikasi sel **891/891** = 61+42+6+453+329; metrik lama **identik** (30,7% / 54,3% / 140 atom). Snapshot master `1992b9ca…` & baseline `27ea2b4c…`. Keputusan lengkap: [`docs/keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md). **TASK-207 selesai**; **Fase 5 TASK-206 dapat dimulai**. |
| 30 | 2026-10-28 | **Kurasi Taksonomi Formal Pemerintahan Landing Page (TASK-297)** (disetujui pemilik) | Redaksional publik landing page diangkat dari gaya web kasual/informal ke taksonomi resmi kedinasan: H1 menjadi *"Pemetaan Komprehensif Usulan Perubahan Materi Muatan UU 23/2014"*, seksi disusun berbobot yuridis-birokratis (Klaster Prioritas, Karakteristik Norma, Harmonisasi Pembagian Urusan Konkuren), rujukan ke nilai formal Permendagri 1/2023 & UU 12/2011; pedoman dibakukan di `docs/kurasi-taksonomi-formal-landingpage.md`. |
| 31 | 2026-10-28 | **Integrasi Elegan Matriks Komparasi Redline pada Landing Page (TASK-298)** (disetujui pemilik) | Dokumen naskah komparasi redline (`arsip/matriks-komparasi-perubahan-uu23-redline.html`, ~3,4 MB) diintegrasikan ke landing page melalui arsitektur *Executive Instrument Card* (cuplikan miniatur 5 kolom, indikator metodologi) dan *Contextual Deep-Linking* (tautan anchor langsung dari kartu pasal krusial & sistematika bab) tanpa membebani browser dengan iframe mentah. |
| 32 | 2026-10-28 | **Kurasi Taksonomi Formal Pemerintahan Dokumen Matriks Komparasi Redline (TASK-299)** (disetujui pemilik) | Dokumen naskah komparasi redline (`arsip/matriks-komparasi-perubahan-uu23-redline.html` & Markdown sumber) diselaraskan diksinya menjadi setara dokumen birokrasi kedinasan: H1/Title menjadi *"Naskah Komparasi Perubahan Materi Muatan UU No. 23 Tahun 2014 (Sanding Redline & Harmonisasi Norma)"*, Bagian I diadopsi menjadi *"BAGIAN I — PERSANDINGAN NORMA BATANG TUBUH"*, Bagian II menjadi *"BAGIAN II — PERSANDINGAN PEMBAGIAN URUSAN PEMERINTAHAN (32 URUSAN KONKUREN)"*, seksi rekonsiliasi berwibawa analitis (*"Konsolidasi Inventarisasi Masalah & Rekonsiliasi Yuridis"*), panel sidebar diselaraskan kedinasan, dan Bagian K1–K4 didefinisikan sebagai klaster telaah akademik, harmonisasi hukum, dan rekomendasi tindak lanjut regulasi. |
| 33 | 2026-10-28 | **Adendum TASK-272: Migrasi Sumber Berkas ke Sovereign Local Storage & Pemulihan Tautan Naskah Terproteksi (TASK-300)** (disetujui pemilik: "ya setuju, jalankan dan beri disclaimer eksplisit") | Paradigma netralisasi tautan darurat TASK-272 (mematikan tautan eksternal menjadi teks) disesuaikan menjadi **Kedaulatan Penyimpanan Lokal Server (Self-Hosted Sovereign Storage)**: seluruh tautan naskah pada kolom verifikasi matriks dialihkan ke kanal baca lokal teredaksi PII (`/dokumen/{slug}.html`), memulihkan akses keterbacaan naskah dinas 100% tanpa ketergantungan pada Google Drive, dan menyertakan banner **Disclaimer Eksplisit Tata Kelola & Perlindungan Data Pribadi (UU PDP No. 27/2022)** pada dokumen naskah komparasi. |

## B. Temuan rekognisi (2026-10-16, lanjutan)

### B.1 Locus presisi masalah `asal_instansi`
`asal_instansi` **bukan** hasil parsing dokumen — nilainya berasal dari variabel/literal di skrip
atomizer yang diteruskan ke `build_*_record()`. Sumber konkretnya:

- **`batch_daerah_squad5.jsonl`** menyumbang **275 record** (**12 dokumen** — lihat daftar di
  `README.md` §6.2; termasuk `07_Kaltara` yang justru dipakai sebagai pilot, serta `11_Madiun` dan
  `19_Natuna`) dan **seluruh 275 bernilai `""`** — inilah satu-satunya emitter.
- 73 di antaranya ber-`target_uu23 = LAMPIRAN_URUSAN`.
- **Koreksi 2026-10-16:** catatan awal menyebut "9 dokumen"; verifikasi ulang atas master
  menunjukkan **12 dokumen**.
- Baris `- **Asal Instansi**: ` juga **kosong di berkas bersih hulu** (`saran_masukan_daerah_extracted`),
  jadi kerusakannya di hulu, bukan hilang saat penyalinan.

### B.2 Master dataset bukan sekadar gabungan batch
`master = merge(8 batch) → enrich_sarmak_bidang.py → audit_reklasifikasi_lampiran.py --apply`.
Uji reproduksi (merge batch vs master): 837 ID sama, tetapi **383 record berbeda isi**:

| Field pasca-proses | Record terdampak |
| :--- | ---: |
| `kelas_lampiran` (ditambah reklasifikasi) | 383 |
| `bidang_urusan` + `bidang_derivation` (enrichment) | 183 |
| `target_uu23` (LAMPIRAN_URUSAN → KAJIAN_NARATIF) | 86 |

**Konsekuensi:** memperbaiki `batch_daerah_squad5.jsonl` **wajib** diikuti menjalankan ulang
ketiga tahap tersebut, atau 383 record akan menyimpang.

### B.3 `compile_master_dataset.py` melanggar kebijakan gerbang sendiri
Skrip itu menjalankan `audit_reklasifikasi_lampiran.py --apply` **tanpa syarat**, tanpa dry-run,
tanpa persetujuan. Artinya kompilasi master memutasi dataset secara otomatis — bertentangan
dengan AC TASK-206 ("backup `.bak` + dry-run default + `--apply` + persetujuan eksplisit").
Untuk kerja pengawasan, gunakan `SARM_SKIP_ENRICH=1` guna membandingkan tanpa mutasi.

### B.4 Klaim di `INDEX.md` tidak akurat — **DIKOREKSI (Fase 0)**
`storage/processed/saran_masukan_atomik/INDEX.md` (di-generate `compile_master_dataset.py`) menyatakan
"Integritas Skema: 100% Lolos Validasi via `lint_sarmak_atomik.py`", "SELESAI PARIPURNA 100%
(Seluruh 36 K/L dan 19 Daerah)" dan kolom `✅ LOLOS` per batch — semuanya **literal hardcode** di
generator, tidak pernah dihitung. Fakta hasil verifikasi 2026-10-16:

| Klaim INDEX lama | Fakta |
| :--- | :--- |
| 100% lolos validasi skema | **275** pelanggaran `asal_instansi` |
| "36 K/L dan 19 Daerah" | **25 dokumen K/L + 18 dokumen Pemda** terpetakan (26 + 17 berkas markdown bersih) |
| Target Lampiran Urusan **383** | **297** (383 − 86 yang direklasifikasi ke kajian) |
| (tidak ada baris Kajian) | **86** `KAJIAN_NARATIF` |
| `✅ LOLOS` di semua batch | **7/8** lolos; `batch_daerah_squad5` **275 pelanggaran** |

Perbaikan dilakukan **di generator** (bukan hand-edit artefak): semua angka kini dihitung dari data,
kolom gerbang berasal dari exit code linter sungguhan, baris `KAJIAN_NARATIF` ditambah, dan mutasi
dataset dijadikan opt-in `--apply` (lihat B.7).

### B.5 Ketersediaan sumber untuk 2 dokumen "tak terpetakan" — **premis direvisi**
- **Kalbar Surat Sekda** — PDF mentah tersedia:
  `storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Prov Kalimantan Barat/Bagi 20250519112757SURAT SEKDA TTG SARAN DAN MASUKAN UU 23 TAHUN 2014.pdf`
- **Perumahan #29** — berkas bersih hulu tersedia:
  `storage/reports/saran_masukan_kl_extracted/29_Kementerian_Perumahan_Copy_of_Bagi_Usulan_Masukan_.md`
  (ada di direktori ekstraksi hulu, tetapi tidak pernah masuk ke klaster atomik)

### B.6 Temuan dari pilot review (Kaltara, 1 record)
Membuka record nyata lewat harness langsung memperlihatkan cacat pemetaan field:
- `rujukan_pasal` **berisi seluruh rumusan masalah** (736 char), bukan rujukan singkat — field tercemar
  (seharusnya `BAB II jo. BAB VI`).
- `bunyi_rekomendasi_saran` dan `usulan_norma_baru` **identik** pada record ini (duplikasi).
- `keterangan` memuat argumentasi kebijakan, bukan dasar regulasi sektor.

Ini menguatkan keputusan #6: verifikasi per field memang diperlukan, dan tidak dapat digantikan
oleh pemeriksaan tingkat-atom saja.

### B.7 Hasil Fase 0 (gate lint bermakna + koreksi klaim INDEX) — SELESAI
Dikerjakan 2026-10-16, seluruhnya **non-mutasi**:

1. **Linter menegakkan skema.** `scripts/lint_sarmak_atomik.py` kini memuat
   `config/schemas/sarmak_atomik.schema.json` dan memvalidasi dengan jsonschema Draft-07
   (`required`, `minLength`, `enum`, `pattern`, `type`, `anyOf`), plus rekap pelanggaran per field.
   `SCHEMA_PATH` sebelumnya dideklarasikan tetapi **tidak pernah dipakai** — itulah sebab klaim
   "837 LOLOS" yang keliru. Bila skema absen, linter jatuh ke mode legacy **dan** memperingatkannya
   ke stderr (agar klaim hijau tidak pernah diam-diam lemah). API `find_entity_loss` dipertahankan
   (dipakai `batch_extract_*.py`).
   - Bukti: master → `exit 1`, **275 pelanggaran** (`asal_instansi=275`);
     `batch_daerah_squad1` → `exit 0` (tanpa regresi); `batch_daerah_squad5` → `exit 1`, 275.
2. **Generator INDEX jujur.** `scripts/compile_master_dataset.py` kini menghitung semua metrik dari
   data, menjalankan linter sungguhan untuk kolom gerbang, menambah baris `KAJIAN_NARATIF`, dan
   tidak lagi memuat literal "36 K/L / 19 Daerah" / "100% Lolos" / `✅ LOLOS`.
   - `INDEX.md` diregenerasi: Status Gerbang **7/8 batch lolos · master ❌ 275 pelanggaran**;
     Lampiran **297**; Kajian **86**; Deliverable **43 file (26 K/L + 17 Daerah)**.
3. **Mutasi menjadi opt-in.** Generator sebelumnya menulis master + menjalankan
   `audit_reklasifikasi_lampiran.py --apply` **tanpa syarat** (melanggar AC TASK-206). Kini:
   - default = **INDEX-only**, non-mutasi (membaca master yang ada);
   - `--apply` = jalur mutasi penuh (merge → tulis master → enrichment → reklasifikasi).
   - Bukti non-mutasi: sha256 `sarmak_master_atomik.{json,jsonl}` **identik** lintas dua kali
     eksekusi; mtime tetap `2026-10-16 19:21`.
   - **Catatan penting:** menjalankan generator tanpa `--apply` **tidak** menyentuh master;
     menjalankannya dengan `--apply` menulis ulang master dari merge batch mentah sehingga
     **wajib** diikuti enrichment + reklasifikasi (tanpa itu 383 record akan menyimpang — lihat B.2).

### B.8 Hasil Fase 1a (`asal_instansi`) — SELESAI, dan temuan baru untuk 1b

**1a. `asal_instansi` 275 → 0 — diperbaiki di sumber.**
- Locus: `atomize_saran_kl_squad2.py` → `build()` menyetel `out["instansi"] = fm.get("asal_lembaga", "")`.
  Untuk 12 dokumen daerah, `asal_lembaga` tak ada → `""` menjalar ke seluruh 275 record.
- Perbaikan: helper baru `instansi_from_fm()` menurunkan instansi **deterministik** dari frontmatter
  hulu — `asal_lembaga` (konvensi K/L) → `asal_daerah` (konvensi Pemda) + prefiks `"Pemerintah "`
  bila belum ada. Nilai dari `# Hasil Ekstraksi:`/`asal_daerah` saling menguatkan.
- Uji determinisme lebih dulu: atomizer dijalankan ulang **tanpa perubahan** → batch & markdown
  `markdown/daerah/` **identik byte-per-byte** (aman memutasi).
- Bukti diff per-field (Python, bukan text-diff):
  - batch squad5: `{'asal_instansi': 275}` — **0 field lain** berubah; 275 record; 0 sisa kosong.
  - master (pasca `compile --apply`): `{'asal_instansi': 275}`; 837 record; ID hilang/baru = 0;
    `target_uu23` tetap 454/297/86.
- Nilai terisi cocok dengan 3 sampel handoff: Bali → "Pemerintah Provinsi Bali",
  Pontianak → "Pemerintah Kota Pontianak", Minahasa Selatan → "Pemerintah Kabupaten Minahasa Selatan".
- Gerbang: `lint_sarmak_atomik.py` master → **exit 0, 837 LOLOS**; INDEX `8/8 batch lolos · master ✅ LOLOS`.
- Baseline PG: `uu23_lampiran_kewenangan` `count(*)` = **492**, distribusi **164/164/164** (terjaga).

**1b. Temuan baru: "2 dokumen tak terpetakan" adalah KONSOLIDASI by design, bukan berkas hilang.**
- `05_…Surat_Sekda…` (75 record) ber-ID `SARM-DAERAH-06-*` → berkasnya `SARM_DAERAH_06_Kalbar_clean.md`
  (konfigurasi `06` = `front=[D05], atomize=[D05, D06]`; konten Sekda terbukti ada di berkas itu).
- `29_…Perumahan…` (1 record) ber-ID `SARM-KL-28-030` → berkasnya `SARM_KL_28_Perumahan_Suplemen_clean.md`
  (konfigurasi `28` = `atomize=[H28, H29]`).
- Klaster `markdown/` memang **per-nomor kanonik**, bukan per-berkas-sumber; karena itu
  `SARM_KL_02_Kemhan` & `SARM_KL_14_Kemenhub_Suplemen` ada di klaster walau **nol record**.
- Manifest memetakan `dokumen_sumber` → berkas lewat **nomor sendiri**, sehingga kedua dokumen
  ter-flag `tak terpetakan`. **Keputusan pemilik diperlukan** (lihat §C): petakan ke berkas induk,
  atau hasilkan berkas berdiri-sendiri (berisiko menduplikasi konten 06/28).

### B.9 Hasil Fase 1b (`tak terpetakan` → 0) — SELESAI (opsi A, keputusan #18)

Perbaikan di `scripts/build_doc_manifest.py`:
- Nomor berkas kanonik setiap dokumen kini diturunkan dari **prefiks nomor ID record-nya**
  (`SARM-<KAT>-NN-`), bukan dari nomor di nama berkas dokumen (`own_number` vs `container_number`).
- Bila berbeda, entri manifest diberi penanda **`dikonolidasi_ke`** (mis. `DAERAH_06`, `KL_28`).
- Verifikasi awal atas **43 dokumen**: hanya **2** yang nomornya berbeda (`05`→`06`, `29`→`28`),
  semuanya **tak ambigu** (himpunan nomor tunggal) — jadi tidak ada remap tak sengaja.

Hasil (sebelum → sesudah):

| Item | Sebelum | Sesudah |
| :--- | ---: | ---: |
| `n_dokumen` | 41 | **43** |
| `n_record` | 761 | **837** (cocok master) |
| `n_lampiran` | 283 | **297** (cocok master) |
| `dokumen_tak_terpetakan` | 2 | **0** |
| `dikonolidasi` | — | **2** (`05`→`DAERAH_06`, `29`→`KL_28`) |

**Efek samping (perlu diperhatikan):** karena `05` & `29` mewarisi format artefak berkas induknya,
taksonomi sumbu B bergeser:

| Artefak | Dok (sebelum → sesudah) | Record | Lampiran |
| :--- | :--- | ---: | ---: |
| `ADA_KOLOM_EKSISTING` | 5 → 5 | 338 | 98 |
| `REDLINE_SEMULA_MENJADI` | 2 → **3** | 59 → **134** | 33 → **46** |
| `MATRIKS_USULAN_SAJA` | 24 → **25** | 285 → **286** | 142 → **143** |
| `NARATIF_TANPA_MATRIKS` | 10 → 10 | 79 | 10 |

Akibatnya **gerbang ketat ≥0,90 kini mencakup 8 dokumen / 472 record** (dulu 7 dok / 397 record).
Bila scope gerbang ingin tetap 7 dokumen, itu keputusan lanjutan (lihat §C).

### B.10 Hasil TASK-210 (berkas klaster nol-record) — KL-02 SELESAI, KL-14 menunggu keputusan

**Rekognisi Fase A (read-only, 2026-10-17).** Dua berkas ada di klaster `markdown/kl/` tetapi **0 record**
di master **dan** di semua batch. Akarnya berbeda:

| Berkas | Kode | Fakta isi | Akar nol-record | Klasifikasi |
| :--- | :--- | :--- | :--- | :--- |
| `SARM_KL_02_Kemhan_clean.md` | `SARM-KL-02` | **2 usulan nyata** (Pasal 10 ayat (1) & Pasal 49 ayat (3), `TETAP_DIPERTAHANKAN`), cocok dengan sumber `02_Kem_Pertahanan_sarmak_pdf.md` | Berkas + record dihasilkan **harness uji** `scripts/test_architecture_consistency.py` (bukan atomizer produksi); record-nya masuk `test_consistency_sarmak.jsonl` yang **bukan anggota `BATCH_FILES`** | **`ada-terlewat`** |
| `SARM_KL_14_Kemenhub_Suplemen_clean.md` | `SARM-KL-14` | **0 butir** — hanya surat pengantar (1 hal, tanpa tabel); matriks usulannya ada di berkas **15** (`SARM_KL_15`, 3 record, sudah di master) | Atomizer `squad4` menjalankannya mode `split` → 0 tabel atomizable → 0 record (**perilaku benar**) | **`nol-butir sah`** |

Catatan metodologis: `grep` berbasis-ripgrep default **mengabaikan `.gitignore`** (root meng-absenkan
`workspace/**`), sehingga `grep` tool atas `inputs/` bisa **false-negative**. Verifikasi harus memakai
`grep` shell atas path eksplisit atau hitung langsung via Python.

**Tindakan Fase B (keputusan #23, go-ahead pemilik).** `KL-02` dipromosikan ke produksi secara
**deterministik** (bukan menyalin fixture):

1. Generator baru **`scripts/batch_extract_pertahanan.py`** (mengikuti pola `batch_extract_infra_digital.py`)
   → merender `SARM_KL_02_Kemhan_clean.md` + menulis **`batch_kl_pertahanan.jsonl`** (2 record, lint `exit 0`).
2. `batch_kl_pertahanan.jsonl` ditambahkan ke **`BATCH_FILES`** (`compile_master_dataset.py`, 8→**9** batch).
3. Gerbang mutasi dijalankan: **kontrol determinisme** (`--apply` tanpa batch baru → master **byte-identik**,
   0 diff) → `--apply` final.

**Bukti (terverifikasi):**

| Item | Nilai |
| :--- | :--- |
| Diff master | `added = {SARM-KL-02-001, -002}`, `removed = {}`, **changed existing = 0** |
| Master | 837 → **839** record |
| `target_uu23` | BATANG_TUBUH 454 → **456** · LAMPIRAN_URUSAN **297** · KAJIAN_NARATIF **86** |
| `asal_instansi` kosong | **0** |
| Gerbang lint | master **✅ 839 LOLOS** · batch baru **✅ 2 LOLOS** · INDEX **9/9 batch lolos** |
| Baseline PG `uu23_lampiran_kewenangan` | `count(*)` **492** · **164/164/164** (terjaga) |
| Manifest | **44 dok · 839 record · 297 lampiran** · `tak_terpetakan = 0` · `dikonolidasi = 2` |
| Snapshot `inputs/` | `stage_inputs.py` → **COPY 3** (master json+jsonl, batch baru), SKIP 66 (clean.md KL-02 sudah identik → tak berubah) |
| Determinisme render | clean.md KL-02 **byte-identik** (`0af99f55…`) sebelum & sesudah |

**Belum diputuskan (keputusan pemilik):** (a) pendaftaran **`KL-14` sebagai nol-butir final** — manifest
diturunkan dari record, jadi perlu mekanisme entri eksplisit (mis. allowlist `NOL_BUTIR` +
`dikonolidasi_ke: KL_15`) di `build_doc_manifest.py`; (b) **isolasi output harness uji** — `test_architecture_consistency.py`
masih menulis ke path kanonik (`SARM_KL_02_Kemhan_clean.md`, `test_consistency_sarmak.jsonl`); meski kini
idempoten & tak masuk `BATCH_FILES` (tak ada risiko double-ingest), idealnya keluaran uji diarahkan ke dir
test/scratch agar tak bisa menimpa berkas produksi.

**Addendum — turunan hilir matriks redline (point a, 2026-10-17).** `sarmak_master_atomik` punya
turunan di luar proyek: rantai `generate_matriks_komparasi_redline_v4.py` (master → `workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md`)
→ `scripts/render_matriks_html.py` (MD → `storage/reports/matriks-komparasi-perubahan-uu23-redline.html`)
→ `scripts/publish_public.py` (`public/assets/…`) → `scripts/build_doc_html.py` (`storage/reports/arsip_html_publik/…`, disajikan `serve/` :8085 `/arsip/`).
Atas go-ahead pemilik, ketiga tahap dijalankan: **internal** (MD 837→**839**, storage HTML 839, redaksi PII aktif),
lalu **publikasi** — `publish_public.py` (→ `public/assets/…`, index registry; PII scan bersih) dan
`redact_html_dir.py --section arsip` (→ `storage/reports/arsip_html_publik/…`, disajikan `serve/` :8085 `/arsip/`).
Verifikasi per-record atas MD: **`added={SARM-KL-02-001,-002}` · `removed={}` · changed=0**; diff id-set HTML = **+2**.
Klaim basi "837 butir" di `public/manifest.json` summary & footer MD disegerkan ke **839**; aset publik lain
(`matriks-komparasi-uu23`, eksekutif, policy-brief, satria) **tak berubah** (byte-identik); `GET /arsip/…redline.html`
terbukti memuat `SARM-KL-02-001`. Efek samping sah: footer "instansi" 30→**41** (MD lama era Fase-0 dibangun dari
master pra-perbaikan `asal_instansi`; kini benar, data-driven).

### B.11 Hasil TASK-210 — `KL-14` = nol-butir sah (SELESAI, keputusan #24)

Verifikasi manual pemilik: `14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md` **hanya surat
pengantar** yang menautkan matriks usulan di berkas 15 — **tidak ada butir muatan** yang bisa
di-atomisasi. Karena itu **tidak ada data yang dikarang** (tidak menambah record kosong).

Mekanisme registrasi (aditif, tanpa mengubah agregat record): registry **`NOL_BUTIR`** di
`scripts/build_doc_manifest.py`. Manifest kini memuat array **`dokumen_nol_butir`** +
`summary.n_dokumen_nol_butir` / `summary.nol_butir` + `summary.catatan`.

| Item | Nilai |
| :--- | :--- |
| Entri | `14_…Kemenhub_Surat_Rakomendasi…` · `nol_butir: true` · `artefak_komparasi: TANPA_RECORD` · `status_triase: TERVERIFIKASI_NOL_BUTIR` · `merujuk_ke: KL_15` |
| Agregat record | **tidak berubah**: 44 dok · 839 rec · 297 lampiran · `tak_terpetakan = 0` |
| Sisa kandidat 0-record | 10 berkas = `front`/`narrative` **by-design** (dilipat ke berkas induk); tidak didaftarkan |

**Sisa item: tidak ada.** Isolasi output harness uji + pembersihan lain → **#25**.

## C. Menunggu keputusan pemilik

- ~~Urutan Fase 0 vs Fase 1~~ → **#15** — **Fase 0 SELESAI** (B.7).
- ~~Fase 1a (`asal_instansi`)~~ → **#17** — **SELESAI** (B.8).
- ~~Fase 1b (`tak terpetakan`)~~ → **#18** — **SELESAI** (B.9): opsi A, `tak terpetakan = 0`.
- ~~Lisensi repo toolkit~~ → **Apache-2.0** (dipilih pemilik; berkas `LICENSE` di repo remote).
- ~~Push repo toolkit~~ → **#19** — **SELESAI**: repo privat
  <https://github.com/asepsafrudin/evaluasi-uu-23-2014>, HEAD `1724f1d`, ahead/behind **0/0**,
  18 berkas / 0 berkas data, checklist `PUSH.md` §1 lulus sebelum push.
- ~~Scope gerbang ketat + metrik~~ → **#20** — **DIPUTUSKAN: P-A + M2** (pemilik menyetujui rekomendasi),
  dasar: [`docs/pertimbangan-gerbang-ketat.md`](pertimbangan-gerbang-ketat.md). Eksekusi metrik 3-kelas
  → **TASK-207**; **Fase 5 TASK-206 ditahan** sampai metrik baru berlaku.
  → **SELESAI (#29):** gate M2 **LULUS** (quote-fidelity 100,0%, 75/75; terburuk 97,3%);
  **TASK-207 selesai** dan **tahanan Fase 5 TASK-206 dilepas**.
- ~~Review berkas klaster nol-record (`KL-02` & `KL-14`)~~ → **#23 + #24** — **SELESAI**: `KL-02`
  dipromosikan ke produksi (master 837→839, §B.10); `KL-14` didaftarkan **nol-butir sah** (§B.11).
- ~~Isolasi output harness uji~~ → **#25** — **SELESAI**: `test_architecture_consistency.py` menulis ke
  `storage/…/test_output/`; pembersihan lain (label kanal `/dokumen/`, hapus rollback, arsip task) ikut di #25.
- **Tidak ada keputusan tertunggak** lain untuk proyek ini selain hal administratif: netralkan
  `upstream_root_default: /home/aseps/MCP` di `sources.json` toolkit **bila** repo itu dibuka publik.
- Repo toolkit **tidak dilacak git induk** (warisan `workspace/**`), jadi commit-nya hidup di `.git` sendiri.

## D. Pembagian dua direktori

| Direktori | Isi | Lacak git |
| :--- | :--- | :--- |
| `workspace/evaluasi-uu23-2014` | **Mesin + data**: `inputs/` beku, `manifests/`, `storage/` (atestasi, turunan), `tools/upstream/` | Tidak (di-absenkan root) |
| `workspace/evaluasi-uu23-2014-toolkit` | **Kode + metodologi**: harness, skema, stager, dok, templat | Ya — remote privat `asepsafrudin/evaluasi-uu-23-2014`, Apache-2.0 |

---

## Keputusan #30 — Null-exempt & status triase turunan (2026-10-20)

**Go-ahead pemilik:** "saya setuju rekomendasinya".

- Field kanonik bernilai `null`/kosong **tidak memerlukan** baris atestasi (null-exempt).
  Hanya field non-null yang wajib ber-verdict `SETUJU`/`KOREKSI`/`KOSONGKAN`.
- `scripts/build_doc_manifest.py` menurunkan `status_triase` dari atestasi aktif:
  `sha256_master` + `sha256_sumber` cocok, cakupan field wajib penuh, dan nol `FLAG`.
  Setiap entri kini memuat ringkasan `atestasi` (`n_field_wajib`, `n_field_teratestasi`,
  `n_baris_stale`, `n_flag`).
- Bukti: `SARM-DAERAH-07` menjadi `TERVERIFIKASI` dengan **5/5** field wajib
  (`usulan_norma_baru` null dikecualikan); 43 dokumen lain tetap `BELUM_DIVERIFIKASI`;
  atestasi invalid **0**.
- Batasan: binding atestasi masih memakai `sha256_master` global, sehingga mutasi master
  berikutnya membuat atestasi lama stale. Kandidat perbaikan: `sha256_record` (task lanjutan).
