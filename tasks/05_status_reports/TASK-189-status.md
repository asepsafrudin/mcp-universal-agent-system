# TASK-189 Status

**Task:** [TASK-189: Triage skill legacy `frontend-dev` & selaraskan penamaan skill (§14)](../04_backlog/TASK-189-triage-skill-legacy-frontend-dev.md)  
**Last Updated:** 2026-10-14 09:00  
**Updated By:** Command Code Agent

---

## Current Status: BACKLOG

Status report dibuat atas permintaan pemilik repo (melengkapi AC 189-D). Task **belum dieksekusi** — murni higienis, prioritas LOW, tanpa dampak runtime.

## Ringkasan

`disabledSkills: ["frontend-dev", ...]` **bukan** dead config — `frontend-dev` adalah skill nyata
(`.agents/skills/frontend-dev/SKILL.md`, `name: frontend-developer`) yang di-exclude **sengaja**,
identik dengan `.agents/skills.json → exclude` (mekanisme dual anti-drift, dok
`docs/02-architecture/20-agentic-enforcement-hardening.md` §Skills). Yang tersisa: (1) keputusan
retire-vs-keep, dan (2) konsistensi penamaan `frontend-developer` (frontmatter) vs `frontend-dev`
(folder & exclude) menurut AGENT_RULES §14 (`name` wajib == nama folder).

## Progress Checklist

- [x] 189-A: Reframe & verifikasi premis (selesai — lihat `## Deskripsi` task).
- [ ] 189-B: Keputusan retire-vs-keep; bila relevan perbaiki `name` frontmatter agar == nama folder.
- [ ] 189-C: Terapkan sinkron di `.agents/skills.json` + `.commandcode/settings.json → disabledSkills`; arsip/hapus artefak bila retire; validasi JSON + `make tasks-check`.
- [ ] 189-D: Status report ini (keputusan + bukti perintah) — **dibuat**, isi keputusan menunggu eksekusi.

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum dimulai (read-only triage dulu) |
| Tests | ⏳ | `make tasks-check` + `make hooks-check` belum dijalankan untuk perubahan |
| Docs | ✅ | Bukti premis terdokumentasi (task file + dok §Skills) |

## Blockers

- Membutuhkan keputusan pemilik repo: **retire** (arsipkan `frontend-dev`) vs **keep** (perbaiki penamaan saja). Default aman = keep + perbaiki `name`.

## Next Steps

1. Jalankan 189-B: grep consumer `frontend-dev` / `frontend-developer` sebelum memutuskan.
2. Bila ada perubahan: sunting **kedua** daftar exclude bersamaan; jangan sentuh `allow`, `deny`, hooks.
3. Validasi: `python -c "import json; json.load(open('.commandcode/settings.json'))"` + `make tasks-check` + `make hooks-check`.
4. Catat keputusan final di laporan ini.
