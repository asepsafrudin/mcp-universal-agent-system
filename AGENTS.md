# AGENTS.md — MCP Unified Hub

> **Memori proyek untuk Command Code.** File ini adalah *loader*: berisi norma yang
> selalu aktif, lalu meng-`@`-inline rulebook kanonik lengkap. Aturan kanonik tetap
> berada di **`.agents/AGENTS.md`** (dipakai Cline/Kimi/Cursor) — jangan membuat
> salinan kelima.

## Norma selalu-aktif (ringkas)

- **Bahasa**: dokumen, komentar, dan pesan commit dalam **Bahasa Indonesia**.
- **Kerja bertahap**: rencana → setujui → fase bernomor. **Jangan** mulai implementasi
  non-trivial sebelum ada go-ahead eksplisit.
- **Dilarang `sudo`** di dalam workspace (`/home/aseps/MCP` dimiliki `aseps:aseps`).
  Satu-satunya pengecualian: `sudo chown` untuk memperbaiki kepemilikan.
- **Storage isolation**: *"Code is Code, Data is Storage"* — artefak/laporan/state ke
  `storage/` atau `logs/`, bukan ke direktori source (`core/`, `scripts/`).
- **Namespace LTM zero-leakage**: gunakan `puu:{domain}:{agent}` atau `shared_*`;
  namespace `default` **dilarang**.
- **Port & cron**: konsultasi `config/port-registry.json` dan `config/cron-registry.json`
  sebelum menambah layanan/utinitas terjadwal.
- **Hirarki kebenaran (Tiered Source of Truth)**: memori `docs/00-meta/` dan manifest
  mesin (`config/modular-servers.json`) lebih tinggi dari prosa bebas.
- **Kesadaran Git Graph & Branch**: pada awal tugas teknis, jalankan
  `git status -sb && git log -n 5 --oneline` untuk membaca branch aktif dan kronologi commit terakhir.
- **Sebelum menyatakan selesai**: jalankan health check & test yang relevan, dan
  sertakan bukti eksekusinya.
- **Operasi destruktif fail-closed**: hapus massal hanya lewat manifest + dry-run default
  + abort bila daftar proteksi kosong (gunakan `scripts/ops/prune_storage_backups.py`);
  jangan pernah mendasarkan keputusan hapus pada berkas hasil perintah yang dieksekusi
  paralel. Lihat `storage/reports/INSIDEN-prune-backup-20261126.md`.

## Tooling inti (gunakan yang sudah ada, jangan duplikasi)

- Gate lokal: `make lint` · `make test` · `make gate` (lint + test).
- Gate merge PR: `make pr-gate PR=n` (check wajib CI, fail-closed — `docs/00-meta/15-gate-wajib-ci-dan-proteksi-branch.md`).
- Pengaman mode privat: `make pii-check` (ikut `make gate`) · `make privacy-check` · `make premerge PR=n`.
- Health check: `bash scripts/ops/mcp_health_check.sh`.
- Manifest otoritatif: `config/modular-servers.json` (jangan disalin manual).
- Obat sertifikat skema/manifest: `python3 scripts/ops/generate_systemd_units.py`.
- Config global Antigravity (`~/.gemini`): sumber kanonik `config/global/*`; deploy
  `python3 scripts/ops/sync_global_agent_config.py`; drift-gate `make global-rules-check`
  (lihat `docs/00-meta/09-antigravity-native-config.md`).

## Aturan lengkap (Aturan Inti v4.4)

@.agents/AGENTS.md
