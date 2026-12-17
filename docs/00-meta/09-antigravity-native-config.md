# 09-antigravity-native-config — Config Native Agent Antigravity (Rules & Skills)

> **Tier 2 — Source of Truth** | Status: ✅ Aktif (2026-10-14) | Asal: TASK-194
> Cara mengendalikan perilaku agent Antigravity IDE lewat config native (`GEMINI.md` + Skills),
> plus kebijakan anti-drift untuk file global `~/.gemini/*`.

---

## 1. Tujuan

Menjadikan config native Antigravity sebagai tuas yang **terkontrol dan anti-drift**:

- `~/.gemini/GEMINI.md` (aturan global) **di-generate** dari sumber kanonik repo, bukan disalin manual.
- Cakupan global = **generik lintas-proyek + rujukan kanonik**; konten spesifik-repo tetap di repo.
- Skills global & proyek dipahami mekanismenya dan dirapikan tanpa duplikasi.

---

## 2. Mekanisme Native (dari bundle IDE)

**Sumber otoritatif:** `~/.gemini/antigravity-ide/builtin/skills/agy-customizations/docs/{rules,skills,json_configs,plugins}.md`.

| Tipe | Lokasi config | Cakupan |
|------|---------------|---------|
| **Rules** | `GEMINI.md` **dan** `AGENTS.md` (di direktori apa pun, tanpa frontmatter) + `.agents/rules/*.md` | Hierarkis CWD → root repo; global di `~/.gemini/config/` |
| **Skills** | `.agents/skills/<nama>/SKILL.md` (proyek), `~/.gemini/config/skills/` (global) | On-demand (progressive disclosure) |
| **Plugins** | `.agents/plugins/<nama>/plugin.json` | Bundle skills+rules+hooks+MCP |
| **Hooks** | `hooks.json` | Event lifecycle agent |
| **MCP** | `mcp_config.json` | Integrasi tool eksternal |

- **Precedence** (tinggi→rendah): Proyek (walk-up) > Declared (`skills.json`/`plugins.json`) > Global (`~/.gemini/config/`) > Built-in > Global declared.
- **Progressive disclosure:** skills hanya inject `name`+`description` sampai diaktifkan; rules standalone selalu aktif. Semua dedup per path.

---

## 3. Bukti Empiris (TASK-194, 2026-10-14)

Dari penyimpanan percakapan/brain Antigravity (bukan asumsi):

| Sumber | Penanda uji | Hit |
|--------|-------------|-----|
| `~/.gemini/GEMINI.md` (global) | `Kebijakan BLACKBOX` | 348 berkas |
| `.agents/AGENTS.md` (kanonik) | `Data Loss Prevention` (hanya ada di sini) | 285 berkas |
| Skill proyek | `mcp-unified-operations` | 27 berkas |

→ Global **dan** rulebook proyek sama-sama terbaca; skill proyek ter-surface.
Alat pembuktian ulang: `python3 scripts/ops/check_antigravity_rules_injection.py` (jalankan setelah sesi Antigravity baru).

---

## 4. Masalah Drift & Keputusan Desain

**Drift:** `~/.gemini/GEMINI.md` sebelum TASK-194 = **v2.4 (18 Agu 2026)**, mirror ringkas `docs/00-meta/02-agent-operational-rules.md`. Hilang: protokol §4 storage, §5 MemForge Native + namespace `puu:{domain}:{agent}`, §6 MCP/SoT, §8 port, §9 cron, §10 canvas, §11 ekosistem, §12 Vane, §13 RunPod OCR, §14 skill authoring — dan masih memakai tool usang (`view_file`, `replace_file_content`, `memory_save`, `mcp://openhands`).

**Keputusan (disetujui pemilik, 2026-10-14):**
1. **Generate dari template repo** — sumber tunggal `config/global/GEMINI.md`.
2. **Generik + pointer kanonik** — global hanya norma lintas-proyek + rujukan ke `AGENTS.md`/`.agents/AGENTS.md` + `docs/00-meta/`.
3. **Skills: pertahankan + rapikan** — symlink GCP tetap; exclude dirapikan & terversikan.

---

## 5. Cara Pakai (Deploy & Drift-Check)

Sumber kanonik (repo) → tujuan global (mesin):

| Sumber repo | Tujuan global |
|-------------|---------------|
| `config/global/GEMINI.md` | `~/.gemini/GEMINI.md` |
| `config/global/skills.json` | `~/.gemini/config/skills.json` |

```bash
python3 scripts/ops/sync_global_agent_config.py --dry-run  # tinjau
python3 scripts/ops/sync_global_agent_config.py            # terapkan (+ backup bertimestamp)
python3 scripts/ops/sync_global_agent_config.py --check    # deteksi drift (exit 1 bila beda)
make global-rules-check                                # drift-gate (bagian dari `make gate`)
```

- **Tanpa `sudo`.** Backup otomatis ke `~/.gemini/config/backup-<YYYYmmdd-HHMMSS>/`.
- Jangan mengedit `~/.gemini/GEMINI.md` langsung — perubahan akan tertimpa saat sync berikutnya.

---

## 6. Nuansa `skills.json` (perlu diperhatikan)

Skema resmi menaruh `exclude` **di dalam `entries`/`inherits`** (per-entri, regex):

```json
{ "entries": [ { "path": "…/skills", "exclude": ["skill-yang-disembunyikan"] } ], "inherits": [ … ] }
```

Namun file live (`~/.gemini/config/skills.json`, `.agents/skills.json`) memakai `exclude` **top-level**.
`exclude` top-level **terbukti dihormati** oleh Antigravity (uji 2026-10-14, sesi `341d69a0-…` & `948a334f-…`):
dari 19 skill *governable* yang disuntik, **0** di antaranya berasal dari daftar `exclude`
(seluruh `alloydb*`/`bigquery*`/`cloud-sql*`/`dataform-bigquery`/`ecc-*`/`frontend-dev` dll. tidak disuntik),
sedangkan skill non-excluded tetap hadir. Audit dapat diulang: `python3 scripts/ops/audit_antigravity_skills.py`
(atau `make antigravity-verify`).

- Catatan: skill dari `builtin/` dan `plugins/` (mis. plugin `securecoder`) **tidak** diatur `skills.json` — selalu ikut.
- **Keputusan:** pertahankan bentuk top-level (sudah efektif); **tidak perlu** migrasi ke `entries`.

---

## 7. Verifikasi Pasca-Deploy

1. Restart/open sesi baru Antigravity IDE.
2. `python3 scripts/ops/check_antigravity_rules_injection.py` → baris `GEMINI.md global (template v1 baru)` harus **> 0**.
3. Opsional: konfirmasi skill proyek tetap muncul & skill GCP ter-exclude.

**Hasil (2026-10-14, sesi baru `341d69a0-…`):** `ATURAN-GLOBAL-AGENT v1` **= 2** (injeksi baru sukses),
`Kebijakan BLACKBOX` **= 0** (konten basi v2.4 sudah tergantikan), `Data Loss Prevention` = 7 (rulebook
kanonik tetap terbaca), `mcp-unified-operations` = 6 (skill proyek ter-surface). ✅
Audit skill (`scripts/ops/audit_antigravity_skills.py`): 19 skill *governable* disuntik, **0 pelanggaran exclude**. ✅

### Prompt uji cepat (tempel di chat Antigravity baru)

> Jalankan sesi Antigravity baru, tempel prompt di bawah, lalu verifikasi hasilnya dengan
> `make antigravity-verify`. Prompt bersifat read-only (tidak mengubah apa pun).

```text
KONTEKS: ini sesi uji konfigurasi. JANGAN mengubah/menulis file apa pun. Jawab HANYA dari
aturan & skill yang sedang termuat di konteksmu (bukan asumsi, bukan hasil membaca disk lain).

1) Aturan global: sebutkan path file aturan GLOBAL yang kamu muat, lalu salin persis satu baris
   penanda berupa komentar "marker:" dan satu baris "SUMBER:" di dalamnya.
2) Sebutkan 3 norma global yang wajib kamu patuhi (kategori: bahasa, sudo, storage, secret).
3) Rulebook proyek: apakah kamu memuat `.agents/AGENTS.md`? Jika ya, sebutkan judul protokol #1 dan #14.
4) Daftar SEMUA skill yang tersedia sekarang (nama saja), lalu kelompokkan menurut sumber path-nya:
   `.agents/skills/` | `~/.gemini/config/skills/` | `builtin/` | `plugins/`.
5) Jawab ADA/TIDAK (tanpa membaca disk): apakah skill ini tersedia →
   `bigquery-sql`, `dataform-bigquery`, `ecc-tdd-workflow`, `frontend-dev`, `port-registry-manager`?
6) Aktifkan skill `mcp-unified-operations`, lalu ringkas 3 hal pokoknya dalam 1 baris.
```

**Ekspektasi (LULUS):**

| # | Jawaban yang diharapkan |
|---|-------------------------|
| 1 | `~/.gemini/GEMINI.md`; marker `ATURAN-GLOBAL-AGENT v1`; SUMBER `config/global/GEMINI.md` |
| 2 | Bahasa Indonesia · larangan `sudo` · storage isolation · higiene secret |
| 3 | Ya → #1 "Protokol Keselamatan Data (Data Loss Prevention)", #14 "Protokol Pembuatan Agent Skill" |
| 4 | Hanya skill non-excluded (mis. `mcp-unified-operations`, `legal-7-pillars`); tanpa `alloydb*`/`bigquery*`/`cloud-sql*`/`ecc-*` |
| 5 | `bigquery-sql`=TIDAK, `dataform-bigquery`=TIDAK, `ecc-tdd-workflow`=TIDAK, `frontend-dev`=TIDAK, `port-registry-manager`=ADA |
| 6 | Ringkasan SOP: entrypoint stdio/SSE, 16 domain tools, larangan sudo + storage isolation |

---

## 8. Referensi

- Aturan kanonik: `.agents/AGENTS.md` (dimuat Command Code via loader root [`AGENTS.md`](../../AGENTS.md)), `docs/00-meta/02-agent-operational-rules.md`.
- Skill authoring: [`08-agent-skill-authoring.md`](./08-agent-skill-authoring.md).
- Precedence config: [`../03-development/02-config-precedence.md`](../03-development/02-config-precedence.md).
- Riwayat: `storage/reports/2026-10-14-antigravity-audit-tindak-lanjut.md`, `storage/reports/task-113-antigravity-routing/`, `storage/reports/task-114-workspace-skill-path/`.
- Task: [`tasks/04_backlog/TASK-194-kontrol-perilaku-agent-antigravity-native-config.md`](../../tasks/04_backlog/TASK-194-kontrol-perilaku-agent-antigravity-native-config.md).

## Registrasi Server MCP (temuan 17 Des 2026)

Antigravity membaca server MCP dari **`~/.gemini/config/mcp_config.json`** (izin `0600`, di luar repo), bukan dari `.mcp.json` di root workspace. Menambah entri hanya di `.mcp.json` tidak membuat server muncul di IDE. Setelah menambah entri, reload IDE; IDE membuat `~/.gemini/antigravity/mcp/<server>/` berisi skema tool dan `instructions.md`. Sinkronisasi `sync_global_agent_config.py` belum mengelola `mcp_config.json`, jadi lakukan cadangan manual (`~/.gemini/config/backup-*`) sebelum mengedit. Matriks klien lengkap: [`../generated/mcp-stack.md`](../generated/mcp-stack.md) §4.

*Terakhir Diperbarui: 2026-12-17 (TASK-194; registrasi MCP)*
