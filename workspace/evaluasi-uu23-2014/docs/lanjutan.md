# Lanjutan — Titik Serah Terima

> **🟢 SELESAI DIEKSEKUSI (2026-10-20) — TASK-238: renderer strict + publikasi.**
> Baca `tasks/01_active/TASK-238-renderer-matriks-strict-uu23.md` dan
> [`prompt-sesi-239-renderer-strict.md`](prompt-sesi-239-renderer-strict.md).
> - Renderer membaca `storage/reports/strict-presentasi.jsonl` (778 ID unik) dan menghasilkan
>   **I 158 · II 206 · K1 75 · K2 116 · K3 99 · K4 124 = 778**; I/II hanya teks normatif
>   (tanpa fallback, tanpa label rekomendasi), K2–K4 dikelompokkan per lokus + badge.
> - Dry-run: `/tmp/matriks-strict/`; diff: `storage/reports/task-238-diff-strict.{json,md}`
>   — **364 tetap · 414 pindah · 0 hilang · 0 baru · 0 mismatch**.
> - Test: `workspace/evaluasi-uu23-2014/tests` **25 passed**; test repo generator **34 passed**.
> - **Publikasi selesai** (setelah persetujuan): backup `storage/backups/task-238-20261020_215733/`;
>   matriks publik/arsip kini versi strict; `/dokumen` `/arsip` `/review` **HTTP 200**; PII **0**.
> - 7 keputusan legal masih menunggu di `storage/reports/decision-sheet.html`; sisa **38 HITL**,
>   **25 `PERLU_KEPUTUSAN`**, **13 `KEWENANGAN_PARSIAL`** (tidak berubah oleh task ini).
> - Laporan: `storage/reports/task-238-laporan-eksekusi.md`.

> **🟢 Sesi terbaru (2026-10-20) — TASK-237 SELESAI DIEKSEKUSI.** Rekonsiliasi Jatim 02
> sudah **dimutasi bergerbang** (dry-run → backup → apply).
> - Master **788 → 791**; Jatim **98 → 101** (100 aktif + 1 `FRAGMEN`).
> - 072/073 → `LAMPIRAN_URUSAN`; inline 047–049/067 dipisah; 092 → Pendidikan/Seni dan Budaya.
> - Narasi → `KAJIAN_NARATIF` **100** dan **101**; 027 = `FRAGMEN` dari 026.
> - Backup: `storage/backups/task-237-20261020-151444/`.
> - Gate: lint master **791 LOLOS** · manifest **LULUS** (791 record / 273 lampiran /
>   `tak_terpetakan=0`) · sidecar **LULUS** · pytest **16 passed** · PII **0** ·
>   `/dokumen`, `/arsip`, `/review` **HTTP 200**.
> - Laporan lengkap: [`task-237-laporan-eksekusi.md`](../storage/reports/task-237-laporan-eksekusi.md).
> - Task: `tasks/01_active/TASK-237-implementasi-rekonsiliasi-jatim-02.md`.
>
> **Caveat sudah ditutup (2026-10-20):**
> 1. **Matriks publik diregenerasi** — **778** butir (I/II/II-C/III = 316/261/75/126);
>    072/073 masuk Huruf Y, 092 pindah ke Huruf A, 100/101 masuk kajian. Diff 19/21 baris,
>    non-Jatim hanya renumbering. Arsip HTTP 200, PII 0.
> 2. **Atestasi `DAERAH-07` direbase** — 5 baris, 0 field berubah, `TERVERIFIKASI` pulih **1**.
> 3. **Flag `ZERO ENTITY LOSS` batch selesai** — `Akreditasi` (baris kosong, allow-list) dan
>    `Infrastruktur Industri` (record `DAERAH-08-179` hilang dari batch, sudah disinkronkan).
>    Batch kini **341 LOLOS**; master **791 LOLOS**.
>
> **Tersisa:** verifikasi owner atas 7 record berubah + 3 record baru, lalu tutup task.
>
> **Peta HITL 43 dokumen berikutnya:** [`hitl-review-map.md`](../storage/reports/hitl-review-map.md)
> — 3.792 keputusan field, 4 gelombang, 42 batch ≤120 keputusan, 42 sidecar Zona I belum ada.
> Catatan di bawah adalah status historis s.d. 2026-10-17.

> **Baca berkas ini lebih dulu** di sesi baru. Isinya cukup untuk melanjutkan tanpa membaca ulang
> percakapan sebelumnya. Diperbarui: **2026-10-17 (TASK-216 Fase 0–5 + TASK-217 Fase 0–4)**.
> **Akan verifikasi manual Jatim?** langsung buka
> [`sesi-verifikasi-manual-jatim-matriks.md`](sesi-verifikasi-manual-jatim-matriks.md) (checklist 99 record).

> **✅ Status terbaru (2026-10-17):** **TASK-216 Fase 0–5 SELESAI** dan **TASK-217 Fase 0–4
> SELESAI**. Matriks **802 record** sudah **dipublikasikan** (public + arsip, HTTP 200, PII 0).
> KL-28 bersih: **7 record** (`030–036`), 29 fragmen lama dikarantina. 99/99 Jatim terjaga
> (147 kemunculan). **Publikasi tidak lagi ditahan.** Handoff lengkap di **§9**.
> **Sesi berikutnya (TASK-218):** analisis **242 residu Bagian III**; inventaris
> read-only siap; eksekusi menunggu keputusan **D1–D5** di **§10**.

## 1. Status saat ini

| Item | Keadaan |
| :--- | :--- |
| Fase bahan (snapshot) | **SELESAI** — 68 berkas terverifikasi; pasca Fase 1 semua `SKIP` (0 COPY, 0 absen) |
| Fase 2 (harness review) | **SELESAI & TERUJI** — pilot 1 dokumen, loop tertutup, jalur negatif menggigit |
| Fase 0 (gate lint + klaim INDEX) | **SELESAI** — linter menegakkan skema; `INDEX.md` jujur; mutasi master opt-in `--apply` |
| Fase 1a (`asal_instansi`) | **SELESAI** — 275 → **0**, diperbaiki di sumber; diff hanya `asal_instansi` |
| Fase 1b (2 dokumen "tak terpetakan") | **SELESAI** — opsi **A**: manifest mengenali komponen ter-konsolidasi |
| **Fase 1 (gate lengkap)** | **SELESAI** — lint **hijau (825 record)** · `asal_instansi` 0 · `tak terpetakan` 0 · baseline PG terjaga |
| **Dedup record ganda (#27)** | **SELESAI** — master **839 → 825**; KL-17/26 bersih; auditor exit 0 |
| **Arah pindah (#28)** | **SELESAI** — `RELOKASI` + `pindah_ke`; 11 record (tier A/D); guard lint |
| **Keputusan gerbang ≥0,90** | **SELESAI #20 + #29** — scope **P-A** (297 record / 492 atom) + metrik **M2** (3 kelas); **TASK-207 selesai**; gate M2 **LULUS** (quote-fidelity 100,0%); **Fase 5 TASK-206 dilepas** |
| Repo toolkit | **TER-PUSH** ke <https://github.com/asepsafrudin/evaluasi-uu-23-2014> (privat, Apache-2.0) · HEAD `1724f1d` · ahead/behind **0/0** · 18 berkas, 0 data |
| Verifikasi manual (HITL) & gerbang ketat | **SESI JATIM SIAP** — [`sesi-verifikasi-manual-jatim-matriks.md`](sesi-verifikasi-manual-jatim-matriks.md); checklist `storage/reports/verifikasi_jatim_matriks.csv` (99 record) |
| **TASK-216 (2026-10-17)** | **COMPLETED; Fase 0–5 SELESAI** — 12 record dipetakan; renderer + 15 unit test; matriks **802** dipublikasikan; 99/99 Jatim, PII 0, HTTP 200 |
| **TASK-217 (2026-10-17)** | **COMPLETED; Fase 0–4 SELESAI** — 29 fragmen dikarantina; dokumen 28 direkonstruksi **6 baris × 10 kolom**; **6 record baru 031–036**; publikasi terbit |

**Tidak ada hold publikasi.** Handoff lengkap di **§9**. Aman membuka sesi baru.

## 2. Berkas yang wajib dibaca (urutan ini)

1. `docs/keputusan.md` — **29 keputusan final** + temuan B.1–B.11 + daftar menunggu keputusan.
2. `README.md` — struktur, temuan terbuka (§6), urutan kerja (§5), taksonomi (§4).
3. `review/README.md` — cara pakai harness (di toolkit, bukan di sini).
4. `manifests/dokumen_sumber.json` — **44 dokumen**: `artefak_komparasi`, `dikonolidasi_ke`, hash.
5. `inputs/SOURCES.json` — asal-usul & hash tiap bahan.
6. `docs/pertimbangan-gerbang-ketat.md` — bahan pertimbangan keputusan gerbang ≥0,90
   (opsi P-A/P-B/P-C × M1/M2/M3, checklist K1–K4). **Baca ini sebelum menyentuh TASK-206 Fase 5.**
7. `docs/sesi-verifikasi-manual-jatim-matriks.md` — sesi verifikasi manual **`02_Jatim_Matriks`**
   pada matriks arsip (URL, peta bagian, checklist, jebakan redaksi).

## 3. Lingkungan

- Interpreter: `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).
- **Proyek ini tidak dilacak git** — root `.gitignore` meng-absenkan `workspace/**`. Integritas
  bergantung pada hash di `inputs/SOURCES.json`, bukan riwayat git.
- Toolkit (kode) ada di repo mandiri: `../evaluasi-uu23-2014-toolkit`, remote
  <https://github.com/asepsafrudin/evaluasi-uu-23-2014> — **nama repo GitHub beda dari nama
  direktori lokal** (`evaluasi-uu-23-2014` vs `evaluasi-uu23-2014-toolkit`); jangan tertukar.
  Env: `EVALUASI_UU23_PROJECT`, `MCP_ROOT`.
- Skema kanonik: `config/schemas/sarmak_atomik.schema.json`; linter: `scripts/lint_sarmak_atomik.py`.
- Dataset kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`.
- **Setiap kali dataset kanonik diregenerasi, snapshot `inputs/` jadi basi** — segarkan dengan
  `.venv/bin/python scripts/stage_inputs.py` (idempoten; hash sama = SKIP). Sudah dilakukan pasca 1a.
- **Atomizer `scripts/atomize_saran_kl_squad2.py` deterministik** (diuji: squad 2/3/4/5 dijalankan
  ulang → output identik byte-per-byte). Aman dipakai untuk regenerasi.
- **Manifest builder** (`scripts/build_doc_manifest.py`) menurunkan berkas kanonik tiap dokumen dari
  **prefiks nomor ID record-nya** (`SARM-<KAT>-NN-`), bukan dari nomor di nama berkas — agar komponen
  ter-konsolidasi tetap terpetakan.
- **Push toolkit** memakai credential helper (`scripts/git_credential_helper.sh` → PAT dari
  `config/env/.env.integrations`); remote URL tetap bersih, token **tidak** ditanam di `.git/config`.

## 4. Fase yang telah selesai

### Fase 0 — gate lint bermakna (SELESAI, tanpa mutasi)
Detail + bukti di `docs/keputusan.md` §B.7. Linter `scripts/lint_sarmak_atomik.py` kini memuat skema
kanonik dan menegakkan `required`/`minLength`/`enum`/`pattern`/`type`/`anyOf` via jsonschema Draft-07,
memberi verdict dari exit code sungguhan (sebelumnya `SCHEMA_PATH` dideklarasikan tapi tak dipakai).
`INDEX.md` dihitung dari data; mutasi master opt-in `--apply`.

### Fase 1a — `asal_instansi` 275 → 0 (SELESAI, memutasi; detail §B.8)
- **Diperbaiki di sumber**, bukan ditambal di hilir: `atomize_saran_kl_squad2.py` → helper
  `instansi_from_fm()` menurunkan instansi deterministik dari frontmatter hulu
  (`asal_lembaga` → `asal_daerah` + prefiks `"Pemerintah "`).
- Urutan eksekusi (bila perlu diulang): uji determinisme → perbaiki sumber → regenerasi batch squad5
  → verifikasi diff **hanya** `asal_instansi` → `compile_master_dataset.py --apply` (yang menjalankan
  enrichment + reklasifikasi) → verifikasi delta → re-stage snapshot.
- Bukti: diff per-field batch & master = `{'asal_instansi': 275}`, **0 field lain**; 275 record di
  **12 dokumen**; sisa kosong 0; `target_uu23` tetap 454/297/86; lint master **exit 0**;
  baseline PG `count(*)` = **492**, distribusi **164/164/164**.

### Fase 1b — 2 dokumen "tak terpetakan" (SELESAI, opsi A; detail §B.9)
Keduanya **konsolidasi by design**, bukan berkas hilang:

| Dokumen | Record | ID record | Berkas kanonik tempat kontennya berada |
| :--- | ---: | :--- | :--- |
| `05_…Kalbar_Surat_Sekda…` | 75 | `SARM-DAERAH-06-*` | `SARM_DAERAH_06_Kalbar_clean.md` |
| `29_…Perumahan…` | 1 | `SARM-KL-28-030` | `SARM_KL_28_Perumahan_Suplemen_clean.md` |

`build_doc_manifest.py` kini memetakan ke berkas induk + menandai `dikonolidasi_ke`, sehingga
**`tak terpetakan = 0`** tanpa berkas baru dan tanpa duplikasi. Manifest: **43 dokumen / 837 record /
297 lampiran** (sebelumnya 41/761/283 karena kedua dokumen tak terhitung).

**Efek samping yang perlu diingat:** `05` & `29` mewarisi format artefak berkas induknya, sehingga
taksonomi §4 README bergeser — `REDLINE_SEMULA_MENJADI` 2→**3** dok / 59→**134** record;
`MATRIKS_USULAN_SAJA` 24→**25** dok / 285→**286** record. Artinya **gerbang ketat ≥0,90 kini
mencakup 8 dokumen / 472 record** (dulu 7 dok / 397 record). Ini konsekuensi dari keputusan #18 —
bila scope gerbang ingin tetap 7, putuskan di sesi berikutnya.

### Fase 1c — rilis toolkit (SELESAI)
- Remote dibuat pemilik (`asepsafrudin/evaluasi-uu-23-2014`, **privat**) dengan berkas `LICENSE`
  (Apache-2.0). Toolkit **di-rebase di atas commit LICENSE** (bukan force-push) → riwayat linear,
  lisensi utuh: `d589a9e Initial` → `f35b9ff feat: toolkit…` → `622ac27 docs: lisensi & remote`.
- Checklist `PUSH.md` §1 dijalankan **sebelum** push: 18 berkas, `.git` 396K, tanpa id_usulan nyata,
  kredensial, nama instansi, atau berkas data (`inputs/`, `storage/`, `*.jsonl`, `*.bak`, `.env*`
  terabaikan oleh `.gitignore`).
- Bukti pasca-push: `git ls-remote` cocok, ahead/behind **0/0**, pohon remote **18 berkas**,
  **0 berkas data**, `LICENSE` ada.
- **Port konsolidasi ke toolkit** (`1724f1d`): salinan portabel `scripts/build_doc_manifest.py`
  di toolkit di-sinkronkan dengan logika Fase 1b (`container_number` / `dikonolidasi_ke`) — supaya
  clone di mesin lain tidak mengulang masalah "tak terpetakan". **Diverifikasi identik**: kedua
  salinan menghasilkan manifest yang sama persis (selain `timestamp`); `ruff` bersih; override
  `EVALUASI_UU23_PROJECT` tetap bekerja.
- Diketahui masih ada divergensi lain (bukan bawaan perubahan ini): salinan toolkit **tidak**
  melaporkan `is_usulan_baru_*` seperti versi proyek — versi toolkit sengaja lebih generik.

### Gate Fase 1
| Item gate | Target | Hasil |
| :--- | :--- | :--- |
| `asal_instansi` kosong | 275 → 0 | **0** ✓ |
| `dokumen_tak_terpetakan` | 2 → 0 | **0** ✓ |
| Gerbang lint (`lint_sarmak_atomik.py`) | hijau | master `✅ 837 LOLOS` · 8/8 batch ✓ |
| Baseline PG `uu23_lampiran_kewenangan` | `count(*)` 492 tetap | **492** · 164/164/164 ✓ |
| Mismatch JSON↔PG | (TASK-206 Fase 4) | **11** — bukan scope Fase 1 |

## 5. Urutan kerja berikutnya (belum dijalankan)

Per keluarga format, mudah → sukar (README §5): pilot → `NARATIF_TANPA_MATRIKS` (10 dok/79 rec) →
`MATRIKS_USULAN_SAJA` (25 dok/263 rec) → `ADA_KOLOM_EKSISTING + REDLINE` (**8 dok/472 rec**).
Dalam tiap tahap: triase manual → verifikasi field lewat harness → atestasi ke `storage/attestations/`.

> **Catatan:** urutan di atas adalah kerja **verifikasi manual (HITL)**. **TASK-207 sudah selesai**
> (gate M2 **LULUS**, keputusan #29) — **Fase 5 TASK-206 tidak lagi ditahan**. Sesi verifikasi
> terarah untuk dokumen **`02_Jatim_Matriks`** sudah disiapkan di
> [`sesi-verifikasi-manual-jatim-matriks.md`](sesi-verifikasi-manual-jatim-matriks.md).
> **Matriks TASK-216 sudah terbit 2026-10-17** (802 record; 99/99 Jatim; PII 0); verifikasi
> visual `02-088` masih terbuka.

## 6. Keputusan final — jangan diulang

Proyek mandiri di `workspace/evaluasi-uu23-2014` (slug) · bahan snapshot disalin + hash manifest ·
PDF besar dirujuk bukan disalin · kode bersama dirujuk bukan difork · taksonomi **dua sumbu** ·
review = **atestasi**, bukan pengetikan ulang · urutan kerja **per keluarga format** ·
gerbang ketat ≥0,90 atas **seluruh 297 record `LAMPIRAN_URUSAN` (492 atom)** dengan metrik **3 kelas** (#20) ·
harness = **generator HTML statis** · `asal_instansi` **diperbaiki di sumber** ·
namespace LTM = **`shared_legal`** · toolkit dipisah (kode & metodologi saja, **tanpa data**) ·
**(#15)** Fase 0 sebelum Fase 1 · **(#16)** "tak terpetakan" = staging/manifest, bukan ekstraksi ulang ·
**(#17)** Fase 1a dieksekusi — diff hanya `asal_instansi` · **(#18)** komponen ter-konsolidasi
dipetakan ke **berkas induk** (`dikonolidasi_ke`), bukan berkas berdiri-sendiri ·
**(#19)** toolkit masuk repo privat **`evaluasi-uu-23-2014`** berlisensi **Apache-2.0**; push pertama
dilakukan agen atas izin eksplisit pemilik · **(#20)** gerbang ketat: scope **P-A** (297 record / 492 atom
— **bukan** daftar dokumen) + metrik **M2** (3 kelas `VERBATIM` / `TIDAK_BERUBAH` / `USULAN_BARU`),
eksekusi di **TASK-207** · **(#29)** TASK-207 **selesai**: gate M2 **LULUS** (quote-fidelity 100,0%,
75/75; terburuk 97,3%), metrik lama tetap terbit, **Fase 5 TASK-206 dilepas**; keputusan lengkap
[`keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md).

## 7. Belum diputuskan

- **Tidak ada keputusan tertunggak** untuk proyek ini — keputusan #8 ditulis ulang oleh **#20** (P-A + M2).
- Administratif saja: netralkan `upstream_root_default: /home/aseps/MCP` di `sources.json` toolkit **bila**
  repo itu dibuka publik; visibilitas repo toolkit (kini **privat**) bila nanti diubah.
- **Kerja berikutnya (status 2026-10-17):**
  - **TASK-218** — **sesi berikutnya**: analisis & pemetaan **242 residu Bagian III**;
    inventaris read-only siap; menunggu keputusan **D1–D5**. Lihat **§10** dan
    [`sesi-analisis-residu-bagian-iii.md`](sesi-analisis-residu-bagian-iii.md).
  - ~~**TASK-207**~~ — **SELESAI** (#29): metrik M2 3 kelas; gate **LULUS** (quote-fidelity 100,0%;
    terburuk 97,3%); tahanan Fase 5 TASK-206 **dilepas**. Bukti:
    [`keputusan-gerbang-m2.md`](keputusan-gerbang-m2.md) ·
    [`sesi-task-207-redefinisi-metrik.md`](sesi-task-207-redefinisi-metrik.md).
  - ~~**TASK-216/TASK-217**~~ — **COMPLETED (2026-10-17)**: matriks **802** terbit
    (public + arsip, HTTP 200, PII 0); KL-28 bersih 7 record; 99/99 Jatim. Bukti:
    [`task-216-fase5-publikasi-20261017.md`](../storage/reports/task-216-fase5-publikasi-20261017.md) ·
    [`task-217-fase4-integrasi-publikasi.md`](../storage/reports/task-217-fase4-integrasi-publikasi.md).
  - **Verifikasi manual `02_Jatim_Matriks`** — **SESI SIAP**: 99 record, checklist CSV, peta bagian,
    URL arsip. Mulai di [`sesi-verifikasi-manual-jatim-matriks.md`](sesi-verifikasi-manual-jatim-matriks.md).
  - **TASK-206 Fase 5** — dapat dijalankan dengan metrik M2; Fase 2–4 tetap untuk higiene data
    (placeholder, drift, sinkronisasi JSON↔PG).
  - **Tier B arah pindah** (24 record unik) — tinjauan manual per record; **belum** direlabel.
    Tier A/D sudah selesai (#28); tier C tidak disentuh.
  - ~~**TASK-208/209**~~ — **SELESAI**: kanal publikasi = **server statis proyek**
    `serve/serve_reports.py` (port **8085**, keputusan **#22**); 43 halaman + indeks teredaksi + sidebar.
  - ~~**TASK-210**~~ — **COMPLETED & diarsipkan** (`tasks/02_completed/`); `KL-02` (#23) & `KL-14` (#24).
  - ~~**TASK-211**~~ — **COMPLETED** (#26): 11/11 berkas `by-design (folding)`;
    atestasi `storage/attestations/arsip/TASK-211_folding_11_berkas.jsonl`.
  - ~~**TASK-212**~~ — **COMPLETED** (#27): dedup 14 record, master **839 → 825**.
  - ~~**TASK-213**~~ — **COMPLETED**: `status_mismatch` **162 → 0**, AC terbaca.
  - ~~**TASK-214**~~ — **COMPLETED**: `--source-tables`; Kulon Progo **116 sel OK**, `GET :8085` **200**.
  - ~~**TASK-215**~~ — **COMPLETED** (#28): `RELOKASI` + `pindah_ke`, 11 record, 4 guard lint.

## 8. Angka kunci (terverifikasi ulang 2026-10-17)

| Metrik | Nilai |
| :--- | :--- |
| Dokumen sumber | 44 — **semuanya terpetakan** (`tak_terpetakan = 0`) |
| Record | **802** (pasca re-atomisasi TASK-217; 839 → 825 → 796 → 802) |
| Sebaran target | BATANG_TUBUH **445** · LAMPIRAN_URUSAN **274** · KAJIAN_NARATIF **83** |
| Manifest | 44 dokumen · **802** record · 274 lampiran · `dikonolidasi`: 2 · `nol_butir`: 1 (`KL-14`→`KL_15`) |
| Taksonomi artefak | ADA_KOLOM_EKSISTING 5/338/98 · REDLINE 3/134/46 · MATRIKS_USULAN 25/263/120 · NARATIF 11/**67**/10 |
| Record KL-28 | **7** (`SARM-KL-28-030…036`; 29 fragmen lama dikarantina) |
| Residu Bagian III | **242** (P1 13 · P2 77 · P3 103 · P4 49) — siap dianalisis di TASK-218 |
| Arah pindah | `RELOKASI` **11** record (tier A=5, D=6) · tier B=24 unik menunggu tinjauan manual |
| Redline per-sel mungkin | **8 dokumen** (472 record · 144 lampiran) |
| Konformansi ketat saat ini | 30,7% (TASK-205) — metrik lama, tetap terbit sebagai pembanding |
| **Gate M2 (3 kelas)** | **quote-fidelity 100,0%** (75/75) · strict whole-cell 56,0% (42/75) · denominator **75 atom** |
| Proyeksi pasca re-label | 74 atom komparabel → 56,8% (metrik lama) |
| `asal_instansi` kosong | **0** (dari 275; 12 dokumen) |
| Gerbang lint | master **✅ LOLOS** (**802** record) · batch squad4 **21 LOLOS** |
| Sel `kewenangan_*` (lampiran) | 822 (274×3): KOSONG 200 |
| Kebocoran komposit di `kewenangan_*` | 0 dari 822 |
| Baseline PG `uu23_lampiran_kewenangan` | `count(*)` = **492** · distribusi **164/164/164** · mismatch JSON↔PG **belum dihitung ulang** pasca TASK-217 (target 0, TASK-206 Fase 4) |
| Publikasi matriks | **802 record** · 99/99 Jatim (147) · PII 0 · HTTP 200 · base `af0d3b44…` · arsip `2c661928…` · 69 `html_line` bergeser |
| Repo toolkit | `asepsafrudin/evaluasi-uu-23-2014` (privat) · HEAD `1724f1d` · 18 berkas · 0 data · Apache-2.0 |
| Kerja berikutnya | **Verifikasi visual `02-088`** · **Verifikasi manual `02_Jatim_Matriks`** (sesi siap) · **TASK-206 Fase 5** · **tier B arah pindah** (24 unik) |

> **Catatan TASK-216/217 (Fase 4–5):** master **802**; matriks **802** sudah terbit ke
> `public/assets` + arsip (HTTP 200, PII 0). KL-28 bersih 7 record (030–036); 29 fragmen lama
> dikarantina. Manifest: 44 dok / 802 record / 274 lampiran; `tak_terpetakan = 0`.
> Baseline PG belum disinkronkan pasca re-atomisasi.

---

## 9. Titik Serah Terima TASK-217 — KL-28 (Perumahan)

**Status:** **SELESAI** — TASK-216 Fase 0–5 dan TASK-217 Fase 0–4 tuntas. Matriks **802**
sudah **dipublikasikan** (public + arsip, HTTP 200, PII 0); tahanan publikasi dilepas.

### Temuan
- **29/30** record `SARM-KL-28-*` adalah fragmen kata dari tabel OCR dokumen 28 (18 halaman scanned OCR).
- Hanya `SARM-KL-28-030` (dokumen 29) yang layak.
- Penyebab: tabel sumber pecah per kata (L91–L97, L673–L690); atomizer `atomize=[H28,H29]` membuat satu record per baris; tidak ada guard fragmen.
- Scan 825 record: **29 kandidat, semuanya dari dokumen 28** — isu terisolasi.
- **Akar masalah Fase 2:** halaman 2–18 **tersimpan miring 90°**; tabel punya **10 kolom**
  (SUB URUSAN juga punya SEMULA/MENJADI). Halaman 3–16 tidak pernah teratomisasi; hanya
  potongan halaman 2 & 17 yang masuk master lama.
- **Hasil re-ekstraksi:** **6 baris** (NO 1–6) × **10 kolom**, tanpa fragmen; verifikasi silang
  Tesseract median **0,991–1,000** per baris.

### Keputusan Fase 1 (final, 2026-10-17)
- **D1 = karantina sekarang** — 29 record `KL-28-001…029` berstatus `DEPRECATED` dan dikeluarkan
  dari master + `batch_kl_squad4.jsonl`; master **825 → 796**.
- **D2 = ID baru + peta migrasi** — ID lama tidak dipakai ulang; `pengganti` diisi di Fase 3.
- **D3 = tanpa hotfix** — kanal arsip tidak diubah; publikasi tetap ditahan.

### Bukti Fase 1–2
- Karantina: `storage/quarantine/task-217-kl-28-fragmen-20261017/` ·
  backup `storage/backups/task-217-quarantine-20261017/` · lint master **796 LOLOS** ·
  scan fragmen master **29 → 0**.
- Markdown bersih: `storage/reports/saran_masukan_kl_extracted/28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.md`
- JSON audit: `..._reextract.json` · skrip: `scripts/reextract_kl_28_matrix.py`
- Laporan Fase 2: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase2-ekstraksi-kl-28.md`
- Koreksi batas header (p5/6/8/11/12/15): teks lanjutan pulih; frasa
  `limbah, gas, listrik dan telepon ...` (p14→p15) ada di **NO 4 / Keterangan**.
- **Lampiran II (p18) = entitas terpisah**: judul Tim Penyusun + tabel
  `No. | Jabatan | Nama Pejabat | Unit Organisasi` (11 baris) disimpan sebagai
  `lampiran_ii`; bukan matriks dan tidak diatomisasi sebagai record usulan.

### Hasil Fase 3 — Re-atomisasi & guard (SELESAI)
- **6 record baru**: `SARM-KL-28-031` (p2–13), `032` (p14), `033` (p14), `034` (p14–15),
  `035` (p15–16), `036` (p17). `SARM-KL-28-030` tetap.
- **Guard fragmen** `is_fragment_row()` di `scripts/atomize_saran_kl_squad2.py`;
  unit test `tests/test_atomizer_fragment_guard.py` **7/7 lulus**.
- **Diff**: master **796 → 802** (+6), batch **15 → 21** (+6); record lain **0 berubah**;
  12 mapping TASK-216 **aman**; `KL-28-030` **tidak berubah**.
- **Lint**: master **802 LOLOS**, batch **21 LOLOS**; scan fragmen master **0**.
- **Peta ID**: 29 ID lama `DEPRECATED`; 17 fragmen p2–13 → `031`, 12 fragmen p17 → `036`.
- **Manifest**: 44 dok / **802** record / **274** lampiran; `tak_terpetakan = 0`;
  doc 28 = 6 record, doc 29 = 1 record (`dikonolidasi_ke KL_28`).
- Kanonik: `storage/processed/saran_masukan_atomik/markdown/kl/SARM_KL_28_Perumahan_Suplemen_clean.md`
- Skrip: `scripts/atomize_kl_28_matrix.py` · laporan:
  `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase3-atomisasi-kl-28.md`

### Hasil Fase 4 — Integrasi & publikasi (SELESAI)
- Matriks diregenerasi: **802 ID**; KL-28 **7 record** (030–036); fragmen lama **0**.
- Baseline: 031–035 dipetakan eksplisit ke Lampiran D; **036 sengaja ⚠** (tanpa padanan resmi).
- Delta vs preview TASK-216: **29 dihapus, 6 ditambah, 796 ID lain identik**; 0 perubahan lain.
- Publikasi: base = public (`af0d3b44…`, 1.346.811 byte); arsip (`2c661928…`, 1.354.619 byte);
  `<main>` arsip = base; **HTTP 200**; **PII 0**.
- Jatim: **99/99** (147 kemunculan); **69** `html_line` bergeser; CSV lama dibackup.
- Manifest: **802 butir**, `sha256`, versi **1.0.1**.
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase4-integrasi-publikasi.md` ·
  `.../task-216-fase5-publikasi-20261017.md`.

### Artefak
- Audit: `storage/reports/temuan-ekstraksi-kl-28-perumahan.md`
- Task: `tasks/02_completed/TASK-217-audit-re-ekstraksi-kl-28-perumahan.md` · status: `tasks/05_status_reports/TASK-217-status.md`
- TASK-216: `tasks/02_completed/TASK-216-pemetaan-sub-urusan-baseline-dan-makna-kolom-matriks.md` · status: `tasks/05_status_reports/TASK-216-status.md`
- Laporan Fase 3–4: `workspace/evaluasi-uu23-2014/storage/reports/task-216-fase3-4-renderer-diff.md`
- Laporan Fase 5: `workspace/evaluasi-uu23-2014/storage/reports/task-216-fase5-publikasi-20261017.md`
- Preview: `workspace/evaluasi-uu23-2014/storage/reports/task-216-fase4-preview/` · diff: `storage/reports/task-216-fase4-diff.json`
- Patch renderer: `storage/reports/task-216-fase3-renderer.patch`
- Backup publikasi: `storage/backups/task-217-fase4-20261017/`
- Backup TASK-216: `storage/backups/task-216-fase2-20261017/` · `storage/backups/task-216-fase3-20261017/`

### Langkah sesi baru
1. Baca §9 + laporan Fase 4/5 + TASK-217.
2. **Verifikasi visual `02-088`** oleh pemilik; status tetap `TEMUAN` sampai dicek.
3. **Verifikasi manual Jatim 99 record** memakai `html_line` baru.
4. Perubahan matriks berikutnya wajib backup + gate; rollback tersedia di
   `storage/backups/task-217-fase4-20261017/`.

### PDF sumber
- `storage/raw_documents/gdrive_data/Kementerian Perumahan/Masukan 2025/BAGIHK~1.PDF`
- `storage/raw_documents/gdrive_data/kemendagri_perumahan/Bagi HK0102-Sj.632 - Penyampaian Rekomendasi Arah Kebijakan...pdf`

### Batasan
- Matriks **sudah terbit**; perubahan berikutnya harus lewat backup + gate + verifikasi ulang.
- Tidak ada `sudo`; artefak laporan ke `storage/`.

---

## 10. Sesi Berikutnya — Analisis Residu Bagian III (TASK-218)

**Status:** **READY** — inventaris read-only selesai; eksekusi menunggu **D1–D5**.

**Sasaran:** 242 record Bagian III (`BATANG_TUBUH`) pada matriks — menentukan
pemetaan ke pasal/ayat UU 23/2014 atau disposisi resmi lain.

**Anchor arsip:**
`http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html#bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal`

| Klasifikasi awal | Prioritas | Jumlah |
| :--- | :---: | ---: |
| `EXPLICIT_PASAL` | P1 | 13 |
| `BAB_ONLY` | P2 | 77 |
| `NO_LOCUS` | P3 | 103 |
| `NO_OP` | P4 | 49 |

**Artefak siap:**
- `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv` (242 baris)
- `.../task-218-inventaris-residu.json` (ringkasan)
- `workspace/evaluasi-uu23-2014/scripts/build_residu_inventory.py`
- Dokumen sesi: [`sesi-analisis-residu-bagian-iii.md`](sesi-analisis-residu-bagian-iii.md)
- Task: `tasks/02_completed/TASK-218-analisis-pemetaan-residu-bagian-iii.md`

**Keputusan yang diminta:**
- **D1** granularitas (`Pasal` / `Pasal+ayat` / `+naskah_asli_ref`).
- **D2** perlakuan 49 no-op.
- **D3** multi-target (utama + terkait vs pecah).
- **D4** out-of-scope (tetap residu vs apendiks luar UU 23).
- **D5** publikasi langsung vs tahan verifikasi visual.

**Guardrail:** read-only sampai D1–D5; jangan menyentuh 560 record lain; backup +
Gate 4 sebelum publikasi. Fase 0 (inventaris) **selesai**; Fase 1 (P1/P2) berikutnya.
