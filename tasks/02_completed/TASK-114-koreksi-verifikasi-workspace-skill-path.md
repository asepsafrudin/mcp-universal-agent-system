# TASK-114: Koreksi Dokumentasi Task-113 & Verifikasi Jalur Skill Level-Workspace Antigravity

**Dibuat:** 2026-07-21
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** Antigravity

---

## Deskripsi

Task susulan dari **TASK-113**. Setelah kronologi symlink `~/.gemini/config/skills
-> /home/aseps/MCP/workspace/ingest-skill-antigravity` ditelusuri ulang, terkonfirmasi
bahwa arah symlink tersebut adalah **hasil keputusan sadar** (dibuat & dibalik
secara sengaja di sesi lain agar isi skill bisa di-commit ke GitHub), bukan bug
Antigravity maupun kecelakaan proses ingest. Ini berarti:

1. Kesimpulan Task-113 soal MCP server custom tidak terdaftar (`sql-mcp-server`,
   `mcp-unified`) **tetap valid**, tidak berubah.
2. Kesimpulan Task-113 soal skill custom (`.agents/skills/`) tidak terbaca Antigravity
   **tetap valid**, tapi satu kalimat di bagian **Catatan** menyesatkan: folder
   `workspace/ingest-skill-antigravity/` disebut "orphan/arsip bukti", padahal
   folder ini adalah **satu-satunya sumber skill global aktif** yang dibaca
   Antigravity untuk **seluruh proyek** di mesin (`aseps`), bukan cuma proyek ini.
   Ini perlu dikoreksi supaya pembaca task di masa depan tidak salah menilai risiko.
3. Root cause "kenapa `.agents/skills/` tidak terbaca" belum tentu murni soal
   MCP config atau symlink global — perlu dicek apakah Antigravity punya jalur
   skill **level-workspace/per-proyek** yang terpisah dari `~/.gemini/config/skills`
   (global, lintas-proyek). Dokumentasi resmi Antigravity menyebut "workspace
   skills override global skills dengan nama sama" — ini mengindikasikan ada
   jalur workspace yang belum diverifikasi keberadaannya di proyek ini.

Task ini tetap **read-only untuk eksplorasi sistem**, kecuali untuk 1 edit
dokumentasi terbatas (koreksi kalimat di Task-113).

## Acceptance Criteria

- [x] Kalimat menyesatkan di bagian **Catatan** `TASK-113-investigasi-antigravity-mcp-skill-routing.md`
      dikoreksi: folder `workspace/ingest-skill-antigravity/` didokumentasikan
      sebagai **live global skill source** (bukan orphan/arsip), lengkap dengan
      catatan risiko lintas-proyek (setiap `git checkout`/`reset`/clone ulang di
      repo ini langsung mengubah skill aktif Antigravity untuk semua proyek di mesin).
- [x] Kronologi pembuatan symlink (dari sesi lain yang sudah diceritakan user)
      dilampirkan sebagai referensi/log di Task-113, supaya provenance-nya
      terdokumentasi permanen — tidak hanya ada di histori chat.
- [x] Dipastikan apakah Antigravity mendukung jalur skill **level-workspace/per-proyek**
      yang terpisah dari `~/.gemini/config/skills` (global) — dibuktikan lewat
      dokumentasi resmi dan/atau eksplorasi konfigurasi lokal, bukan asumsi.
- [x] Jika jalur workspace tersebut ada: didokumentasikan path persisnya dan
      format yang diharapkan (mis. `.antigravity/skills/`, entry di file config
      tertentu, dll).
- [x] Jika jalur workspace TIDAK ada (murni global-only): didokumentasikan
      sebagai temuan resmi, dan opsi yang tersedia hanya dual-registration di
      level global (dengan risiko lintas-proyek yang sudah diketahui).
- [x] Rekomendasi final untuk task perbaikan (implementasi, bukan lagi investigasi)
      ditulis berdasarkan temuan di atas — task ini sendiri TIDAK melakukan
      perubahan konfigurasi skill/MCP apapun.

## Subtasks

- [x] 114-A: **Koreksi dokumentasi Task-113** — edit bagian Catatan, ganti
  narasi "orphan/arsip bukti" menjadi deskripsi akurat (live global source +
  risiko lintas-proyek). Tambahkan juga ringkasan kronologi symlink (siapa
  membuat, kapan, kenapa dibalik arahnya) sebagai sub-bagian baru "Kronologi
  Symlink (Referensi)".

- [x] 114-B: **Cari dokumentasi resmi Antigravity** soal jalur skill level-workspace:
  ```bash
  # cek apakah ada folder skill khusus workspace di proyek ini
  find /home/aseps/MCP -maxdepth 2 -iname "*.antigravity*"
  find /home/aseps/MCP -maxdepth 2 -iname "*skills*" -not -path "*/workspace/*"
  # cek dokumentasi/help resmi dari CLI Antigravity jika tersedia
  antigravity --help 2>/dev/null | grep -i skill
  antigravity config --help 2>/dev/null
  ```
  Cross-check juga lewat UI Antigravity IDE: buka pengaturan Workspace/Project
  Settings, cari opsi terkait "skills path" atau "project skills".

- [x] 114-C: **Jika ditemukan jalur workspace**, uji dengan 1 skill dummy kecil
  (bukan skill produksi) untuk konfirmasi bahwa Antigravity benar-benar
  membacanya dari path tersebut sebelum dianggap solusi valid.

- [x] 114-D: **Tulis rekomendasi final** — bandingkan 2 opsi (workspace path
  jika ada, vs dual-registration global) dari sisi risiko dan effort, sebagai
  input untuk task implementasi berikutnya (TASK-115, belum dibuat).

## Dependensi

- Depends on: TASK-113 (selesai)
- Blocks: Task implementasi perbaikan routing skill/MCP (akan dibuat setelah
  114-D selesai, dengan opsi yang sudah diverifikasi jelas)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Menguji skill dummy (114-C) tidak sengaja mengganggu skill produksi yang sedang aktif. | Gunakan nama skill dummy yang unik dan mudah dikenali (mis. `zzz-test-workspace-path-114`), hapus segera setelah pengujian selesai. |
| Koreksi dokumentasi (114-A) dianggap sebagai "mengubah histori" yang membingungkan. | Jangan hapus isi lama Task-113 — tambahkan sebagai catatan koreksi eksplisit dengan tanggal, bukan menimpa diam-diam. |
| Tidak ditemukan dokumentasi resmi yang jelas soal jalur workspace (kemungkinan fitur ini tidak terdokumentasi publik). | Jika buntu di 114-B, dokumentasikan sebagai "tidak ditemukan bukti keberadaan jalur workspace" dan lanjut ke opsi dual-registration global sebagai fallback, bukan diasumsikan ada. |

## Catatan

- Task ini murni klarifikasi dan investigasi lanjutan — implementasi perbaikan
  sungguhan tetap ditunda ke task terpisah (TASK-115+) setelah opsi final jelas.
- Symlink `~/.gemini/config/skills -> workspace/ingest-skill-antigravity`
  JANGAN diubah arahnya dalam task ini — itu keputusan sadar yang sudah dibuat
  sebelumnya dan masih berfungsi normal untuk kebutuhan saat ini.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-21 | BACKLOG | Claude (dibantu investigasi) | Task dibuat sebagai susulan TASK-113, setelah kronologi symlink diklarifikasi user dan ditemukan kalimat menyesatkan di dokumentasi Task-113. |
