# TASK-189: Triage skill legacy `frontend-dev` & selaraskan penamaan skill (§14)

**Dibuat:** 2026-10-14
**Status:** BACKLOG
**Priority:** LOW
**Assignee:** TBD

---

## Deskripsi

> **KOREKSI PREMIS (2026-10-14).** Draf awal task ini berjudul "Perbaiki dead config `disabledSkills` (`frontend-dev` → `frontend-design`)" dengan asumsi `frontend-dev` adalah typo. Asumsi itu **TERTOLAK** oleh bukti; task direframe menjadi triage yang jujur.

Fakta terverifikasi:
- `.agents/skills/frontend-dev/SKILL.md` adalah **skill nyata**: frontmatter `name: frontend-developer`, `origin: skills/registry/frontend-dev.yaml`, `disableModelInvocation: true`; sumber registry `skills/registry/frontend-dev.yaml` juga ada.
- `.commandcode/settings.json → disabledSkills` memuat `frontend-dev` **secara sengaja**, identik dengan `.agents/skills.json → exclude` (14 = `ecc-*` 13 + `frontend-dev`). Mekanisme dual ini terdokumentasi di `docs/02-architecture/20-agentic-enforcement-hardening.md` §Skills (baris 70): "Satu daftar diterapkan **dua** mekanisme agar tidak drift."
- Jadi `disabledSkills: [... "frontend-dev"]` **bukan dead config**. Klaim "2 kemunculan" menyesatkan: satu di `disabledSkills` (sah), satu lagi menempel di dalam string entri `Shell(...)` allow-list (teks pesan commit) yang **tidak boleh disentuh**.

Dua pertanyaan nyata yang tersisa:
1. **Retire vs keep**: apakah skill legacy `frontend-dev` (frontend-developer) masih diperlukan, atau sudah tergantikan `frontend-design` (TASK-188) sehingga layak diarsipkan?
2. **Konsistensi penamaan (§14)**: frontmatter skill bernama `frontend-developer` sedangkan folder & entri exclude bernama `frontend-dev` — AGENT_RULES §14 mewajibkan `name` **sama persis** dengan nama folder.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Investigasi read-only dulu: pastikan apakah `frontend-dev` masih dirujuk consumer mana pun (registry, `disableModelInvocation`, docs) sebelum mengambil keputusan.
- [ ] Keputusan eksplisit tercatat (retire / keep + perbaiki nama) beserta alasan.
- [ ] JIKA mengubah daftar exclude: **kedua** file disunting bersamaan (`.agents/skills.json` + `.commandcode/settings.json → disabledSkills`) agar tetap identik (anti-drift, dok §Skills). Bila mengarsipkan: hapus pula `skills/registry/frontend-dev.yaml` + `.agents/skills/frontend-dev/`.
- [ ] `python -c "import json; json.load(open('.commandcode/settings.json'))"` lolos (JSON tetap valid).
- [ ] `make tasks-check` dan `make hooks-check` hijau setelah perubahan.
- [ ] Perubahan hanya menyentuh berkas terkait skill `frontend-dev`/exclude — **tidak menyentuh `allow`, `deny`, hooks, atau berkas tak terkait**.
- [ ] `__pycache__/` dan `taste/` TIDAK disentuh.

## Subtasks

- [ ] 189-A: Reframe & verifikasi premis (selesai — lihat Deskripsi).
- [ ] 189-B: Keputusan retire-vs-keep; bila relevan perbaiki `name` frontmatter agar == nama folder.
- [ ] 189-C: Terapkan secara sinkron di kedua berkas exclude; arsip/hapus artefak bila retire; validasi JSON + `make tasks-check`.
- [ ] 189-D: Tulis status report `tasks/05_status_reports/TASK-189-status.md` (keputusan + bukti perintah).

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mengulang kesalahan awal (menganggap `frontend-dev` typo) dan mengedit entri allow-list baris commit | Deskripsi menegaskan kedua kemunculan itu berbeda; AC melarang menyentuh `allow` |
| Mengubah hanya satu dari dua daftar exclude → drift | AC mewajibkan sunting `.agents/skills.json` + `settings.json` bersamaan |
| Menghapus skill yang masih dipakai consumer | Subtask 189-B wajib grep consumer dulu; default aman = keep + perbaiki penamaan saja |

## Catatan

- Prioritas LOW: murni higienis, tanpa dampak runtime.
- `tasks/tasks_manifest.json` diregenerasi via `scripts/sync_tasks_manifest.py` (jangan edit manual).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | cline-ide | Draf awal: "perbaiki typo `disabledSkills` `frontend-dev`" |
| 2026-10-14 | BACKLOG | commandcode | **Reframe**: premis "typo" tertolak (`frontend-dev` = skill nyata, disable sengaja & terdokumentasi). Task menjadi triage legacy + konsistensi penamaan §14. |
