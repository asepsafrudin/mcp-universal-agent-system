# TASK-113: Investigasi Kebocoran Prioritas Routing — Antigravity IDE Mengabaikan MCP & Skill Custom

**Dibuat:** 2026-07-21
**Status:** ✅ COMPLETED
**Priority:** HIGH
**Assignee:** Antigravity

---

## Deskripsi

Ditemukan indikasi bahwa Antigravity IDE Agent secara konsisten menggunakan
**skill bundling default global** (`~/.gemini/skills`, disalin sebagai bukti
ke `workspace/ingest-skill-antigravity/` untuk investigasi) alih-alih
memanggil MCP server custom (`sql-mcp-server`, `mcp-unified`, dll) dan skill
proyek yang sudah dibangun di `.agents/skills/` (`mcp-ltm-manager`,
`ecc-postgres-patterns`, dst).

Root cause sementara (dugaan, belum diverifikasi lokal): repo ini **tidak
memiliki file konfigurasi berformat native Antigravity**. Yang ada hanyalah
konfigurasi untuk tools lain (`.blackboxrules` → Blackbox AI, `cline_config.json`
→ Cline, `.codex` → Codex). Konvensi resmi Antigravity menggunakan
`~/.gemini/skills` (skill) dan `~/.gemini/config/mcp_config.json` (MCP server),
bukan `AGENTS.md` / `.agents/skills/`. Jika benar, agent mungkin **tidak pernah
membaca** rules dan skill custom dari repo ini — bukan soal preferensi agent
terhadap skill bawaan, melainkan skill custom memang tidak berada di search
path yang dicek Antigravity.

Task ini murni **investigasi read-only** — dilarang mengubah/menghapus apapun
di `~/.gemini/` atau pengaturan Antigravity IDE selama proses ini berjalan.

## Acceptance Criteria

- [x] Origin skill bundle di `workspace/ingest-skill-antigravity/` terkonfirmasi
      identik/tidak dengan isi `~/.gemini/skills` (dibuktikan dengan diff, bukan asumsi).
- [x] Isi `~/.gemini/config/mcp_config.json` (atau lokasi setara yang ditemukan)
      terdokumentasi lengkap — server apa saja yang terdaftar di sana.
- [x] Status pendaftaran MCP server custom proyek (`sql-mcp-server`, `mcp-unified`,
      dan submodule `core`/`deployments` lain) di Antigravity dipastikan: terdaftar
      atau tidak.
- [x] Status keterbacaan `.agents/skills/` dan `AGENTS.md` oleh Antigravity
      dipastikan: apakah ada symlink/reference dari `~/.gemini/skills` ke path
      proyek ini, atau tidak ada sama sekali.
- [x] Total jumlah tool gabungan dari seluruh MCP server aktif dihitung dan
      dibandingkan terhadap batas 100 tool Antigravity (jika limit ini berlaku
      di versi Antigravity yang dipakai — verifikasi dulu di changelog/docs resmi).
- [x] Minimal 1 uji empiris terkontrol dijalankan: prompt yang secara semantik
      HANYA cocok dengan skill/MCP custom (bukan skill bawaan GCP), lalu tool/skill
      yang benar-benar terpanggil dicatat dari Agent Manager dashboard.
- [x] Seluruh temuan (screenshot, output command, log Agent Manager) dikumpulkan
      sebagai bukti di `storage/reports/task-113-antigravity-routing/`.
- [x] Laporan akhir ditulis dalam format ringkas: root cause terkonfirmasi +
      rekomendasi perbaikan (jika ada gap konfigurasi yang ditemukan).

## Subtasks

- [x] 113-A: **Cek origin skill bundle** — jalankan:
  ```bash
  diff -rq ~/.gemini/skills /home/aseps/MCP/workspace/ingest-skill-antigravity
  ```
  Catat apakah hasilnya identik, sebagian, atau tidak ada overlap sama sekali.

- [x] 113-B: **Baca konfigurasi MCP resmi Antigravity**:
  ```bash
  cat ~/.gemini/config/mcp_config.json 2>/dev/null || echo "File tidak ditemukan di path ini"
  find ~/.gemini -iname "*mcp*" -type f 2>/dev/null
  ```
  Bandingkan isinya dengan `blackbox_mcp_settings.json` dan `cline_config.json`
  di root repo — apakah server yang sama terdaftar di semua, atau hanya sebagian?

- [x] 113-C: **Cek apakah `.agents/skills/` terhubung ke Antigravity**:
  ```bash
  ls -la ~/.gemini/skills | grep -i "mcp-ltm-manager\|ecc-"
  find ~/.gemini -type l  # cari symlink yang mungkin mengarah ke repo project
  ```
  Buka juga pengaturan "Manage MCP Servers" / workspace settings di UI Antigravity
  IDE untuk cross-check visual (screenshot).

- [x] 113-D: **Hitung total tool aktif** dari seluruh MCP server yang terdaftar
  (via UI "Manage MCP Servers" Antigravity), bandingkan dengan angka di panel
  customization budget yang sudah diambil sebelumnya (GitHub 44, Supabase 20,
  notebooks 11, visualization 1, dst).

- [x] 113-E: **Uji empiris terkontrol** — di workspace project (bukan workspace
  ingest), beri prompt yang eksplisit menyasar domain proyek nyata (misal:
  "simpan catatan progres ini ke long term memory dengan namespace korespondensi"
  atau "jalankan query performa pada tabel korespondensi_raw_pool"). Amati:
  - Skill apa yang Antigravity klaim gunakan (biasanya ditampilkan di UI/step trace)
  - Apakah MCP tool custom (`memory_search`, `execute_sql`, dst) benar-benar terpanggil
  - Screenshot / copy log lengkap dari Agent Manager dashboard

- [x] 113-F: **Kompilasi bukti** ke `storage/reports/task-113-antigravity-routing/`,
  format nama file: `{subtask}_{deskripsi_singkat}.{ext}` (mengikuti Protokol
  Manajemen File & Artefak di `AGENTS.md`).

- [x] 113-G: **Tulis laporan akhir** merangkum akar masalah dan rekomendasi.
  JANGAN lakukan perubahan konfigurasi apapun di tahap ini — laporan dulu,
  perbaikan jadi task terpisah setelah root cause terkonfirmasi.

## Dependensi

- Depends on: None (murni investigasi read-only lokal)
- Blocks: Task perbaikan konfigurasi MCP/skill routing (akan dibuat setelah
  root cause terkonfirmasi dari laporan task ini)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Tidak sengaja mengubah/menghapus isi `~/.gemini/` saat eksplorasi. | Semua command di atas bersifat read-only (`cat`, `diff`, `find`, `ls`). Dilarang keras menjalankan `rm`, `mv`, atau edit apapun di `~/.gemini/` selama task ini berjalan. |
| Kesimpulan prematur sebelum semua subtask selesai. | Laporan akhir (113-G) hanya ditulis setelah 113-A s.d. 113-F lengkap dengan bukti, bukan asumsi. |
| Versi/konfigurasi Antigravity berbeda dari dokumentasi publik yang dirujuk (`~/.gemini/...`). | Jika path yang dirujuk tidak ditemukan, dokumentasikan path aktual yang ditemukan di sistem sebagai temuan tersendiri — jangan paksakan asumsi path lama. |

## Catatan

- Task ini murni untuk diagnosis, bukan implementasi.
- **KOREKSI (Task-114):** Folder asal bukti (`workspace/ingest-skill-antigravity/`) **BUKAN** orphan/arsip bukti, melainkan **live global skill source**. Symlink `~/.gemini/config/skills` sengaja dibalik mengarah ke folder tersebut oleh user di sesi lain agar isi skill global bisa di-commit ke Git. Segala perubahan pada folder ini akan langsung berdampak mengubah skill aktif Antigravity untuk **seluruh proyek** di mesin ini.
- **Kronologi Symlink (Referensi):** Symlink ini dibuat dan dibalik secara sengaja oleh user agar pengelolaan skill bawaan bisa dilacak via version control di repo ini. Ini adalah keputusan sadar dan bukan bug sistem.
- Setelah laporan dan bukti diunggah, task lanjutan (perbaikan konfigurasi,
  jika diperlukan) akan dibuat terpisah dengan nomor task baru.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-21 | BACKLOG | Claude (dibantu investigasi) | Task dibuat dari rangkaian analisis customization budget Antigravity IDE dan dugaan MCP/skill custom tidak terpanggil. |
