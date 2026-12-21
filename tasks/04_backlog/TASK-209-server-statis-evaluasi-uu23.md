# TASK-209: Server Statis Proyek Evaluasi UU 23 2014 (Kanal Baca Terpadu)

**Dibuat:** 2026-10-17
**Status:** BACKLOG (diparkir 2026-12-21)
**Priority:** MEDIUM (P2 — alat baca; tidak memblokir gerbang data TASK-206/207)
**Assignee:** Command Code Agent
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Server: `workspace/evaluasi-uu23-2014/serve/serve_reports.py` (FastAPI + `StaticFiles`, read-only)
- Port: **8085** — terdaftar di `config/port-registry.json` (`evaluasi-uu23-serve`)
- Unit: `infrastructure/systemd/evaluasi-uu23-serve.service` (ditulis; belum dipasang)
- Seksi: `/dokumen/` (saran/masukan teredaksi) · `/arsip/` (matriks/laporan teredaksi) · `/review/` (harness HITL)
- Keputusan dasar: `workspace/evaluasi-uu23-2014/docs/keputusan.md` **#22** (revisi D3/#21)

---

## 1. Latar Belakang & Justifikasi

Pemilik mengubah arah publikasi konten saran/masukan: dari kanal `/public` milik korespondensi-server
menjadi **server statis mandiri milik proyek UU23**. Alasan: kanal baca yang self-contained, tidak
bergantung pada korespondensi-server, dan dapat menyajikan seluruh HTML turunan proyek dalam satu tempat.

Keputusan #21/D3 lama ("terbit lewat `/public/assets/saran-masukan/`") **direvisi**; non-goal TASK-208
"jangan bangun layanan/port baru" **dicabut eksplisit oleh pemilik**.

---

## 2. Tujuan

Menyediakan satu **kanal baca statis read-only** di proyek UU23 yang menyajikan HTML turunan
(saran/masukan + indeks, arsip matriks/laporan, harness review), dapat dibuka dari sisi Windows,
dengan konten **teredaksi PII**, tanpa mengubah data.

---

## 3. Ruang Lingkup

**Termasuk:** server FastAPI statis; landing + health; registrasi port; unit systemd; penyajian seksi.

**Non-goals:**
- Server dinamis/ber-API — **bukan**; portal kanonik `/api/uu23` di korespondensi-server tetap otoritatif.
- Mengubah dataset/DB/skema — server read-only.
- Memasang unit systemd (butuh sudo) — pemilik yang memasang.
- Menyajikan berkas tanpa redaksi lewat jaringan.

---

## 4. Fase Kerja (bergate)

### Fase 2' — Server MVP + bukti keterjangkauan (gerbang P0) — SELESAI
- [x] 2'.1 `serve/serve_reports.py` + `serve/README.md`; port 8085 terdaftar (registry + doc).
- [x] 2'.2 Revert pilot `/public` (manifest + aset + regenerate `public/index.html`).
- [x] 2'.3 Bukti HTTP: `/health`, `/`, `/dokumen/`+`index.html`, satu halaman dok, `/arsip/…redline.html` → **200**.
- [x] 2'.4 Unit systemd ditulis (`infrastructure/systemd/evaluasi-uu23-serve.service`).
- [ ] 2'.5 **Konfirmasi pemilik** dari sisi Windows (gerbang P0).

### Fase 3' — Lengkapi cakupan (semua HTML turunan teredaksi) — SELESAI
- [x] 3'.1 `build_doc_html.py --all --redact --out storage/reports/saran_masukan_html_publik` → **43 halaman + indeks**.
- [x] 3'.2 Seksi `/review/`: `scripts/redact_html_dir.py` (reuse `redact_pii`) → `storage/reports/review_html_publik/` (+ indeks).
- [x] 3'.3 **Daftar redaksi**: `storage/reports/saran_masukan_html_publik/REDAKSI.md` (42 penggantian / 17 dokumen).
- [x] 3'.4 Gate: 43 halaman + indeks tersaji; laporan redaksi; `ruff` bersih; **`make gate` hijau (exit 0)**.
  Bukti: verifikasi verbatim internal **43/43 LULUS**; scan PII seksi publik & review **0 temuan**;
  `/health` melaporkan dokumen 44 (43+index), arsip 5, review 2 (1+index).

---

## 5. Acceptance Criteria (Definisi Selesai)

- [x] `/health` → 200; `/` + `/dokumen/index.html` + `/review/` + `/arsip/…redline.html` → 200.
- [x] Port 8085 terdaftar di `config/port-registry.json` **dan** `docs/04-operations/08-port-registry.md`.
- [ ] Keterjangkauan dari sisi Windows dibuktikan (URL + konfirmasi pemilik). ← menunggu pemilik
- [x] Hanya konten **teredaksi** yang dilayani lewat jaringan (scan PII bersih).
- [x] Tidak ada perubahan dataset/DB/skema; tanpa layanan pihak ketiga.
- [x] `make gate` hijau.

## 6. Subtasks

- [x] TASK-209-A: Server MVP + registrasi port + revert `/public` (Fase 2').
- [x] TASK-209-B: Cakupan penuh 43 dokumen teredaksi + seksi review (Fase 3').

## 7. Dependensi

- Depends on: **TASK-208** (generator `scripts/build_doc_html.py`).
- Blocks: None.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| PII bocor lewat jaringan | Hanya direktori teredaksi yang dimount; scan PII otomatis |
| Duplikasi portal `/evaluasi-uu23` | Server statis read-only, bukan API/dinamis |
| Port bentrok | 8085 dicek kosong + terdaftar sebelum jalan |
| Unit systemd butuh sudo | Unit ditulis, tidak dipasang; verifikasi via proses background |

## Catatan

- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | ACTIVE | Command Code Agent | Dibuat atas permintaan pemilik (pivot publikasi ke server proyek); Fase 2' selesai |
| 2026-10-17 | ACTIVE | Command Code Agent | Fase 3' selesai: 43 halaman + indeks teredaksi tersaji; seksi `/review/` teredaksi; `REDAKSI.md` (42 penggantian); verbatim 43/43; `make gate` hijau |
| 2026-10-17 | ACTIVE | Command Code Agent | **Sidebar menu** (permintaan pemilik): modul bersama `serve/sidebar.py` (menu seksi + daftar 43 dokumen + TOC) dipakai di landing, indeks, 43 halaman dokumen, dan (di-inject) halaman review. `/arsip/` memakai nav bawaannya sendiri. Verbose 43/43; `make gate` hijau. |
| 2026-10-17 | ACTIVE | Command Code Agent | **Menu navigasi lengkap**: sidebar kini ber-panel **Dokumen (43, cari) · Arsip (5) · Review (n)** dan tampil di **semua** halaman termasuk arsip. Seksi arsip disajikan dari salinan ber-sidebar `storage/reports/arsip_html_publik/`. Verifikasi: 7 rute uji 200 + `sbnav`+3 panel; PII 0; `make gate` hijau. |
