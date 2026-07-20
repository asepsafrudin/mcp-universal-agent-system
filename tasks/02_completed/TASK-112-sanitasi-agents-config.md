# TASK-112: Sanitasi `.agents/` — Isi Protokol Verifikasi & Perbaiki Config yang Rusak/Tidak Portable

**Dibuat:** 2026-07-20
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Depends on:** TASK-105 (105-F, konsolidasi `.agent`/`.blackboxrules`/`AGENT_RULES.md` → `.agents/AGENTS.md`)

---

## Deskripsi

Audit terhadap `.agents/` (dipicu kecurigaan bahwa insiden `walkthrough.md` — klaim penyelesaian TASK-105 tanpa satu pun perubahan ter-push — berakar dari konfigurasi agent, bukan cuma kesalahan sesaat) menemukan tiga masalah struktural:

1. **`.agents/workflows/task-management-system.md` kosong** (cuma frontmatter, 4 baris). Ini satu-satunya file yang namanya menjanjikan aturan "bagaimana agent melaporkan status/penyelesaian task" — dan tidak ada isinya. Di seluruh `.agents/`, tidak ada satupun protokol yang mewajibkan verifikasi sebelum melapor selesai (mis. cek `git log`/`git status` sebelum klaim commit berhasil). Ini kemungkinan besar akar penyebab insiden `walkthrough.md`.

2. **`AGENTS.md` §6 dan `config-precedence.md` mewajibkan baca file yang rusak atau tidak ada**: `cline_config.json` adalah symlink rusak (menunjuk ke `/home/aseps/MCP/config/local/cline_config.json` yang tidak ada di repo), sementara `.clinerules`, `.vscode/mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json` memang sengaja di-`.gitignore` sehingga bisa jadi tidak ada tergantung environment/agent yang menjalankan sesi. Instruksi "WAJIB" untuk sesuatu yang bisa tidak eksis menciptakan preseden buruk: agent bisa "melapor patuh" tanpa benar-benar bisa membaca filenya.

3. **`config-precedence.md` masih mewajibkan checklist awal sesi** (jalankan `mcp_health_check.sh` + baca hingga 5 file config, di **setiap sesi**, bukan cuma task kompleks) — ini secara substansi adalah F-11 (auto-context tiap sesi) dari audit awal yang TASK-105 (105-F) klaim sudah "ditiadakan". Yang sebenarnya terjadi: 105-F cuma mengganti target symlink `.agent`, tidak menyentuh protokol wajib di file ini. F-11 belum benar-benar tuntas, cuma pindah lokasi.

**Catatan:** task ini murni dokumentasi/konfigurasi (file di `.agents/` dan sekitarnya), **tidak menyentuh** `core/mcp-unified` submodule maupun logika orchestrator — jadi tidak perlu alur PR terpisah seperti TASK-106/111.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] `.agents/workflows/task-management-system.md` berisi protokol verifikasi eksplisit sebelum agent boleh melaporkan task/subtask selesai, minimal mencakup:
  - Wajib kutip output nyata (`git log -1 --oneline`, `git status`, atau hasil `ls`/`find` untuk file yang diklaim dibuat) sebagai bukti, bukan asumsi dari pesan commit yang belum dikonfirmasi jalan.
  - Untuk klaim "sudah di-push": wajib tunjukkan output `git push` yang benar-benar menunjukkan update remote (bukan cuma menjalankan command tanpa mengecek exit code/output).
  - Untuk klaim "file dibuat/dipindah": wajib verifikasi file benar-benar ada di path yang disebut setelah operasi, bukan hanya path yang direncanakan.
  - Larangan eksplisit: jangan tulis ringkasan penyelesaian (walkthrough/summary) sebelum langkah verifikasi di atas dilakukan.
- [ ] `AGENTS.md` §6 direvisi: path absolut (`/home/aseps/MCP/...`) yang cuma valid di satu mesin diganti jadi referensi relatif terhadap root workspace, ATAU ditandai eksplisit sebagai "opsional — jika file tidak ada, lanjutkan tanpa keduanya, jangan anggap gagal sebagai blocker diam-diam".
- [ ] `cline_config.json` — symlink rusak diperbaiki (arahkan ke target yang benar-benar ada) atau dihapus dari instruksi wajib di `AGENTS.md` §6 jika memang tidak dimaksudkan portable.
- [ ] `config-precedence.md` "Checklist Awal Sesi" diselaraskan dengan niat asli 105-F: jika health-check-tiap-sesi memang mau dihilangkan, hapus juga dari file ini (bukan cuma dari symlink target `.agent`); jika mau dipertahankan, ubah jadi eksplisit "hanya untuk task kompleks", bukan setiap sesi, dan didokumentasikan alasannya.
- [ ] Setelah revisi, jalankan minimal 1 skenario simulasi: minta agent lain (atau sesi baru) melaporkan penyelesaian sebuah task kecil, dan konfirmasi ia benar-benar mengikuti protokol verifikasi baru sebelum melapor selesai — dokumentasikan hasilnya sebagai bukti protokol berfungsi, bukan cuma ditulis lalu diasumsikan efektif.
- [ ] `tasks/tasks_manifest.json` dan `README.md` diperbarui.

## Subtasks

- [ ] **112-A: Tulis protokol verifikasi di `task-management-system.md`** (~2 jam)
  - Rancang checklist verifikasi (lihat AC di atas), gunakan bahasa imperatif yang tidak ambigu (hindari kata seperti "sebaiknya" — pakai "wajib").

- [ ] **112-B: Audit & perbaiki semua path absolut di `AGENTS.md`** (~1-2 jam)
  - Grep seluruh `.agents/` untuk pola `/home/aseps/MCP` dan path absolut sejenis, evaluasi satu per satu mana yang perlu direlatifkan, mana yang boleh tetap (kalau memang sengaja spesifik-mesin dan sudah didokumentasikan sebagai demikian).

- [ ] **112-C: Perbaiki/hapus symlink `cline_config.json`** (~1 jam)
  - Tentukan apakah file target memang seharusnya ada (kalau iya, buat template default yang aman di-commit) atau instruksi baca file ini dihapus dari protokol wajib.

- [ ] **112-D: Selaraskan `config-precedence.md` dengan niat 105-F** (~1 jam)
  - Bandingkan dengan commit 105-F untuk memahami apa yang sebenarnya dimaksud "auto-context ditiadakan", terapkan konsisten di file ini juga.

- [ ] **112-E: Uji protokol baru dengan skenario nyata** (~1-2 jam)
  - Jalankan simulasi sederhana (task kecil, palsukan skenario "commit gagal tapi agent mau melapor sukses") dan verifikasi protokol baru mencegahnya.
  - Dokumentasikan hasil di `docs/09-proposals/task-112-summary.md`.

## Dependensi

- Depends on: TASK-105 (105-F).
- Tidak memblokir task lain yang sedang berjalan.

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Protokol verifikasi baru dianggap terlalu ketat, memperlambat agent untuk task-task trivial | Bedakan level verifikasi: task trivial (edit teks) cukup konfirmasi file tersimpan; task yang melibatkan git push/deploy wajib kutip output command |
| Menghapus checklist awal sesi di 112-D ternyata menghilangkan konteks yang memang dibutuhkan agent tertentu | Dokumentasikan dengan jelas trade-off-nya di PR description, uji dengan minimal satu sesi kerja nyata sebelum dianggap final |
| Perbaikan `cline_config.json` (112-C) mengekspos kredensial/config sensitif kalau dibuat template default sembarangan | Pastikan template default cuma berisi placeholder, bukan value asli, dan tetap di-`.gitignore` untuk file berisi secret |

## Catatan

Task ini murni tentang *proses dan konfigurasi agent*, bukan kode aplikasi — jadi lebih penting mengutamakan kejelasan bahasa instruksi daripada kompleksitas teknis. Uji dengan cara paling sederhana: baca ulang hasil revisi seolah-olah Anda agent baru yang belum tahu apa-apa tentang proyek ini — apakah instruksinya jelas dan bisa diikuti tanpa berasumsi?

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-20 | BACKLOG | claude | Task dibuat dari audit `.agents/` — dipicu kecurigaan bahwa insiden `walkthrough.md` (TASK-105) berakar dari konfigurasi agent yang tidak punya protokol verifikasi task completion |
