# TASK-214: HTML Matriks — Render Tabel per-Dokumen (Read-Only; Contoh: Kulon Progo)

**Dibuat:** 2026-10-17
**Status:** COMPLETED
**Priority:** MEDIUM (kanal baca — keterbacaan manusia)
**Assignee:** (agent)
**Inisiatif:** Legal Regulatory Intelligence — kanal baca dokumen saran/masukan.

**Target Komponen:**
- Generator HTML: `workspace/evaluasi-uu23-2014/scripts/build_doc_html.py` (TASK-208)
- Server statis proyek: `workspace/evaluasi-uu23-2014/serve/serve_reports.py` (:8085, TASK-209)
- Sumber tabel: berkas sumber hulu `storage/reports/saran_masukan_*_extracted/*.md` (tabel markdown 5 kolom)
- Contoh kasus: `16_Kab_Kulon_Progo_Matriks_Usulan_Kewenangan.md` → container `SARM_DAERAH_16_Kulon_Progo_clean.md`

---

## 1. Latar Belakang & Justifikasi

Kanal HTML per-dokumen (TASK-208) baru mencakup **10 dokumen NARATIF**. Dokumen bertipe **matriks/redline** (mis. Kulon Progo / `SARM_DAERAH_16`) **belum** punya halaman HTML; pada container-nya isi matriks tersaji sebagai **record** (bukan tabel), sehingga sulit dibaca manusia. Usul pemilik (2026-10-17): tampilkan **format tabel** agar mudah dibaca.

> **Prinsip penting:** tabel yang benar untuk dirender = **tabel markdown di berkas SUMBER** (mis. `16_…Matriks_Usulan_Kewenangan.md` sudah 5 kolom rapi), **bukan** merekonstruksi tabel dari record.

## 2. Tujuan

Menyediakan tampilan HTML **read-only** yang merender **tabel matriks** dokumen (contoh Kulon Progo), verbatim dari sumber.

## 3. Ruang Lingkup

**Termasuk:** render tabel dari tabel markdown **berkas sumber**; integrasi kanal baca (:8085); contoh Kulon Progo.
**Non-goals:** mengubah dataset/container; menambah layanan/port baru; mengubah jalur HITL (harness review).

## 4. Fase Kerja (bergate)

### Fase A — Recon (read-only) — SELESAI 2026-10-17
- [x] A.1 Inventaris dokumen bertipe matriks + lokasi tabel markdown sumbernya.
- [x] A.2 Periksa `build_doc_html.py` (TASK-208): bagaimana ia membaca sumber & menata halaman.
- **Gate A:** daftar dokumen + titik sisip render tabel. **Nol perubahan.**

### Fase B — Render + contoh — SELESAI 2026-10-17
- [x] B.1 Tambah mode render tabel (read-only) pada generator (`--source-tables`).
- [x] B.2 Hasilkan halaman contoh **Kulon Progo**; uji verbatim vs tabel sumber.
- [x] B.3 Sajikan lewat kanal baca proyek (:8085) + dokumentasikan (README/serve) & daftarkan skrip.
- **Gate B:** halaman ter-render, tabel utuh, tanpa rujukan jaringan; lint bersih.

---

## 5. Acceptance Criteria (Definisi Selesai, terukur)

- [x] Halaman HTML Kulon Progo menampilkan tabel matriks (5 kolom) **utuh & verbatim**
      (verifikasi: **3 blok tabel · 39 baris · 116 sel OK**).
- [x] Sumber render = tabel markdown **berkas sumber** (bukan rekayasa dari record).
- [x] Read-only; **tanpa** layanan/port baru; tanpa dependensi jaringan.
- [x] Terjangkau dari kanal baca proyek (:8085) + didokumentasikan (`README.md` §7, `serve/README.md`).
- [x] Gate repo hijau (`make tasks-check`/`lint`; `ruff` bersih).

## 6. Subtasks

- [x] TASK-214-A: Recon dokumen matriks + periksa generator (Fase A).
- [x] TASK-214-B: Implementasi render tabel + contoh Kulon Progo (Fase B).

## 7. Dependensi

- Depends on: TASK-208 (HTML per-dokumen) & TASK-209 (server statis). Terkait: TASK-211 (verifikasi berkas sumber).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Sel tabel terpotong (`<br>`, cross-boundary stitching) | Render sel apa adanya; uji verbatim vs berkas sumber |
| Akses WSL→Windows ke halaman | Sajikan via server proyek (:8085) / IP Tailscale, bukan `file://` |

## 9. Catatan

- `workspace/**` **gitignored** — jangan menaruh data di repo; halaman turunan di `review/out` atau `serve/`.
- Interpreter `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | Command Code Agent | Dibuat dari usul pemilik saat verifikasi TASK-211 (isi matriks Kulon Progo tersaji sebagai record, bukan tabel) |
| 2026-10-17 | COMPLETED | Command Code Agent | Fase A+B selesai. `scripts/build_doc_html.py` mendapat flag `--source-tables` (render tabel markdown **berkas sumber**, bukan record) + verifikasi sel tabel di `--verify`. Bukti Kulon Progo: **3 blok · 39 baris · 116 sel OK**; halaman teredaksi di `storage/reports/saran_masukan_html_publik/`, `GET :8085/dokumen/SARM_DAERAH_16_Kulon_Progo.html` → **HTTP 200**; `ruff` bersih. Dokumentasi: `README.md` §7 + `serve/README.md`. |
