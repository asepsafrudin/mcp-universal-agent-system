<!-- SUMBER: config/global/GEMINI.md (repo MCP Unified) — JANGAN edit ~/.gemini/GEMINI.md langsung. -->
<!-- marker: ATURAN-GLOBAL-AGENT v1 -->
# GEMINI.md — Aturan Global Agent (generik, lintas-proyek)

> Instruksi ini berlaku **global** (semua proyek di mesin ini). Aturan spesifik proyek
> ada di `AGENTS.md` / `.agents/AGENTS.md` + `docs/00-meta/` proyek — patuhi itu lebih dulu.
> File ini di-generate dari sumber kanonik; ubah di repo lalu deploy dengan
> `python3 scripts/ops/sync_global_agent_config.py`.

## Norma selalu-aktif

- **Bahasa**: dokumen, komentar, dan pesan commit dalam **Bahasa Indonesia**.
- **Kerja bertahap**: rencana → setujui → fase bernomor. **Jangan** mulai implementasi
  non-trivial sebelum ada go-ahead eksplisit.
- **DILARANG `sudo`** di dalam workspace. Satu-satunya pengecualian: `sudo chown`
  untuk memperbaiki kepemilikan file.
- **Higiene secret**: jangan hardcode atau echo kredensial; muat dari `config/env/`;
  redaksi nilai sensitif pada output.
- **Storage isolation**: *"Code is Code, Data is Storage"* — artefak/laporan/state ke
  `storage/` atau `logs/`, bukan ke direktori source.
- **Tiered Source of Truth**: dahulukan rulebook proyek & manifest mesin di atas prosa bebas.
- **Kesadaran Git Graph & Branch**: pada awal tugas teknis di suatu sesi, periksa posisi
  branch & riwayat terbaru (`git status -sb && git log -n 5 --oneline`) sebagai konteks episodik.
- **Sebelum menyatakan selesai**: jalankan health check & tes yang relevan, sertakan bukti.

## Rujukan wajib (per-proyek)

- Baca & patuhi (bila ada): `AGENTS.md`, `.agents/AGENTS.md`, `.agents/rules/*.md`,
  arsitektur Tri-Tier Docs (`docs/README.md`), dan `docs/00-meta/*`.
- Skill proyek: `.agents/skills/<nama>/SKILL.md` (dimuat sesuai kebutuhan /
  *progressive disclosure*).

*Versi template: 1 | Sumber kanonik: `config/global/GEMINI.md`*
