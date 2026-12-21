# TASK-208: Versi HTML per Dokumen Saran/Masukan (Read-Only + Indeks)

> **Revisi 2026-10-17:** kanal publikasi **dialihkan** dari `/public` (korespondensi-server) ke
> **server statis proyek** — lihat [TASK-209](TASK-209-server-statis-evaluasi-uu23.md) & keputusan **#22**.
> Generator (`scripts/build_doc_html.py`) tetap milik TASK-208; penerbitan & keterjangkauan pindah ke TASK-209.

**Dibuat:** 2026-10-16
**Status:** BACKLOG (diparkir 2026-12-21)
**Priority:** MEDIUM (P2 — alat baca; **tidak** memblokir gerbang data TASK-206/207)
**Assignee:** TBD
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Sumber teks: `storage/processed/saran_masukan_atomik/markdown/{kl,daerah}/*.md` — **43 berkas** (26 K/L + 17 Daerah)
- Harness yang **sudah ada** (jangan difork): `workspace/evaluasi-uu23-2014/review/build_review_page.py` (parser markdown → HTML per dokumen)
- Renderer rujukan untuk gaya & utilitas: `workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py` (TOC, postprocess, **`redact_pii`**)
- Keluaran kerja: `storage/reports/saran_masukan_html/` → diterbitkan ke `public/assets/saran-masukan/`
- Kanal: `workspace/korespondensi-server/src/web_app.py` — `/public` → `MCP_PUBLIC_DIR` (default `/home/aseps/MCP/public`), `StaticFiles(html=True)`
- Manifest: `workspace/evaluasi-uu23-2014/manifests/dokumen_sumber.json` (43 dokumen, ada `dikonolidasi_ke`)
- Keputusan dasar: `workspace/evaluasi-uu23-2014/docs/keputusan.md` **#21** (D1–D5)

---

## 1. Latar Belakang & Justifikasi

43 dokumen saran/masukan memiliki format yang sangat heterogen (naratif, matriks usulan, kolom eksisting,
redline). Saat ini yang tersedia hanya (a) **harness review ber-verdict** yang baru dipakai untuk 1 pilot,
dan (b) **matriks redline publik** (`public/assets/matriks-komparasi-perubahan-uu23-redline.html`, 1,37 MB).
**Belum ada bentuk "baca" yang seragam untuk seluruh dokumen.**

Fakta pendukung yang sudah terverifikasi:
- Klaster berisi **43 berkas** markdown bersih (`markdown/kl` 26, `markdown/daerah` 17).
- Kanal `/public` **sudah aktif** dan menyajikan `public/assets/` (5 artefak HTML sudah ada di sana).
- Pilot harness menghasilkan HTML **18 KB, 0 rujukan eksternal** → generator statis ini sudah terbukti murah.

---

## 2. Tujuan

Menyediakan **satu halaman HTML read-only per berkas klaster** + **satu indeks** yang dapat dicari dan
dinavigasi, dapat dibuka dari sisi **Windows** lewat `/public`, dan menampilkan isi dokumen **verbatim 100%**.

---

## 3. Ruang Lingkup

**Termasuk:** generator statis; indeks + navigasi + pencarian; redaksi PII untuk kanal publik; penerbitan ke
`/public`; urutan kerja per keluarga format.

**Non-goals (eksplisit — jangan dikerjakan di task ini):**
- Panel verdict / atestasi / `storage/attestations/` → itu **harness review**, task terpisah.
- Mengubah dataset, skema, atau DB (task ini **read-only** terhadap data).
- Menyunting `inputs/` (snapshot beku).
- Ringkasan, parafrase, atau pengetikan ulang isi dokumen — dilarang; keluaran harus verbatim.
- Menggantikan portal kanonik `/evaluasi-uu23` di korespondensi-server.
- Membangun layanan/port baru, atau server statis sekali pakai.
- Memfork parser/renderer: satu parser, dipakai bersama.

---

## 4. Prasyarat yang WAJIB Dibuktikan Lebih Dulu

- **P0 (blocking, Fase 2).** Render **1 dokumen** end-to-end → letakkan di `public/assets/saran-masukan/` →
  **buktikan keterjangkauannya dari sisi Windows pemilik** (`http://<host>/public/assets/saran-masukan/...`).
  Bila tidak terjangkau, **STOP dan laporkan** — seluruh rencana salah sasaran (jangan lanjut mass-generate).
- **P1.** Konfirmasi apakah redaksi PII mengubah teks: bila ya, daftar redaksi **wajib** terdokumentasi
  (apa, di dokumen mana, atas dasar apa), dan klaster markdown tetap menjadi sumber verbatim.

---

## 5. Rencana Kerja Bertahap (tiap fase bergate, diff < 300 baris)

### Fase 0 — Rekon read-only (**mulai dari sini**, tanpa perubahan apa pun) — SELESAI
- [x] 0.1 Bangun tabel **berkas klaster ⇄ `dokumen_sumber`**. Peta ini **tidak 1:1**: `05` & `29`
      terkonsolidasi (tak punya berkas sendiri, `dikonolidasi_ke` → `DAERAH_06` / `KL_28`), sedangkan
      `SARM_KL_02_Kemhan` & `SARM_KL_14_Kemenhub_Suplemen` **ada di klaster walau nol record**.
- [x] 0.2 Baca `build_review_page.py` + `render_matriks_html.py`; putuskan titik reuse (generator baru
      `scripts/build_doc_html.py` **atau** mode `--view` pada harness) tanpa menduplikasi parser.
- [x] 0.3 Verifikasi rute `/public` + pola penamaan `public/assets/`; catat ukuran terbesar
      (`SARM_KL_35_BKKBN` 888 KB md, `SARM_DAERAH_06`/`08` 261 KB) untuk anggaran ukuran.
- **Gate Fase 0:** catatan reuse + tabel pemetaan + daftar berkas yang akan disentuh. **Nol perubahan.**
  Hasil: 43 berkas klaster (26 K/L + 17 Daerah); 41 unik dirujuk manifest; 2 terkonsolidasi
  (`SARM_DAERAH_06_Kalbar`, `SARM_KL_28_Perumahan_Suplemen`); 2 nol-record (`KL_02_Kemhan`,
  `KL_14_Kemenhub_Suplemen`). Titik reuse = `render_matriks_html.py` (`build_toc`/`postprocess`/`redact_pii`),
  generator baru `scripts/build_doc_html.py` (bukan mode `--view` di harness).

### Fase 1 — Generator + indeks untuk 1 keluarga (`NARATIF_TANPA_MATRIKS`, 10 dok/79 rec) — SELESAI
- [x] 1.1 Generator → `storage/reports/saran_masukan_html/SARM_*.html` + `index.html`.
- [x] 1.2 Indeks: daftar + pencarian client-side + navigasi; **0 rujukan jaringan**; print-friendly.
- [x] 1.3 **Verbatim check otomatis**: bandingkan teks HTML vs md sumber → laporkan 0 baris substantif hilang.
- **Gate Fase 1:** 10 halaman + indeks; verbatim check lulus (angka 10/10); `ruff` bersih; ukuran per halaman.
  Hasil: `scripts/build_doc_html.py` (reuse `render_matriks_html.py`) → 10 halaman + `index.html`
  (**11 berkas**, total 409,9 KB; terbesar `SARM_KL_17_Bappenas` 127,6 KB). Verbatim check **10/10 LULUS**
  (token tingkat-dokumen + cakupan baris). 0 rujukan aset eksternal (tautan Google Drive = konten verbatim).
  `ruff` bersih; `make tasks-check` hijau. Mode `--verify`/`--redact` tersedia (redaksi menyala di Fase 3).

### Fase 2 — ~~Bukti keterjangkauan via `/public`~~ DIALIHKAN ke TASK-209 (2026-10-17)
- Pilot `/public` (`saran-masukan-pilot-kl13`) sudah **direvert**: entri manifest dihapus, aset
  `public/assets/saran-masukan/` dihapus, `public/index.html` diregenerasi (kembali 7 artefak, index bersih).
- Keterjangkauan kini diuji lewat **server statis proyek** `:8085` → lihat TASK-209 Fase 2'.
- **Gate Fase 2 dipindahkan** ke TASK-209 (URL + konfirmasi pemilik dari Windows).

### Fase 3 — Redaksi PII + publikasi bertahap seluruh keluarga (DIALIHKAN ke TASK-209 Fase 3')
- [~] 3.1 Redaksi (util `redact_pii`) + daftar redaksi → dikerjakan di TASK-209.
- [~] 3.2 Lanjut keluarga `MATRIKS_USULAN_SAJA` → `ADA_KOLOM_EKSISTING` + `REDLINE` → di TASK-209.
- [~] 3.3 Indeks akhir 43 berkas + penanda keluarga → di TASK-209.
- **Catatan:** generator TASK-208 sudah siap (`--all --redact --out …`); eksekusi penuh di TASK-209.

---

## 6. Acceptance Criteria (Definisi Selesai)

- [ ] **43 halaman** HTML (satu per **berkas klaster**) + **1 indeks** di `storage/reports/saran_masukan_html/`.
- [ ] Indeks dapat dicari & dinavigasi; **0 rujukan jaringan** di semua halaman (dibuktikan dengan pencarian otomatis).
- [ ] **Verbatim check** lulus: setiap baris substantif md sumber hadir di HTML — bukti script + angka **43/43**.
- [ ] **Keterjangkauan `/public` dari sisi Windows dibuktikan** (URL + konfirmasi pemilik) — prasyarat P0.
- [ ] **Daftar redaksi PII** terdokumentasi (jumlah dokumen teredaksi & alasannya); klaster md tetap sumber verbatim.
- [ ] Tidak ada layanan/port baru; **tidak ada** perubahan pada `inputs/`, dataset, skema, maupun DB.
- [ ] Unit kerja dinyatakan sebagai **43 berkas klaster**, bukan 43 `dokumen_sumber` — keputusan #21 / D1.
- [ ] `make gate` hijau (lint + test + hooks + tasks + global-rules).

## 7. Subtasks

- [x] TASK-208-A: Fase 0 — rekon read-only + tabel pemetaan berkas ⇄ dokumen (Fase 0).
- [x] TASK-208-B: Generator + indeks untuk keluarga `NARATIF_TANPA_MATRIKS` (Fase 1).
- [ ] TASK-208-C: Bukti keterjangkauan `/public` dari sisi Windows (Fase 2, prasyarat P0).
- [ ] TASK-208-D: Redaksi PII + publikasi bertahap seluruh keluarga (Fase 3).

## 8. Dependensi

- Depends on: **None** — seluruh bahan (43 berkas klaster) + harness yang akan direuse sudah ada.
- Blocks: **None** (alat baca; tidak memblokir gerbang data TASK-206/207 maupun verifikasi HITL).
- Berbagi konteks dengan: TASK-206/207 (dokumen yang sama), harness review (parser bersama).

## 9. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| HTML tidak terjangkau dari sisi Windows (WSL↔Windows) | Fase 2 = gerbang bukti; **berhenti** bila gagal sebelum mass-generate |
| Kanal `/public` memuat nama instansi / PII | Redaksi PII + daftar redaksi terdokumentasi; keputusan pemilik (D4) |
| Fork parser/renderer | Wajib reuse; satu parser; laporkan titik reuse di Fase 0 |
| Verbatim rusak karena pemrosesan template | Verbatim check otomatis per dokumen; lulus 43/43 sebagai gate |
| Halaman terlalu besar (md 888 KB, 261 KB) | Laporkan ukuran tiap halaman; pertimbangkan pemisahan bagian / pencarian client-side |
| Redaksi dianggap "mengubah dokumen" | Redaksi dicatat eksplisit & dapat diaudit; klaster md tetap sumber verbatim |

## 10. Konteks Sesi Sebelumnya — **pertanyaan pemilik (verbatim)**

> "siapkan sesi baru, saya ingin dibuatkan versi html tiap tiap dokumen saran masukan"

> "bagaimana pendapat mu"

**Keputusan pemilik (2026-10-16) — D1–D5, "setuju":**

| # | Keputusan |
| :-: | :--- |
| D1 | Unit = **43 berkas klaster** (per-nomor kanonik), bukan 43 `dokumen_sumber` |
| D2 | Bentuk = **read-only + indeks** (bukan panel verdict / atestasi) |
| D3 | Publikasi lewat **`/public/assets/saran-masukan/`** (kanal korespondensi-server) |
| D4 | **Redaksi PII ya** untuk kanal publik |
| D5 | Mulai dari **1 keluarga (`NARATIF_TANPA_MATRIKS`)** lalu lanjut |

**Bacaan wajib sebelum mulai:** `workspace/evaluasi-uu23-2014/docs/keputusan.md` (#21) ·
`docs/lanjutan.md` · `review/README.md` · `manifests/dokumen_sumber.json` · `public/assets/` (preseden).

**Artefak yang dapat dipakai ulang (jangan bangun ulang):**
- `workspace/evaluasi-uu23-2014/review/build_review_page.py` — parser markdown → HTML per dokumen (sudah teruji pilot).
- `workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py` — TOC, `postprocess`, **`redact_pii`**.
- `workspace/korespondensi-server/src/web_app.py` — mount `/public` (`StaticFiles(html=True)`).
- Preseden terbit: `public/assets/matriks-komparasi-perubahan-uu23-redline.html` (1,37 MB).

**Angka kunci:** 43 berkas klaster (26 K/L + 17 Daerah) · keluarga format: `NARATIF_TANPA_MATRIKS`
10 dok/79 rec · `MATRIKS_USULAN_SAJA` 25 dok/286 rec · `ADA_KOLOM_EKSISTING` 5 dok/338 rec ·
`REDLINE_SEMULA_MENJADI` 3 dok/134 rec · pilot harness 18 KB / 0 rujukan eksternal ·
ukuran md terbesar: 888 KB (`SARM_KL_35_BKKBN`), 261 KB (`SARM_DAERAH_06`, `SARM_DAERAH_08`).

## Catatan

- Task ini **read-only** terhadap data: hanya membaca klaster markdown & menulis HTML turunan + salinan ke `public/`.
- Urutan kerja mengikuti kebiasaan proyek: **keluarga termudah dulu** (`NARATIF_TANPA_MATRIKS`).
- Ikuti gate verifikasi `.agents/workflows/task-management-system.md` sebelum menyatakan tiap fase selesai.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-16 | BACKLOG | Command Code Agent | Dibuat atas permintaan pemilik; brief disusun setelah sesi "cabang pemikiran" (pendapat agen + keputusan D1–D5) |
| 2026-10-17 | ACTIVE | Command Code Agent | Fase 0 (rekon read-only) selesai: tabel pemetaan 43 berkas ⇄ manifest, titik reuse `render_matriks_html.py`, verifikasi rute `/public`. Nol perubahan. Mulai Fase 1. |
| 2026-10-17 | ACTIVE | Command Code Agent | Fase 1 selesai: `scripts/build_doc_html.py` → 10 halaman + `index.html` (NARATIF_TANPA_MATRIKS); verbatim check 10/10; 0 rujukan aset; ruff bersih. |
| 2026-10-17 | ACTIVE | Command Code Agent | Fase 2 (2.1) selesai: pilot redaksi `SARM_KL_13_Kemenko_Perekonomian` diterbitkan ke `public/assets/saran-masukan/` (via `publish_public.py`, terdaftar di `public/manifest.json`, PII scan bersih); tersaji HTTP 200 di :8082. Menunggu konfirmasi pemilik (2.2). |
| 2026-10-17 | ACTIVE | Command Code Agent | **Pivot pemilik**: kanal publikasi dialihkan ke server statis proyek (**TASK-209**, keputusan #22). Pilot `/public` direvert. Fase 2 & 3 TASK-208 dialihkan ke TASK-209. |
