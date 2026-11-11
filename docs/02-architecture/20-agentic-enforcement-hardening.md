# 20. Penguatan Penegakan Agentic Coding — Hooks, Gates & Stack Kanonik

> Handover program Fase 1–6: menutup celah *"aturan kuat, penegakan nol"* — gate merah jadi hijau,
> rulebook akhirnya terbaca Command Code, 7 hook deterministik, 4 slash command, drift-gate untuk
> manifest & hooks, serta deklarasi stack kanonik.

**Status:** Selesai (Fase 1–5 di-commit; Fase 6 = dokumen ini) · **Tanggal:** 2026-10-12

---

## Overview

Ekosistem ini sebelumnya kuat di **aturan** tetapi nyaris nol di **penegakan**. Temuan yang memicu program:

| Temuan | Bukti |
|--------|-------|
| Rulebook tak termuat | Command Code membaca `<project>/AGENTS.md` **atau** `.commandcode/AGENTS.md`; repo hanya punya `.agents/AGENTS.md` (target symlink `AGENT_RULES.md`, `.kimi-code/AGENTS.md`, `.blackboxrules`) → 13 protokol tak pernah masuk konteks |
| Gate merah diklaim hijau | `servers/tests/test_modular_manifest.py` gagal: `config/port-registry.json` menamai port 8007–8010 sebagai bridge sub-services, bukan `document/bridge/decision/orchestrator` |
| Tanpa hook | Pre-commit hanya `gitleaks`; `pyrightconfig.json`/`pyrefly.toml` menunjuk `services/serena/src` yang tak ada |
| Manifest basi | `tasks/tasks_manifest.json` mengaku source of truth, tetapi hanya memuat 3 aktif / 4 completed (disk: 6 aktif, 86 completed, 42 backlog) |

## 🏗️ Arsitektur Penegakan (berlapis)

```mermaid
flowchart TD
  U[Prompt] --> AG["AGENTS.md (root) → @inline .agents/AGENTS.md"]
  AG --> P{Permission rules}
  P -->|deny| X["Tolak: sudo / rm -rf / .env / .git"]
  P -->|ask| Q[Prompt user]
  P -->|allow| T[Tool]
  T --> PRE["PreToolUse: guard_shell · guard_write · sensitive_read"]
  PRE --> EXEC[Eksekusi tool]
  EXEC --> POST["PostToolUse: test_on_edit (ruff+pytest) · secret_scan"]
  POST --> STOP["Stop: no_ship_gate"]
  G["make gate"] --> L[lint ruff] 
  G --> TS["pytest (99)"] 
  G --> HC["hooks-check (5+12)"] 
  G --> TC["tasks-check (3)"]
```

## 📦 Fase & Artefak

| Fase | Artefak utama | Commit |
|------|---------------|--------|
| 1 — Fondasi & gate | `config/port-registry.json` (fix), `AGENTS.md` (root, loader), `.agents/AGENTS.md` (judul+tautan), `pyrightconfig.json`/`pyrefly.toml`, `Makefile` (`gate`) | `576089c` |
| 2 — Hooks | `.commandcode/hooks/*.py` (7), `.commandcode/settings.json` (wiring), `scripts/test_hooks.sh`, `tests/test_hooks_config.py` | `576089c` |
| 3 — Commands/skills/perms | `.commandcode/commands/*.md` (4), kurasi `permissions` (77→31 wildcard), `disabledSkills` | `576089c` |
| 4 — Hygiene | `scripts/sync_tasks_manifest.py`, `tests/test_tasks_manifest.py`, `tasks/tasks_manifest.json` (sync), deprecation `.cursorrules` + `docs/audit-cline-mcp-settings.md` | `7f37e1d` |
| 5 — Stack kanonik | `README.md` (§Stack Kanonik), `servers/README.md` (banner) | `f6d5ef1` |
| 6 — Handover | dokumen ini | — |

## 🔧 Cara Pakai

### Command Code
- **Restart `cmd`** dulu — hook & custom command dimuat saat startup.
- Hook otomatis: guard shell/write/read, uji on-edit, secret scan, stop-gate, session-start.
- Slash command: `/health`, `/task-claim <TASK-NNN>`, `/status-report <TASK-NNN>`, `/drift-audit`.
- **Plan mode melewati hook** (read-only) — pengaman tetap berlaku lewat `deny` rules.

### Gate lokal
```bash
make gate      # lint + test(99) + hooks-check + tasks-check
make hooks-check
make tasks-check
python3 scripts/sync_tasks_manifest.py   # perbaiki drift manifest
bash scripts/test_hooks.sh               # uji hook offline (12 kasus)
```

### Skills — kebijakan enable/disable
Satu daftar diterapkan **dua** mekanisme agar tidak drift: Cline/Kimi lewat `.agents/skills.json` → `exclude`; Command Code lewat `.commandcode/settings.json` → `disabledSkills`. Keduanya kini **identik (14)** = `ecc-*` (13) + `frontend-dev`.

**Antigravity IDE** (TASK-194) juga menghormati `.agents/skills.json → exclude` **dan** config global `~/.gemini/config/skills.json → exclude` (sisi global menyembunyikan bundle GCP/Datacloud). `exclude` bentuk top-level **terbukti dihormati** (uji 6/6 poin, 2026-10-14). Skill dari `builtin/` & `plugins/` tidak diatur `skills.json`. Detail: [`docs/00-meta/09-antigravity-native-config.md`](./../00-meta/09-antigravity-native-config.md).

**Aktif (13, pengetahuan spesifik proyek):** `cloudflare-tunnel-manager`, `dual-track-legal-governance`, `legal-6-dimensions-evaluator`, `legal-7-pillars`, `mcp-etl-operator`, `mcp-ltm-manager`, `mcp-unified-operations`, `nd-laporan-generator`, `port-registry-manager`, `runpod-manager`, `serena-orchestrator-manager`, `srikandi-automation`, `ssh-connection-manager`.

Rasional: Command Code hanya memuat nama+deskripsi skill saat startup (progressive disclosure), jadi menahan skill domain nyaris tanpa biaya konteks namun menyimpan playbook berharga. Ubah dengan menyunting **kedua** file agar tetap sinkron.

## ⚠️ Gotchas

- **Hooks di-skip di plan mode** — jangan jadikan satu-satunya pengaman.
- **Heredoc ke interpreter = izin macet (TASK-284).** `python <<'PY'` / `bash <<<`
  adalah perintah *opaque*: allow-list konservatif tidak pernah auto-allow sehingga
  jatuh ke ASK, dan klien non-interaktif memetakannya ke `Permission denied by the
  user` tanpa alasan. Gerbang izin (`checkPermissions`) berjalan **sebelum** hook
  PreToolUse, jadi hook tidak bisa mencegahnya. Gunakan `python -c "…"` atau tulis
  skrip ke berkas lalu `python3 file.py`. Ditegakkan oleh guard `guard_shell.py`,
  panduan SessionStart, dan 6 `deny` rule heredoc-interpreter di
  `permissions.deny` (berlaku setelah restart sesi).
- `.commandcode/` semula **untracked**; harus di-commit agar hook/command terbagi ke tim.
- `settings.json` dapat ditulis ulang proses auto-accept → `edit_file` bisa ditolak; kurasi permissions dilakukan via skrip + backup di `config/env/.backup-commandcode-*`.
- **10 id task duplikat** lintas/dalam folder (TASK-107, 109, 115, 116, 031, 032, 029, 033, 040, 119) — ranah Supervisor Agent, belum dirapikan.
- Manifest dimiliki Supervisor Agent; `tasks-check` akan menangkap drift bila generator Supervisor memakai skema berbeda.
- Banner in-place stack **sudah dipasang** di `core/mcp-unified/README.md` (submodule) & `services/modular-mcp/README.md` (git-ignored) — keduanya di luar tree hub, jadi commit-nya dilakukan di **repo masing-masing**, bukan di hub ini.

## ✅ Verifikasi

```bash
pytest servers/tests/test_modular_manifest.py -q   # 24 passed
pytest tests/test_hooks_config.py -q               # 5 passed
pytest tests/test_tasks_manifest.py -q             # 3 passed
bash scripts/test_hooks.sh                          # 12 lulus, 0 gagal
make gate                                           # exit 0
```

## 📖 Referensi

- Aturan kanonik: `.agents/AGENTS.md` (dimuat via root [`AGENTS.md`](../../AGENTS.md))
- Hooks Command Code: `reference/hooks.md`
- Manifest otoritatif proses: `config/modular-servers.json`
