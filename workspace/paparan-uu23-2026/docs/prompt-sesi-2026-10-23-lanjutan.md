# Prompt Sesi Baru — Lanjutan Pipeline Paparan UU 23/2014

> **Cara pakai:** tempelkan seluruh blok di bawah ini sebagai pesan pertama di sesi baru.
> Sesi sebelumnya (2026-10-23) sudah selesai dan seluruh hasilnya tersimpan di disk.

---

## Blok Prompt (salin mulai dari sini)

Kita melanjutkan proyek **`/home/aseps/MCP/workspace/paparan-uu23-2026`** (pipeline L0–L3
untuk 17 bahan paparan revisi UU 23/2014). Sesi sebelumnya sudah selesai; jangan mengulang
ekstraksi/OCR/vision kecuali diminta.

**Baca dulu, berurutan:**
1. `workspace/paparan-uu23-2026/README.md` — arsitektur & status semua lapisan.
2. `workspace/paparan-uu23-2026/AGENTS.md` — aturan lokal + catatan operasional tooling.
3. `tasks/01_active/TASK-274-pelengkapan-registry-hukum-uu23.md` — **task yang harus diselesaikan**.
4. `workspace/paparan-uu23-2026/project.json` — status & kebijakan.
5. Ringkas: `storage/reports/elements.md`, `numeric-gate.md`, `semantic.md`, `claims-audit.md`.

**Tugas utama: TASK-274** — melengkapi `storage/legal/registry.json` dengan **UUD 1945** dan
**UU 1/2022 (HKPD)** pada level pasal, plus daftar pasal UU 23/2014 yang dicabut HKPD.
Kriteria selesai ada di bagian 4 task tersebut. Sumber resmi harus diimpor ke
`storage/raw_documents/legal/` dengan `sha256` + URL + tanggal di `storage/legal/sources.json`.
Jangan mengarang teks hukum; bila sumber belum ada, berhenti dan minta berkasnya.

**Kondisi saat ini (jangan diulang):**
- L0 `storage/extracted/` (17 dok, canonical verbatim, sha256) — **17 PASS**, 0 WARN.
- L1 `storage/normalized/` (heading/subjudul/pointer/bullet, lossless) — 17/17.
- L2 `storage/elements/` (arketipe halaman, 84 gambar tempelan, 64 pasangan callout).
- Registry awal `storage/legal/registry.json`: **411 pasal UU 23/2014**, katalog **541** BPK,
  whitelist UUD 1–37/18A/18B. **Belum ada**: teks UUD lengkap, HKPD, UU 12/2011, UU 13/2022.
- L3 pilot `storage/semantic/bahan-sekretaris-29-april-2026.json`: 9 kartu halaman 4–10,13,16.
  Mutu model 7B masih lemah (konteks angka tertukar); anomali deterministik digabung dari gerbang.
- Gerbang: `pytest tests -q` **82 test hijau**; `scripts/verify_output.py` lolos.

**Perintah kanonik** (venv `/home/aseps/MCP/.venv`):
```bash
cd /home/aseps/MCP/workspace/paparan-uu23-2026
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_legal_registry.py          # bangun ulang registry
$V scripts/verify_output.py                 # cek registry + konsistensi keluaran
$V -m pytest tests -q
$V scripts/run_semantic.py --merge-only     # verifikasi ulang kartu L3 (tanpa model)
```

**Aturan yang wajib dijaga:**
- `storage/extracted/` = verbatim immutable; semua lapisan lain turunan dan berlabel.
- Angka/rujukan di L3 harus lolos gerbang (`numeric_gate`, `legal_registry`); jangan menerima
  klaim tanpa bukti — termasuk klaim dari model besar (lihat `claims-audit.md`).
- Endpoint RunPod dibaca dari `config/env` saat dipanggil; untuk vision gunakan job API
  `/run` + `/status` dan `--max-side 1200` (context 4096).
- Tanpa `sudo`; tanpa menulis artefak ke `scripts/`; hasil ke `storage/`.
- Tooling: `shell_command` punya `timeout` (maks 600000) dan `run_in_background`; untuk tugas
  panjang pakai `nohup ...; echo SENTINEL_DONE` lalu poll log. Utamakan `edit_file`/`write_file`
  daripada patch heredoc. `codemode` bisa gagal (aset ekstensi).
- Jangan masuk ke L4 atau scraping massal di task ini (scope creep).

**Definisi selesai TASK-274 (ringkas):** `sources.json` berisi sumber resmi + hash; registry
memuat `UUD-1945` dan `UU-1-2022` dengan `pasal_count`; `revocations` HKPD terisi dan dapat
di-query; rujukan HKPD di kartu L3 tidak lagi `TIDAK_TERDAFTAR`; `pytest` hijau;
`verify_output.py` lolos; README/AGENTS diperbarui. Laporkan bukti: jumlah pasal, hash,
output test, dan verifikasi.

**Kalau sumber HKPD/UUD belum tersedia:** jangan menebak. Minta pengguna mengunggah PDF/HTML
resmi (JDIH/BPK) ke `storage/raw_documents/legal/`, atau setujui pemakaian crawler BPK yang
sudah ada (jaringan + cron registry).

## Selesai blok prompt

---

## Catatan serah-terima (untuk manusia)

- Sesi 2026-10-23 menyelesaikan: L0–L2, OCR/Vision, konversi PPTX→PDF, normalisasi, diff per
  halaman, audit klaim, gerbang numerik, registry awal, dan pilot L3.
- Berkas yang berubah di luar proyek: tiga adapter skill
  `.agents/skills/universal-document-extractor/scripts/*` (perbaikan engine) dan
  `tasks/tasks_manifest.json` (TASK-274). **Belum di-commit.**
- Artefak besar: `storage/diff/` ±118 MB, `storage/conv/` ±13 MB (derived, boleh diregenerasi).
- Cakupan hukum yang kurang adalah **satu-satunya penghalang** menuju L4 yang kredibel.
