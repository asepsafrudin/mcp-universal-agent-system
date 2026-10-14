# TASK-194: Kendalikan Perilaku Agent IDE Antigravity via Config Native (GEMINI.md + Skills)

**Dibuat:** 2026-10-14  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** Command Code Agent

---

## Deskripsi

Menjadikan **config native Antigravity** sebagai tuas untuk mengendalikan perilaku agent di IDE
Antigravity. Fokus yang disepakati (diskusi 2026-10-14):

1. **Rules & konteks** — `~/.gemini/GEMINI.md` (aturan/konteks agent). Saat ini isinya = mirror
   **v2.4 (2026-08-18)** dari `docs/00-meta/02-agent-operational-rules` → **drift** dari rulebook
   kanonik repo (`.agents/AGENTS.md`, 14 protokol).
2. **Skills** — `~/.gemini/config/skills` (symlink → `workspace/ingest-skill-antigravity`) +
   `~/.gemini/config/skills.json` (`exclude`).

Prinsip: satu arah, cegah drift dua arah — `GEMINI.md` sebaiknya **di-generate** dari sumber kanonik
repo (langkah build + drift-gate), bukan disalin manual. Config `~/.gemini/*` bersifat **global**
(memengaruhi semua proyek) → perubahan bertahap + backup + verifikasi empiris.

**Non-goals (ditunda sampai diminta):** izin/otonomi tool, pemilihan model/provider, toolset MCP.

## Acceptance Criteria

- [x] (Wajib) **RECON READ-ONLY dulu** — petakan permukaan config native + mekanisme rules/skills.
- [x] Schema/setting native Antigravity terdokumentasi (bundle ekstensi + docs): mekanisme rules, skills, precedence global vs proyek.
- [x] Drift `~/.gemini/GEMINI.md` vs rulebook kanonik repo **dikuantifikasi** (diff: apa yang hilang/basi).
- [x] Inventaris skills global vs `.agents/skills/` repo + makna `~/.gemini/config/skills.json → exclude` dipahami.
- [x] Bukti empiris: apa yang benar-benar dibaca IDE (GEMINI.md global/proyek? skills mana?) — dari transkrip/brain, bukan asumsi.
- [x] **Keputusan desain** tercatat: (a) generate vs hand-maintain `GEMINI.md` + sumber tunggalnya; (b) cakupan aturan global (generik + rujukan ke `AGENTS.md`/`docs/00-meta/`); (c) kebijakan skills + sinkronisasi exclude tanpa duplikasi.
- [x] Jika mengubah config: backup bertimestamp ✅, tanpa `sudo` ✅; **verifikasi empiris (restart IDE oleh pemilik): ✅ TERVERIFIKASI** (sesi `341d69a0-…`, 2026-10-14).

## Subtasks

- [x] TASK-194-A: **Recon bundle/schema Antigravity** (read-only) — mekanisme rules & skills native + precedence. (Sumber mekanisme: `~/.gemini/antigravity-ide/builtin/skills/agy-customizations/docs/*.md`.)
- [x] TASK-194-B: **Diff `GEMINI.md`** — bandingkan `~/.gemini/GEMINI.md` dengan `.agents/AGENTS.md` + `docs/00-meta/*`; daftar gap (lihat status report).
- [x] TASK-194-C: **Inventaris skills** — `~/.gemini/config/skills` vs `.agents/skills/`; pahami `skills.json → exclude`.
- [x] TASK-194-D: **Bukti empiris** — telusuri transkrip/brain Antigravity (348/285/27 hit).
- [x] TASK-194-E: **Keputusan desain** (generate GEMINI.md, cakupan global, kebijakan skills) — dicatat di status report.
- [x] TASK-194-F: **Implementasi** — `config/global/*` + `scripts/sync_global_agent_config.py` + drift-gate + deploy + backup.

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perubahan `~/.gemini/*` memengaruhi SEMUA proyek di mesin ini. | Aturan generik + rujukan ke sumber kanonik per-proyek; backup + verifikasi empiris. |
| Drift dua arah GEMINI.md ↔ rulebook repo. | Generate satu arah dari `config/global/GEMINI.md` + drift-gate (`make global-rules-check`). |
| Symlink `skills` adalah live global source (TASK-114). | Dipertahankan sebagai aset bersama; exclude dirapikan & terversikan. |
| Asumsi mekanisme tanpa bukti (kasus TASK-113). | Recon read-only + bukti empiris sebelum mengubah. |

## Catatan

- Referensi: `~/.gemini/GEMINI.md`, `~/.gemini/config/{config,skills,mcp_config}.json`, `~/.gemini/config/skills`,
  TASK-113/TASK-114 (skill routing), handover `storage/reports/2026-10-14-antigravity-audit-tindak-lanjut.md`.
- Konteks pendahulu: TASK-191/192 (sanitasi config Antigravity).
- Dokumentasi hasil: `docs/00-meta/09-antigravity-native-config.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | Command Code Agent | Task dibuat dari diskusi perencanaan; agenda sesi berikutnya (recon read-only dulu). |
| 2026-10-14 | COMPLETED | Command Code Agent | Recon 194-A…D, keputusan 194-E, implementasi 194-F (generate GEMINI.md + drift-gate + skills global kanonik). Verifikasi empiris ✅ (sesi baru `341d69a0-…`). |
| 2026-10-14 | COMPLETED | Command Code Agent | Uji prompt 6-poin di sesi `948a334f-…`: LULUS 6/6 (marker v1, rulebook #1/#14, skill grouped, excluded absen). Audit skill 19 governable, 0 pelanggaran. Ditambah skrip `scripts/audit_antigravity_skills.py` + `make antigravity-verify`. |
