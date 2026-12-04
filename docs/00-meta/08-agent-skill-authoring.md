# 08-agent-skill-authoring — Standar Pembuatan Agent Skill

> Prosedur baku membuat **Agent Skill** (Open Standard, https://agentskills.io) agar SOP/pola kerja dapat dipakai ulang oleh seluruh AI Agent di workspace ini (Command Code, Cline, Kimi, Cursor).

---

## Overview

Agent Skill adalah cara baku mengubah satu alur kerja menjadi "playbook" yang dimuat sesuai kebutuhan. Alih-alih mengulang instruksi panjang tiap sesi, tulis sekali di sebuah folder berisi `SKILL.md`, dan agent otomatis memuatnya saat prompt cocok (atau dipanggil eksplisit).

Prinsipnya **progressive disclosure**: (1) hanya `name` + `description` yang selalu dibaca agent; (2) `SKILL.md` dimuat saat skill diaktifkan; (3) file pendukung (`references/`, `scripts/`) dimuat hanya bila dirujuk.

Dokumen ini adalah prosedur generik — berlaku untuk semua agent yang mengimplementasikan standar Agent Skills.

---

## 📍 Lokasi & Prioritas

| Lokasi | Cakupan | Keterangan |
|---|---|---|
| `.commandcode/skills/<nama>/` | proyek ini | Prioritas tertinggi di Command Code |
| `.github/skills/<nama>/` | proyek ini | Mirror native Copilot yang dihasilkan dari sumber workspace; jangan edit manual |
| `.agents/skills/<nama>/` | proyek ini | Lokasi lintas-agent; didukung oleh harness tertentu, tetapi jangan mengasumsikan otomatis terdeteksi Copilot harness |
| `~/.commandcode/skills/<nama>/` | semua proyek (user) | Untuk kebiasaan pribadi |
| `~/.agents/skills/<nama>/` | semua proyek (user) | Kompatibilitas lintas tool |

Lokasi yang didukung dan prioritas nama bergantung pada harness. Untuk Copilot VS Code, verifikasi skill dari `.github/skills/` atau gunakan lokasi yang ditampilkan Agent Customizations; jangan mengasumsikan aturan prioritas universal lintas klien. Salinan dengan nama sama harus dilaporkan sebagai duplikat, tidak dihapus diam-diam.

Pada repo ini, sumber discovery workspace berada di `.agents/skills/`; empat skill kompatibilitas merupakan symlink ke `.commandcode/skills/`. Mirror native `.github/skills/` dikelola oleh skrip, bukan diedit langsung:

```bash
python3 scripts/ops/sync_copilot_skills.py --check
python3 scripts/ops/sync_copilot_skills.py --sync
make copilot-skills-check
```

`--check` hanya membaca. `--sync` menyalin berkas yang hilang, tidak menimpa isi mirror yang berbeda, dan tidak menghapus skill usang. Setelah meninjau konflik secara eksplisit, `--sync --overwrite` dapat memperbarui berkas yang berbeda. Pemeriksaan tidak menyalin cache Python.

Registry prosedural MCP (`skills/registry/` dan database server skills) adalah indeks terpisah dari katalog native Agent Skills. `skill_load_registry` dapat membaca `SKILL.md` untuk pencarian MCP; lakukan preview terlebih dahulu dan muat dengan `dry_run: false` hanya setelah hasilnya ditinjau. Keberadaan di registry MCP tidak dengan sendirinya membuktikan skill tampil pada UI Copilot.

---

## 🛠️ Prosedur (5 Langkah)

### Langkah 1 — Tetapkan lingkup (satu skill = satu pekerjaan)
Jawab tiga hal: **(a)** apa yang dilakukan skill; **(b)** kapan agent harus memakainya (frasa pemicu); **(c)** kebutuhan pendukung (script/referensi). Bila ada dua pekerjaan berbeda, pecah jadi dua skill.

### Langkah 2 — Pilih nama & lokasi
- Nama: **lowercase, angka, tanda hubung**; ≤ 64 char; tanpa `-` di ujung atau ganda.
- **Nama folder HARUS sama dengan field `name`.**
- Taruh di `.commandcode/skills/<nama>/SKILL.md` (proyek) atau `.agents/skills/<nama>/` (lintas tool). Boleh dikelompokkan di subfolder (discovery rekursif).

```bash
mkdir -p .commandcode/skills/<nama>
```

### Langkah 3 — Tulis frontmatter

```yaml
---
name: <nama-sama-dengan-folder>
description: <apa yang dilakukan> + <kapan dipakai, dengan kata kunci yang benar-benar diucapkan pengguna>.
---
```

Wajib: `name`, `description` (≤ 1024 char). Opsional: `license`, `compatibility`, `metadata`, `allowed-tools`.

Ekstensi yang dihormati Command Code (tool lain mengabaikan dengan aman): `argument-hint`, `when_to_use`, `disable-model-invocation`, `user-invocable`, `disallowed-tools`, `arguments`, `model`, `effort`.

### Langkah 4 — Tulis body (untuk agent, bukan manusia)
Struktur disarankan: **Kapan dipakai** → **Langkah imperatif dengan perintah persis** → **Aturan keputusan/edge case** → **Contoh**. Jaga `SKILL.md` < ~500 baris; pindahkan materi panjang ke `references/`.

Subfolder konvensional: `scripts/` (kode yang bisa dijalankan), `references/` (dokumen on-demand), `assets/` (template/statis). Rujuk dengan path relatif ke folder skill, atau `${COMMANDCODE_SKILL_DIR}/...`.

### Langkah 5 — Verifikasi (wajib)
1. Cek ulang: `name` == nama folder; `description` ada & ≤ 1024 char.
2. Pastikan skill termuat tanpa warning (Command Code: `/skills` atau `cmd skills list --debug`; Cline/Kimi/Cursor: sesuai mekanisme agen).
3. Panggil sekali (`/<nama>` atau `/skill:<nama>`) dan pastikan agent mengikuti body. Buang bagian yang tak terpakai.
4. Bila skill memuat `scripts/`, jalankan uji nyata sebelum menyatakan selesai.

---

## ✅ Aturan Penamaan

| Valid | Tidak valid |
|---|---|
| `code-review`, `mcp-handshake-diagnostics` | `CodeReview` (huruf besar) |
| `release-notes`, `api-guidelines` | `code_review` (underscore) |
| | `-code-review` (awalan `-`) / `code--review` (`--`) |

Hindari nama yang bentrok dengan command bawaan (`/help`, `/clear`, `/skills`) atau custom command.

---

## 📚 Referensi Field Frontmatter

| Field | Wajib | Aturan |
|---|---|---|
| `name` | Ya | ≤ 64 char, `[a-z0-9-]`, = nama folder |
| `description` | Ya | ≤ 1024 char, memuat *apa* + *kapan* |
| `license` / `compatibility` / `metadata` | Tidak | Info lisensi / kebutuhan env (≤500) / peta key-value |
| `allowed-tools` / `disallowed-tools` | Tidak | Daftar tool pra-izin (eksperimental) |
| `argument-hint` / `when_to_use` / `arguments` | Tidak | Hint argumen / konteks pemicu / argumen bernama |
| `disable-model-invocation` / `user-invocable` | Tidak | Sembunyikan dari model / dari menu `/` |
| `model` / `effort` | Tidak | Pin model / tingkat reasoning |

---

## 🧩 Studi Kasus: `mcp-handshake-diagnostics`

Skill repo ini dibangun dengan prosedur di atas:
- **Lingkup**: diagnosis + perbaikan handshake MCP Unified (stdio/SSE).
- **Nama/lokasi**: `.commandcode/skills/mcp-handshake-diagnostics/` lalu di-mirror ke `.agents/skills/`.
- **Frontmatter**: `name` cocok folder; `description` memuat kata pemicu ("cek status handshake MCP", "plugin discovery error", "noise ASGI"); `argument-hint: [stdio|sse|semua]`.
- **Body**: langkah health check → uji handshake → tabel klasifikasi gejala → verifikasi; merujuk `references/failure-modes.md`.
- **Scripts**: `scripts/stdio_handshake.py`, `scripts/sse_handshake.py` (diuji nyata, RESULT: OK).

---

## ⚠️ Catatan Operasional

- **Antigravity IDE** memuat skill otomatis dari `.agents/skills/<nama>/SKILL.md` (proyek) dan `~/.gemini/config/skills/` (global) dengan *progressive disclosure*; penyaringan nama diatur `skills.json`. Detail mekanisme & anti-drift config global: [`09-antigravity-native-config.md`](./09-antigravity-native-config.md).
- **Copilot VS Code** mendokumentasikan `.github/skills/<nama>/` untuk project skills. Skills dari MCP server merupakan fitur eksperimental dan memerlukan konfigurasi serta persetujuan trust pada klien.
- **Skill vs Taste**: Skill = playbook eksplisit yang ditulis/dibagikan; Taste = preferensi implisit yang dipelajari otomatis. Untuk "selalu lakukan X", pakai Taste; untuk "cara melakukan X", pakai Skill.
- Skill = instruksi **+ kode**, jadi peninjauan sebelum dipercaya (bagi konsumen eksternal).
- Simpan sumber skill di Git (`.commandcode/skills/`, `.agents/skills/`) agar versionable & shareable; `.github/skills/` adalah mirror hasil generate.
- Bila memakai dua salinan (`.commandcode/` + `.agents/`), waspadai drift — sinkronkan dengan `diff -r` atau jadikan symlink.

---

## Referensi

- [`01-documentation-standards.md`](./01-documentation-standards.md) — standar format & penamaan dokumen.
- [`04-project-conventions.md`](./04-project-conventions.md) — konvensi struktur folder.
- `.agents/AGENTS.md` §14 — pointer protokol ini di rulebook kanonik.
- Standar eksternal: https://agentskills.io/specification

---

*Last Updated: 2026-10-13*
