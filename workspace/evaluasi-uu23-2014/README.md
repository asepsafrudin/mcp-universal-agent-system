# Evaluasi UU 23 2014

Proyek mandiri untuk **triase format, verifikasi manual (HITL), dan evaluasi** saran/masukan
revisi UU No. 23 Tahun 2014 — Pemerintah Pusat / Provinsi / Kabupaten-Kota.

> **Status:** `FASE_1_SELESAI` — bahan beku & tersegarkan, harness review terbangun & teruji,
> gerbang lint kanonik **hijau** (`788 record kanonik LOLOS`; **776 aktif**, **4 DIGABUNG**, **8 FRAGMEN**), `asal_instansi` **0** kosong,
> manifest **44/44 dokumen terpetakan** (`tak terpetakan = 0`). Verifikasi manual (HITL) berjalan:
> **1/44 dokumen `TERVERIFIKASI`** (`SARM-DAERAH-07` Kaltara, 5/5 field wajib; null-exempt).
> **Namespace LTM:** `shared_legal` (namespace lama `evaluasi_uu23` dibiarkan utuh).
> **Lokasi:** `workspace/evaluasi-uu23-2014` (slug; nama tampilan "Evaluasi UU 23 2014")

---

> **Mulai sesi baru?** Baca [`docs/lanjutan.md`](docs/lanjutan.md) lebih dulu — titik serah terima
> berisi status, berkas wajib dibaca, dan langkah berikutnya.
> **Menuntaskan task terbuka (TASK-211/212/213 + item parkir)?** Baca
> [`docs/sesi-penyelesaian-task-terbuka.md`](docs/sesi-penyelesaian-task-terbuka.md) — brief agenda bergerbang.

## 1. Mengapa proyek ini terpisah

Bahan masukan berasal dari **44 dokumen sumber** (18 Pemerintah Daerah + 26 Kementerian/Lembaga)
dengan format yang sangat beragam. Satu pipeline otomatis tunggal terbukti tidak memadai:
pegawai audit TASK-205 menyimpulkan **NO-GO** (konformansi ketat 30,7%), dan analisis Fase 1
TASK-206 menemukan akarnya adalah **mismatch kategori** — field `kewenangan_*` memuat
*usulan* pengusul, bukan salinan naskah asli.

Karena itu pekerjaan dipisah menjadi tahapan yang diverifikasi manusia, dimulai dari yang
paling seragam, bukan dipaksakan serentak.

---

## 2. Struktur

```
evaluasi-uu23-2014/
├── project.json              metadata + kebijakan proyek
├── README.md                 dokumen ini
├── AGENTS.md                 aturan operasional lokal
├── inputs/                   SNAPSHOT BEKU (jangan disunting tangan)
│   ├── SOURCES.json          manifest blok beku: path asal + sha256 + status
│   ├── master/               sarmak_master_atomik.{json,jsonl} + batches/
│   ├── baseline/             matriks_komparasi_lampiran_uu23.json (+ batang tubuh)
│   ├── naskah/               naskah asli UU 23/2014 (json + md)
│   ├── schema/               sarmak_atomik.schema.json
│   ├── markdown/daerah + kl/ 43 berkas sumber bersih (.md)
│   ├── referensi/            laporan audit/klasifikasi + SOP metodologi doc 10
│   └── raw/                  PDF mentah — TIDAK disalin default (lihat SOURCES.json)
├── manifests/
│   └── dokumen_sumber.json   manifest 44 dokumen + ringkasan per artefak komparasi
├── tools/upstream/           skrip audit upstream dibekukan apa adanya (provenance)
├── scripts/                  skrip proyek (stager + manifest)
├── review/                   HARNESS REVIEW HTML STATIS (terbangun — lihat review/README.md)
│   ├── build_review_page.py  generator halaman per dokumen
│   ├── atestasi.schema.json  skema keputusan
│   ├── validate_attestations.py  validasi skema + hash
│   ├── apply_attestations.py     terapkan (dry-run default)
│   └── out/                  halaman HTML hasil
├── serve/                    KANAL BACA STATIS (server read-only — lihat serve/README.md)
│   ├── serve_reports.py      app FastAPI + StaticFiles (port 8085)
│   └── README.md             rute, env, cara jalan
├── docs/                     catatan keputusan (docs/keputusan.md)
└── storage/                  HASIL KERJA — bukan source
    ├── attestations/         atestasi review (.jsonl) + contoh pilot
    ├── derived/              salinan dataset terkoreksi (dari --emit)
    └── reports/
```

**Prinsip:** `inputs/` beku & read-only; `storage/` untuk hasil; `scripts/`+`review/` untuk kode.

> **Catatan integritas:** root `.gitignore` sengaja meng-ignore `workspace/**` dan `storage/**`
> ("Machine / Engine Only"), sehingga **proyek ini tidak dilacak git**. Karena itu satu-satunya
> jaminan integritas adalah **hash di `inputs/SOURCES.json`** (68/68 terverifikasi), bukan riwayat git.
> Bila proyek ingin dipindah/berbagi, sertakan `inputs/SOURCES.json` agar bahan dapat ditemukan ulang
> dan diverifikasi.

## 3. Cara bahan dibekukan

Bahan diambil dengan stager yang reproducible (bukan `cp` manual):

```bash
.venv/bin/python scripts/stage_inputs.py            # salin bahan turunan (~19 MB)
.venv/bin/python scripts/stage_inputs.py --with-raw # sekaligus PDF mentah (~107 MB)
.venv/bin/python scripts/build_doc_manifest.py      # daftar ulang manifest dokumen
```

Hasil terakhir: **68 berkas terverifikasi (hash cocok), 0 absen, 3 dirujuk** — 15 berkas berubah
saat Fase 1a, kini semuanya `SKIP` (lihat `inputs/SOURCES.json`).

Berkas berukuran besar **dirujuk, tidak disalin**, agar tidak menggandakan data otoritatif:

| Bahan | Ukuran | Perlakuan |
|---|---|---|
| `storage/reports/gdrive_materi_uu23/` (PDF pemda) | 42 MB | dirujuk (path+hash). `--with-raw` untuk menyalin |
| `storage/raw_documents/uu23_regulasi_pdf/` (PDF BPK RI) | 65 MB | dirujuk (path+hash) |

Kode yang dipakai bersama **tidak** difork — hanya dirujuk di `SOURCES.json`:
`generate_matriks_komparasi_redline_v4.py` (resolver join kanonik) dan
`korespondensi-server/src/routers/evaluasi_uu23.py` (router HITL yang sudah ada).

## 4. Taksonomi: dua sumbu yang saling melengkapi

**Sumbu A — penandaan usulan** (SOP kanonik `docs/04-operations/10-metodologi-evaluasi-sumber-uu23.md`):
K/L menandai dengan *miring*, Pemda Tipe A dengan **merah**, Pemda Tipe B dengan **bold**,
Pemda Tipe C dengan tabel komparasi.

**Sumbu B — artefak komparasi yang benar-benar ada** (temuan audit; lihat `manifests/dokumen_sumber.json`):

| Artefak komparasi | Dok | Record | Lampiran | Redline per-sel mungkin? |
| :--- | ---: | ---: | ---: | :---: |
| `ADA_KOLOM_EKSISTING` | 5 | 338 | 105 | **Ya** |
| `REDLINE_SEMULA_MENJADI` | 3 | 134 | 46 | **Ya** |
| `MATRIKS_USULAN_SAJA` | 25 | 249 | 120 | Tidak |
| `NARATIF_TANPA_MATRIKS` | 11 | 67 | 0 | Tidak |
| **TOTAL** | **44** | **788** | **271** | — |

> Total 788 adalah record kanonik; **776 aktif**, **4 catatan DIGABUNG** ke `pokok_masalah` matriks (TASK-226/231), dan **8 fragmen non-usulan** (TASK-228/229). Rincian per-artefak mengikuti `manifests/dokumen_sumber.json`. TASK-232 memindahkan 10 record naratif KL-07 (Kemnaker) dari `LAMPIRAN_URUSAN` ke `KAJIAN_NARATIF`; lampiran total/aktif menjadi **271/259**.

**Konsekuensi kerja:** hanya **8 dari 44 dokumen (18%)** yang benar-benar melampirkan naskah
komparasi. Matriks komparasi per-sel hanya bermakna untuk kedelapan dokumen ini; sisanya hanya
dapat dibandingkan sebagai *usulan* terhadap baseline PUU. Dua di antaranya (`05` Surat Sekda
Kalbar, `29` Perumahan) adalah **komponen ter-konsolidasi** yang mewarisi format berkas induknya
(lihat §6.1 dan `dikonolidasi_ke` di manifest).

## 5. Urutan kerja yang direncanakan (mudah → sukar)

Dalam setiap tahap: triase manual → verifikasi field → atestasi ke `storage/attestations/`.

1. **Pilot**: 1 dokumen terkecil (naratif) untuk membuktikan loop review.
2. **NARATIF_TANPA_MATRIKS** (11 dok, 67 record) — bentuk paling seragam.
3. **MATRIKS_USULAN_SAJA** (25 dok, 249 record) — volume terbesar, bentuk uniform.
4. **ADA_KOLOM_EKSISTING + REDLINE_SEMULA_MENJADI** (8 dok, 472 record) — hanya di sini
   metrik ketat (≥0,90) bermakna, karena ada kebenaran acuan.

> **Catatan gerbang ≥0,90:** definisi **scope & metriknya sedang diputuskan** — lihat
> [`docs/pertimbangan-gerbang-ketat.md`](docs/pertimbangan-gerbang-ketat.md). Temuan penting:
> skrip gerbang tidak membaca manifest (seleksi lewat `target_uu23 == LAMPIRAN_URUSAN` → 259 record /
> 492 atom), dan target ≥0,90 pada definisi sekarang **terbukti tidak tercapai** (proyeksi terbaik 56,8%).

## 6. Temuan terbuka pada bahan

1. ~~**2 dokumen "tak terpetakan"**~~ — **SELESAI (Fase 1b, 2026-10-16)**. Ternyata **KONSOLIDASI
   by design**, bukan berkas hilang: `05_…Surat_Sekda…` (**75** record) ber-ID `SARM-DAERAH-06-*`
   (kontennya di `SARM_DAERAH_06_Kalbar_clean.md`) dan `29_…Perumahan…` (1 record) ber-ID
   `SARM-KL-28-030` (di `SARM_KL_28_Perumahan_Suplemen_clean.md`). `build_doc_manifest.py` kini
   menurunkan nomor berkas dari **prefiks ID record** dokumen itu dan menandai komponen dengan
   `dikonolidasi_ke`. Hasil: manifest **43/43 dokumen terpetakan** (`tak terpetakan = 0`),
   837 record, 297 lampiran (→ **44/44 · 839 record** lewat keputusan **#23**, `KL-02`;
   kini **825** pasca dedup **#27**).
   Efek samping: `05` & `29` mewarisi format artefak berkas induknya
   → taksonomi §4 bergeser (REDLINE 2→3 dok, MATRIKS_USULAN 24→25 dok; gerbang ketat 7→**8** dok).
2. ~~**275 record Pemerintah Daerah ber-`asal_instansi` kosong**~~ — **SELESAI (Fase 1a, 2026-10-16)**.
   Diperbaiki **di sumber**: `atomize_saran_kl_squad2.py` kini menurunkan instansi secara
   deterministik dari frontmatter hulu (`asal_lembaga` → `asal_daerah` + prefiks "Pemerintah ").
   Bukti: 275 record di **12 dokumen** terisi; diff batch **dan** master = **hanya** field
   `asal_instansi`, 0 field lain berubah. Semula hanya tercatat 73 record / 9 dokumen.
3. **Atribut `is_usulan_baru_bold/merah/miring` tidak ada sama sekali** di dataset, padahal
   SOP doc 10 §2.3 mewajibkannya — protokolnya belum diimplementasikan.
4. ~~**`scripts/lint_sarmak_atomik.py` tidak menegakkan skema**~~ — **SELESAI (Fase 0, 2026-10-16)**.
   Linter kini memuat `config/schemas/sarmak_atomik.schema.json` dan menegakkan `required`,
   `minLength`, `enum`, `pattern`, `type`, serta `anyOf` konten substantif via jsonschema Draft-07,
   dengan rekap pelanggaran per field. Bukti: master → **exit 1, 275 pelanggaran**
   (`asal_instansi=275`); `batch_daerah_squad1` tetap LOLOS. Sebelumnya linter mengklaim
   "837 record LOLOS" secara keliru karena `SCHEMA_PATH` dideklarasikan tetapi tidak pernah dipakai.
   Bila berkas skema hilang, linter jatuh ke mode legacy **dan** memperingatkannya ke stderr.
5. **Skrip upstream punya path absolut bawaan** (`BASE = /home/aseps/MCP`) sehingga salinannya
   masih membaca data kanonik, bukan `inputs/`. Perlu diparameterkan sebelum dipakai sebagai
   toolchain proyek (lihat `tools/upstream/`).
6. **Namespace LTM di SOP doc 10** menyebut `evaluasi_uu23`, yang bukan bagian taksonomi resmi
   `puu:*`/`shared_*` dan bukan `default` — perlu diselaraskan sebelum menulis memori.
7. ~~**Berkas klaster "nol-record" (`KL-02`/`KL-14`)**~~ — **SELESAI (#23/#24, 2026-10-17)**.
   `KL-02` (2 usulan nyata yang telanjur hanya jadi fixture uji) dipromosikan ke produksi → master **839**;
   `KL-14` terverifikasi **nol-butir sah** (surat pengantar; matriksnya di berkas 15) → didaftarkan lewat
   registry **`NOL_BUTIR`** di `scripts/build_doc_manifest.py` (manifest: array `dokumen_nol_butir` bertanda
   `nol_butir: true` + `merujuk_ke`, tanpa mengubah agregat record). Detail §B.10/§B.11 `docs/keputusan.md`.

## 7. Harness review (HITL)

Harness = **generator HTML statis** (tanpa layanan/port baru, tanpa rujukan jaringan).
Detail lengkap di `review/README.md`. Alur singkat:

```bash
P=/home/aseps/MCP/.venv/bin/python
$P review/build_review_page.py --list
$P review/build_review_page.py --doc SARM_DAERAH_07_Kaltara   # -> review/out/*.html
# putuskan tiap field di peramban, ekspor JSONL -> storage/attestations/
$P review/validate_attestations.py 'storage/attestations/*.jsonl'
$P review/apply_attestations.py    'storage/attestations/*.jsonl'   # dry-run default
```

Pilot `SARM_DAERAH_07_Kaltara` sudah menutup loop: build (18 KB, 0 rujukan eksternal) →
validasi 6 atestasi (6 sah) → dry-run (1 koreksi, 1 `FLAG`, 0 tulis) → `--emit`.
Jalur negatif juga terbukti menggigit: hash basi ditolak, `KOREKSI` tanpa `nilai_koreksi`
ditolak, `--apply` tanpa `--target` ditolak.

> **Berbeda dari harness ini:** **TASK-208** menambahkan **versi HTML read-only per dokumen**
> (tanpa panel verdict) + indeks, dan **TASK-209** menyajikannya lewat **server statis proyek**
> (`serve/`, port 8085) bersama arsip matriks/laporan — lihat `docs/keputusan.md` #21 (D1–D5) & #22,
> serta `serve/README.md`. Harness tetap statis; server hanya menyajikan berkas HTML turunan (read-only).
>
> **TASK-214 — tabel matriks verbatim:** untuk dokumen bertipe matriks, halaman HTML dapat
> menambahkan seksi **“Matriks Sumber (Verbatim)”** yang merender **tabel markdown berkas sumber**
> (bukan rekonstruksi dari record). Perintah:
> ```bash
> P=/home/aseps/MCP/.venv/bin/python
> $P scripts/build_doc_html.py --slug SARM_DAERAH_16_Kulon_Progo --source-tables --redact \
>    --out storage/reports/saran_masukan_html_publik
> $P scripts/build_doc_html.py --verify --slug SARM_DAERAH_16_Kulon_Progo   # sel tabel ikut diuji
> ```

## 8. Aturan singkat

- **Jangan** sunting `inputs/`; regu bahan lewat `stage_inputs.py`.
- **Jangan** menulis hasil ke `scripts/`/`review/`; hasil -> `storage/`.
- Setiap mutasi dataset/DB: `.bak` + dry-run default + `--apply` + persetujuan eksplisit.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python`.

## 9. Riwayat

| Tanggal | Peristiwa |
| :--- | :--- |
| 2026-10-16 | Proyek dibuat; bahan dibekukan (68 berkas, 0 absen, hash 68/68 cocok); manifest 41 dokumen terbit |
| 2026-10-16 | Fase 2 selesai: harness review HTML statis terbangun & teruji lewat pilot Kaltara (loop tertutup, jalur negatif menggigit) |
| 2026-10-16 | Fase 0 selesai: linter menegakkan skema kanonik (master → 275 pelanggaran terbuka, exit 1); `INDEX.md` diregenerasi dari data + verdict linter nyata; mutasi master kini opt-in `--apply` |
| 2026-10-16 | Fase 1a selesai: `asal_instansi` 275 → **0** (12 dokumen) diperbaiki di sumber atomizer; diff **hanya** `asal_instansi`; gerbang lint **hijau**; baseline PG 492 + 164/164/164 terjaga |
| 2026-10-16 | Fase 1 selesai: `build_doc_manifest.py` mengenali **komponen ter-konsolidasi** (dari prefiks ID record + `dikonolidasi_ke`); manifest **43/43 dokumen terpetakan**, `tak terpetakan = 0`, 837 record / 297 lampiran |
| 2026-10-17 | **TASK-208** Fase 0 & 1 selesai: generator `scripts/build_doc_html.py` (reuse parser) → 10 halaman NARATIF + indeks; verbatim check 10/10 |
| 2026-10-17 | **TASK-209** Fase 2' selesai: server statis proyek `serve/serve_reports.py` (port 8085 terdaftar); kanal publikasi dialihkan dari `/public` ke server proyek (keputusan #22); pilot `/public` direvert |
| 2026-10-17 | **TASK-210** Fase B selesai: `KL-02` (Kemhan, 2 usulan) dipromosikan ke produksi lewat generator deterministik `scripts/batch_extract_pertahanan.py` + `batch_kl_pertahanan.jsonl` (keputusan #23); master 837→**839**, lint **hijau**, baseline PG 492 terjaga, manifest **44 dok**; `KL-14` (nol-butir sah) menunggu keputusan pemilik |
| 2026-10-17 | **TASK-210 `KL-14`** (#24) selesai: nol-butir sah terdaftar di manifest via registry `NOL_BUTIR` (`dokumen_nol_butir`, `merujuk_ke: KL_15`, agregat record tak berubah). Kanal publik matriks redline (turunan master) disegerkan ke **839** (`public/assets` + arsip `serve/` :8085) |
| 2026-10-17 | **TASK-212** (#27) selesai: dedup 14 record ganda (KL-17 ×11, KL-26 ×3) lewat perbaikan fallback atomizer; master **839 → 825**; manifest **44/825/297**; lint **825 LOLOS**; PG 492 tetap; snapshot, redline publik, dan 43 halaman dokumen disegarkan; auditor `audit_record_ganda.py` **exit 0** |
| 2026-10-17 | **TASK-215** (#28) selesai: enum **`RELOKASI`** + field `pindah_ke`; 11 record tier A/D direlabel (`PENGHAPUSAN`/`RESTRUKTURISASI`/`MODIFIKASI` → `RELOKASI`), 4 guard lint; agregat tetap **825**; container & halaman publik menampilkan `Arah Pindah`; pipeline `compile --apply` deterministik |
| 2026-10-19 | **TASK-226** selesai: rekonsiliasi matriks–catatan (anti-double-counting). Pilot G `08-160→08-067`, `08-161→08-068`, `08-162→08-069`; 3 catatan `DIGABUNG`, `pokok_masalah` matriks terisi; total **787**, aktif **784**; skema/linter mengenali provenance; atomizer tidak lagi triplikasi; Markdown/HTML/publikasi/arsip/manifest diregenerasi (G **21 baris/9 warning**, publik = arsip, PII 0) |
| 2026-10-19 | **TASK-228** selesai: 4 fragmen section P `08-173..176` (phantom sel matriks `08-080/081`) direklasifikasi `FRAGMEN` + `fragmen_dari`; total **787**, aktif **780**, DIGABUNG **3**, FRAGMEN **4**; 0 teks hilang; 4 baris phantom hilang dari render; G tetap 21/9; publik = arsip; PII 0 |
| 2026-10-19 | **TASK-229** selesai: 4 fragmen lanjutan `08-170/171/172` (section M) + `08-177` (section BB) direklasifikasi `FRAGMEN`; total **787**, aktif **776**, DIGABUNG **3**, FRAGMEN **8**; 0 teks hilang; 4 baris phantom hilang; G tetap 21/9; publik = arsip; PII 0 |
| 2026-10-19 | **TASK-230** selesai: rekonstruksi lintas-halaman `Pengelolaan Hutan` (08-094) dari PDF Sulsel 93–96 dan baseline BB dari UU 23/2014 430–432; proposal a–k & naskah asli a–h tampil penuh; counts tetap **787/776/3/8**; G 21/9; publik = arsip; PII 0 |
| 2026-10-19 | **TASK-231** selesai: rekonstruksi EE Perindustrian 10 baris dari PDF Sulsel 106–117; 08-116/117/118 dilengkapi, `08-179` Infrastruktur ditambah, 08-115..120 dikembalikan ke matriks, catatan DD `08-178` DIGABUNG ke `08-110/111`, baseline baris 1–3 diperbaiki; guard `| 1 |` + expected-entity manifest; total **788**, aktif **776**, DIGABUNG **4**, FRAGMEN **8**; G 21/9; PII 0 |
| 2026-10-19 | **TASK-232** selesai: 10 record naratif KL-07 (Kemnaker, Lampiran II) direklasifikasi `LAMPIRAN_URUSAN` → `KAJIAN_NARATIF`; atomizer mendeteksi tabel `GAMBARAN MASALAH/RUMUSAN PENGUATAN/URGENSI`; generator menolak fuzzy label `Sub bidang …` tanpa `naskah_asli_ref`; target **444/259/73**, lampiran total/aktif **271/259**, G **11 baris/7 warning**; total **788**, aktif **776**, DIGABUNG **4**, FRAGMEN **8**; HTML publik = storage, arsip paritas 776 ID; PII 0 |
| 2026-10-20 | **TASK-236** selesai: audit fidelitas `SARM-DAERAH-07-001` (rujukan 736→`BAB II jo. BAB VI`, duplikasi `usulan_norma_baru`→null), koreksi Bagian I (nomor `100.1-3/5255/SETDA-I`, lampiran `-`), sidecar metadata Zona I + provenance/varian OCR, higiene atestasi (`--min-rows`, karantina non-atestasi), null-exempt + status triase turunan; Kaltara **TERVERIFIKASI** 5/5 field; 43 dok lain BELUM; lint 788/275 LOLOS; pytest 16 passed |
| 2026-10-20 | **TASK-236 lanjutan** — `/arsip/` dijadikan **project-scoped** dan disusutkan menjadi **1 artefak**: `matriks-komparasi-perubahan-uu23-redline.html`; `matriks-komparasi-uu23.html` serta metadata Zona I tidak ditampilkan (metadata terwakili `/dokumen/SARM_DAERAH_07_Kaltara.html`); SATRIA/laporan/policy brief tetap di luar arsip proyek; registry global `public/` utuh; PII 0 |
| 2026-10-20 | **TASK-236 lanjutan** — `/review/` dipisah **antrean vs riwayat**: hanya `BELUM_DIVERIFIKASI` tampil; Kaltara `TERVERIFIKASI` dipindah ke `review/arsip/` + `storage/reports/review_html_arsip/`; route `/review/riwayat/` di-mount terpisah; `/review/` menampilkan “Tidak ada antrean review” + tautan riwayat; URL review lama 404; sidebar anti-duplikasi (panel seksi aktif tidak diulang) + `box-sizing`; PII 0 |
| 2026-10-20 | **TASK-236 lanjutan** — Landing `/` menjadi **dashboard ringkas**: 6 kartu, progres HITL, sebaran artefak/target/kategori, kesehatan data, akses cepat, artifact terbaru; cache `storage/reports/dashboard_status.json`; sidebar landing tanpa panel duplikat; PII 0 |
