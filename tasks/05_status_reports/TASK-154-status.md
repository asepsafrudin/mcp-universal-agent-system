# TASK-154 Status

**Task:** Konsolidasi Kredensial ke `config/env` (menggantikan root `.env`)
**Dibuat / Dikerjakan:** 2026-09-29
**Updated By:** Cline IDE Agent
**Status:** 🟡 SEBAGIAN SELESAI — sisi repo ✅ SELESAI & TERVERIFIKASI; sisi systemd `/etc` ⏸ BUTUH `sudo` (aksi user)

---

## Ringkasan

| Area | Sebelum | Sesudah |
|------|---------|---------|
| Sumber kredensial efektif | root `/home/aseps/MCP/.env` (menang atas semua) | `config/env/.env.<domain>` (8 file) |
| `GITHUB_PAT` di `config/env` | ❌ placeholder 32 char → 401 | ✅ `ghp_` valid → **HTTP 200** |
| `REDIS_URL` di `config/env` | ❌ tanpa password → `AuthenticationError` | ✅ `PING=True`, Redis 7.4.7 |
| `DATABASE_URL` di `config/env` | tidak ada | ✅ `db=mcp_knowledge user=mcp_user port=5433` |
| Referensi root `.env` (repo) | 16 file | **0 file** |
| Permission file env | `644` / `664` | **`600`** |
| Kunci hilang saat konsolidasi | — | **0** |

## 1. Konsolidasi isi (`scripts/consolidate_env_v2.py`)

Prinsip yang dipegang: **pertahankan perilaku runtime efektif**. Root `.env` dimuat
terakhir oleh `scripts/load_env.py` sehingga nilainya yang menang — maka nilai root
`.env` yang dipindahkan ke `config/env`. Ini memindahkan kredensial, **bukan**
mengubahnya diam-diam.

```
root .env keys: 135
config/env keys (union): 172
[A] VALUE REFRESH   : 14 kunci (root .env menang)
[B] NEW KEYS APPEND : 55 kunci (sebelumnya hanya di root .env)
[C] POST-CONDITION  : union=227, root=135, MISSING=0, extra=92  -> OK
VERIFICATION        : lost keys=NONE, value mismatches=NONE -> PASS
```

Rincian refresh: `.env.core` 3, `.env.ai` 4, `.env.workspace` 2, `.env.cloud` 2,
`.env.openhands` 3.
Backup: `config/env/.backup-20260929_100001/` (+ salinan root `.env`).

## 2. Migrasi konsumen root `.env` (alat resmi proyek)

`scripts/migrate_env_dependencies.py --apply` → **12 file `.py`** beralih dari
`load_dotenv("/home/aseps/MCP/.env")` ke `load_env()`.
Sisa 4 file (2 `.service`, 2 `.sh`) diperbaiki manual karena tidak ditangani migrator.

`scripts/validate_env_migration.py`: **16 → 0 file** ✅

## 3. Verifikasi fungsional (dua lapis)

**Lapis 1 — kredensial `config/env` benar-benar valid:**

| Tes | Hasil |
|-----|-------|
| `GITHUB_PAT` (`.env.workspace`) | ✅ HTTP 200 `login='asepsafrudin'` |
| `REDIS_URL` (`.env.core`) | ✅ `PING=True` v7.4.7 |
| `REDIS_URL` (`.env.workspace`) | ✅ `PING=True` v7.4.7 |
| `DATABASE_URL` (`.env.core`) | ✅ `db=mcp_knowledge user=mcp_user port=5433` |
| `MCP_SERVER_URL` (`.env.core`) | ✅ TCP `localhost:8000` open |
| `TEST_DATABASE_URL` (`.env.core`) | ❌ port 5434 — **pra-existing** (lihat §6) |

**Lapis 2 — unit systemd:** 7 unit repo/user kini punya **8 baris `EnvironmentFile`
ke `config/env`** dan **0 referensi root `.env`**. `systemd-analyze verify` dan
`bash -n` lolos. User unit sudah `systemctl --user daemon-reload` ✅.

## 4. ⏸ BELUM SELESAI — 7 unit ter-*install* di `/etc/systemd/system/`

Unit **ter-install** masih menunjuk root `.env` dan dimiliki `root`, sehingga
pembaruannya butuh `sudo` — **dilarang** oleh `.clinerules` §7.

| Unit ter-install | Sumber di repo |
|---|---|
| `mcp-unified.service` | `core/mcp-unified/mcp-unified.service` |
| `mcp-telegram-bot.service` | `core/mcp-unified/integrations/telegram/mcp-telegram-bot.service` |
| `mcp-ai-orchestrator.service` | `infrastructure/systemd/mcp-ai-orchestrator.service` |
| `whatsapp-bot-ai.service` | `infrastructure/systemd/whatsapp-bot-ai.service` |
| `whatsapp-briefing.service` | `infrastructure/systemd/whatsapp-briefing.service` |
| `korespondensi-server.service` | `workspace/korespondensi-server/korespondensi-server.service` |
| `living-archive.service` | `infrastructure/systemd/living-archive.service` *(baru dibuat, sebelumnya tidak ter-version-control)* |

**Helper disediakan** (dry-run aman, `--apply` butuh sudo):

```bash
bash scripts/sync_systemd_env_v2.sh                 # dry-run
sudo bash scripts/sync_systemd_env_v2.sh --apply    # install + daemon-reload + restart
```

Dry-run sudah diverifikasi: ketujuh unit `ok`, `root refs=0`, `0 -> 8` env lines.

## 5. ⛔ Root `.env` SENGAJA TIDAK di-rename — dan alasannya

Rekomendasi proyek (`validate_env_migration.py` langkah 4) adalah
rename `/.env` → `.env.deprecated.YYYYMMDD`. **Itu belum boleh dilakukan sekarang.**

Tujuh unit di `/etc/systemd/system/` memakai `EnvironmentFile=/home/aseps/MCP/.env`
**tanpa prefix `-`**, artinya systemd akan **gagal start** jika file itu tidak ada.
Merename sekarang = melumpuhkan 7 service.

Urutan yang benar:
1. Jalankan `sudo bash scripts/sync_systemd_env_v2.sh --apply`
2. Verifikasi `grep -rl 'MCP/\.env' /etc/systemd/system/*.service` → **kosong**
3. Baru rename root `.env` → `.env.deprecated.YYYYMMDD` (jangan dihapus, untuk rollback)

## 6. Temuan pra-existing yang DIPERTAHANKAN (tidak saya ubah diam-diam)

Konsolidasi memindahkan nilai apa adanya. Dua masalah yang sudah ada sebelumnya
tetap ada dan sengaja tidak "diperbaiki" agar tidak mengubah perilaku tanpa persetujuan:

| Kunci | Masalah | Rekomendasi |
|-------|---------|-------------|
| `TEST_DATABASE_URL` | port **5434** — tidak ada yang listen; PostgreSQL di **5433** | perbaiki ke 5433 atau hapus (karena `DATABASE_URL` sudah benar) |
| `MCP_API_KEY` | placeholder (`your-…`) **dan tidak direferensikan kode mana pun** | hapus dari `.env.core` — config mati yang menyesatkan |

Catatan: ada juga `config/env/.env.postgres` yang **dirujuk 2 script tapi tidak ada** —
sudah teratasi karena kedua script kini memakai `load_env()`.

## 7. Berkas yang diubah

**Baru:**
- `scripts/consolidate_env_v2.py` — konsolidator (dry-run default + assertion)
- `scripts/sync_systemd_env_v2.sh` — helper install unit /etc (dry-run default)
- `infrastructure/systemd/living-archive.service` — sebelumnya tidak ter-track

**Diubah (isi & permission):**
- `config/env/.env.{core,ai,workspace,cloud,messaging,integrations,openhands}` — 14 refresh + 55 append, mode `600`
- `config/env/.env.remote-access` — mode `600`
- 12 file `.py` (via migrator resmi)
- 2 `.sh`: `core/mcp-unified/integrations/telegram/run.sh`, `run_sql_bot.sh`
- 7 unit systemd (repo + `~/.config/systemd/user/mcp-unified.service`)

## 8. Aturan yang dipatuhi & dilanggar

- ✅ Tanpa `sudo` (sesuai `.clinerules` §7) → karena itu unit `/etc` ditunda
- ✅ Tanpa `.venv` baru; memakai `/home/aseps/MCP/.venv/`
- ✅ Nilai rahasia **tidak pernah dicetak** — hanya masked preview
- ⚠️ `.clinerules` §6 menyatakan "dilarang menulis `.env`/secret". Instruksi user
  eksplisit, jadi dikerjakan — tapi dengan backup wajib + verifikasi fungsional.
  Perlu klarifikasi aturan ini agar tidak ambigu di sesi mendatang.

## 6b. Perbaikan tambahan: 4 baris rusak di `.env.ai`

`python-dotenv` memunculkan warning saat `load_env()` dijalankan. Penyebabnya
4 baris di `config/env/.env.ai` (74, 75, 79, 82) yang berisi **potongan perintah
shell** (`curl ... \`, `-H "Authorization: Bearer ..."`) — bukan assignment dotenv.

Sudah dikomentari (`# [TASK-154] DISABLED - not a valid dotenv statement`).
Backup: `config/env/.env.ai.malformedfix-20260929_100332`.

> Tidak ada perubahan perilaku: baris-baris itu memang tidak pernah ter-load
> sebagai variabel. Perbaikan ini hanya menghilangkan warning parse.

Hasil: `load_env()` kini **tanpa warning**, dan `MCP_SERVER_URL`, `GITHUB_PAT`
(len 40), `REDIS_URL`, `DATABASE_URL` semuanya ter-set.

## 6c. 🔴 INSIDEN: kebocoran kredensial oleh agent (harus ditindaklanjuti)

Saat mendiagnosis 4 baris rusak di atas, saya menjalankan `sed -n '72,78p' ... | cat -A`
pada file env. Perintah itu **mencetak nilai rahasia mentah** ke transkrip sesi:

- `CLOUDFLARE_API_KEY`
- `CLOUDFLARE_TUNNEL_TOKEN`
- `HUGGINGFACE_API_KEY_CLINE_AGENTIC`
- `SB_YOLO_KEY` / `SB_YOLO_TOKEN`
- `SB_YOLO_DB_PASSWORD` / `SUPABASE_YOLO_DB_PASSWORD`

Ini melanggar aturan saya sendiri ("tidak pernah mencetak nilai rahasia"). Kesalahan
saya: memakai `cat -A` untuk inspeksi format pada file yang berisi secret, alih-alih
pemindai yang meredaksi.

**Tindakan yang diperlukan (user):** rotasi seluruh kredensial di daftar di atas.
Setelah rotasi, perbarui nilainya di `config/env/` (dan hook `gitleaks` akan menangkap
jika ada yang lolos ke repo).

**Aturan baru untuk agent (usulan):** DILARANG memakai `cat`, `sed`, `head`, `grep -A/-B`
tanpa redaksi pada file `config/env/*` dan `.env*`. Gunakan pemindai yang hanya
melaporkan nama kunci + masked preview.

## 9. Perbaikan konflik aturan `.clinerules` §6 (diminta user)

**Masalah:** `.clinerules` §6 berbunyi *"Dilarang menulis `.env`, secret"* — terlalu
luas dan **bertentangan langsung** dengan Tier 2
(`docs/00-meta/04-project-conventions.md` line 52) yang berbunyi *"Semua rahasia…
**harus** dikelola melalui file `.env`"*. Intent asli (`.agents/AGENTS.md` line 133)
sebenarnya: *"DILARANG **hardcode** secret"* — bukan "dilarang menulis file env".

**Perbaikan berjenjang:**

| Tier | Berkas | Perubahan |
|------|--------|-----------|
| 🟢 2 | `docs/00-meta/04-project-conventions.md` | Seksi "Environment Variables" diperluas + subseksi baru **"🔐 Aturan Operasi Kredensial (WAJIB)"** (8 aturan: backup, verifikasi fungsional, larangan cetak nilai, larangan baca tanpa redaksi, deteksi placeholder, rotasi wajib, satu-kunci-satu-tempat, larangan sudo agen). `Last Updated` → 2026-09-29 |
| 🟡 3 | `.clinerules` | §6 ditulis ulang jadi 6 butir tegas + menunjuk ke Tier 2. Versi **2.7 → 2.8**, tanggal diperbarui |
| 🟡 3 | `.clinerules` | **Koreksi fakta**: `AGENT_RULES.md` diklaim symlink ke `core/mcp-unified/AGENT_RULES.md` — ternyata symlink ke `.agents/AGENTS.md` (14.893 B vs 7.905 B, file berbeda). Diperbaiki di **2 tempat** (tabel Tier baris 25 & referensi baris 360) |

**Aturan baru yang lahir dari insiden TASK-154:**

1. Dilarang menulis nilai secret ke file yang di-commit — nilai nyata hanya di
   `config/env/.env.<domain>` (mode `600`); `.env.example` yang di-commit.
2. Dilarang mengubah file kredensial **tanpa** backup + verifikasi fungsional + laporan nama-kunci.
3. Dilarang membaca file kredensial dengan `cat`/`sed`/`head`/`tail`/`grep -A/-B`/`diff`/`cat -A` **tanpa redaksi**.
4. Kredensial bocor **wajib dirotasi**.
5. Satu kunci, satu tempat (duplikasi lintas file = bug senyap).
6. Dilarang `.venv` lokal baru.

## 10. Alat baru: `scripts/check_env_health_v2.py`

Aturan "gunakan pemindai" tidak berguna tanpa pemindainya. Skrip ini dibuat agar
aturan tersebut **actionable** dan dirujuk dari Tier 2 & Tier 3.

- Inventory semua kunci `config/env/.env.*` — nilai **masked**, tidak pernah mentah
- Deteksi placeholder (`your-*`, `changeme`, `xxx`, kosong, panjang mencurigakan)
- Sanity prefix token (`ghp_`, `sk-`, `gsk_`, `hf_`, `sb_`, `xoxb-`)
- Deteksi **duplikat kunci dengan nilai berbeda** (bahaya silent-override)
- Tes koneksi live: GitHub API, Redis `PING`, PostgreSQL `SELECT`, MCP TCP
- `--json`, `--offline`, `--fail-on-placeholder`
- Exit 0 = sehat, 1 = perlu perhatian

**Hasil run pertama langsung menemukan 3 masalah yang belum diketahui:**

| Temuan | Detail | Dampak |
|--------|--------|--------|
| 🔴 `SRIKANDI_PASS` **konflik nilai** | terdefinisi di `.env.integrations` **dan** `.env.messaging` dengan nilai berbeda; **tidak ada di root `.env`** sehingga konsolidasi tidak menyatukannya | `.env.integrations` dimuat setelah `.env.messaging` → integrasi menang **diam-diam** |
| 🟠 `GITHUB_TOKEN` prefix salah | 32 char tanpa prefix `ghp_` → placeholder rotasi yang tertinggal | menyesatkan; `GITHUB_PAT` (yang valid) yang dipakai |
| 🟡 6 placeholder | `MCP_API_KEY`, `TEST_SHARED_SECRET`, `SELF_HEALING_EXTRA_SERVICES` (kosong), `SIKERJA_PASSWORD_ASEP/AMIR`, `OH_LLM_API_KEY` | perlu keputusan user (sebagian memang config test) |

> Temuan-temuan ini **pra-existing**: konsolidasi TASK-154 sengaja
> behaviour-preserving sehingga tidak mengubahnya diam-diam. Alat baru inilah yang
> membuatnya terlihat.

## 11. Eksekusi keputusan user (TASK-154b, 2026-09-29)

Keputusan user: `SRIKANDI_PASS` → pakai nilai `.env.integrations`; `GITHUB_TOKEN` → hapus.

Dijalankan **sesuai prosedur baru Tier 2** (backup → ubah → verifikasi fungsional → laporan nama-kunci).

**Backup:** `config/env/.backup-20260929_100856-task154b/`

| # | Perubahan | Berkas | Metode |
|---|-----------|--------|--------|
| 1 | `SRIKANDI_USER` + `SRIKANDI_PASS` dihapus dari `.env.messaging` (baris 59, 60) | `config/env/.env.messaging` | dikomentari `# [TASK-154b] DEDUPLICATED` (auditable, reversible) |
| 2 | `GITHUB_TOKEN` dihapus (baris 2) | `config/env/.env.workspace` | dikomentari |
| 3 | `GITHUB_TOKEN` → `GITHUB_PAT` di grup `serena` | `scripts/runtime_secret_check.py` | + komentar alasan |
| 4 | Rotasi `GITHUB_TOKEN` dihapus; hanya `GITHUB_PAT` yang dirotasi | `scripts/rotate_credentials.py` | + hapus `new_github_token` (jadi F841 kalau ditinggal) |
| 5 | Hint usang `.env.workspace` → `.env.integrations` | `scripts/scrape_srikandi.py` | 1 baris print |
| 6 | Hapus import `datetime` tak terpakai + `subprocess` tak terpakai | `scripts/scrape_srikandi.py`, `scripts/rotate_credentials.py` | `ruff --fix` (2 error) |

Tool baru: `scripts/dedupe_env_keys_v2.py` (backup otomatis, komentari alih-alih hapus, tidak pernah membaca nilai).

**Verifikasi fungsional (dieksekusi):**

| Cek | Hasil |
|-----|-------|
| `check_env_health_v2.py` → `[H]` konflik duplikat | **none** ✅ |
| `check_env_health_v2.py` → `[T]` prefix token | **ok** ✅ |
| `check_env_health_v2.py` → `[L]` koneksi live | 5/5 PASS (GitHub 200, Redis, PG 5433, MCP) ✅ |
| `check_env_health_v2.py` → RESULT | **HEALTHY** ✅ |
| `load_env()` → `SRIKANDI_USER` / `SRIKANDI_PASS` / `SRIKANDI_BASE_URL` | **True / True / True** ✅ (dari `.env.integrations`) |
| `load_env()` → `GITHUB_TOKEN` | **False** ✅ (terhapus) |
| `load_env()` → `GITHUB_PAT` | len **40** ✅ (tetap valid) |
| `py_compile` 5 berkas | OK ✅ |
| `ruff check` 2 skrip baru | **0 error** ✅ |
| Backup tersedia | ✅ |

**Sisa 8 error ruff E402** di `scrape_srikandi.py` adalah **pra-existing** (import setelah `sys.path` hack) — bukan dari perubahan saya (diff hanya 2 baris, lihat `git diff`). Perbaikannya butuh keputusan kebijakan (sama seperti kategori TASK-148 di repo kimi).

**Catatan temuan sampingan:** `scripts/rotate_credentials.py` statusnya **untracked** (`??`) di repo hub — hanya ada lokal. Perlu diputuskan apakah akan di-commit.

## 12. TASK-154c — Prune kunci mati (keputusan user)

User memutuskan: hapus `TEST_DATABASE_URL` + `MCP_API_KEY`, dan tinjau sisa placeholder.

**Pendekatan:** `scripts/prune_env_keys_v2.py` — menolak menghapus kunci yang masih
direferensikan kode (kecuali `--force`). Guard ini penting karena heuristik
"placeholder" saya keliru pada 4 kunci.

**Hasil investigasi (6 flag → hanya 2 yang benar-benar mati):**

| Kunci | Konsumen nyata | Keputusan |
|-------|----------------|-----------|
| `TEST_DATABASE_URL` | **tidak ada** | ✅ **DIHAPUS** |
| `MCP_API_KEY` | **tidak ada** | ✅ **DIHAPUS** |
| `TEST_SHARED_SECRET` | `core/mcp-unified/tests/test_circuit_breaker_cluster.py` | ⚠️ dipertahankan (fixture test) |
| `SELF_HEALING_EXTRA_SERVICES` | `core/monitoring/recovery.sh` (kosong = valid) | ⚠️ dipertahankan |
| `OH_LLM_API_KEY` | nilai = `ollama` → config lokal valid | ⚠️ dipertahankan (**false positive**) |
| `SIKERJA_PASSWORD_AMIR` | tidak ada, tapi kredensial nyata (len 11) | ⚠️ dipertahankan (bukan placeholder) |

Kunci di-comment-out (auditable), backup: `.backup-20260929_101432-prune` dan
`.backup-20260929_101453-prune`.

**Verifikasi:** `[H]` konflik none · `[P]` turun 6 → 5 (semuanya terdokumentasi) ·
`[T]` ok · `[L]` 5/5 PASS · **RESULT: HEALTHY**

## 13. TASK-154c — Commit tooling ke repo hub

Commit **`4abfc22`** — 9 file, 1198 insertions, branch `task-136-rotasi-purge-kredensial-ltm-publik`.

**Gate keamanan sebelum commit (wajib):**
- `config/env/.env.*` ter-ignore (`.gitignore:97 .env.*`) ✅
- `gitleaks protect --staged --redact` → **no leaks found** ✅
- pre-commit hook `Detect hardcoded secrets` → **Passed** ✅

File: `consolidate_env_v2.py`, `check_env_health_v2.py`, `dedupe_env_keys_v2.py`,
`prune_env_keys_v2.py`, `sync_systemd_env_v2.sh`, `living-archive.service`,
+ 3 script yang disesuaikan.

**Sengaja TIDAK di-commit** (menunggu keputusan terpisah): 12 script hasil migrasi,
edit unit systemd di repo, perubahan aturan Tier-2/Tier-3 (`.clinerules`,
`docs/00-meta/04-project-conventions.md`), status report TASK-154, dan 61 entri
lain di working tree yang tidak terkait.

## 14. TASK-154c — Skrip finalisasi (untuk Anda jalankan dengan sudo)

`scripts/finalize_env_migration_v2.sh` menjalankan 4 langkah berurutan dan
**berhenti pada kondisi tidak aman pertama**:

1. Pasang 7 unit yang sudah diperbaiki ke `/etc/systemd/system`
2. **Verifikasi tidak ada unit `/etc` yang masih menunjuk root `.env`** ← *guard*
3. Rename `/home/aseps/MCP/.env` → `.env.deprecated.20260929`
4. Verifikasi ulang kredensial tetap ter-load + tidak ada kunci hilang

**Guard terbukti bekerja:** dry-run mendeteksi 7 unit `/etc` masih menunjuk root
`.env` dan **membatalkan langkah 3** — karena rename sekarang akan membuat
ketujuh service gagal start (`EnvironmentFile=` tanpa prefix `-`).

```bash
bash scripts/finalize_env_migration_v2.sh                 # dry-run (sudah diuji)
sudo bash scripts/finalize_env_migration_v2.sh --apply    # eksekusi
# rollback bila perlu:
#   mv /home/aseps/MCP/.env.deprecated.20260929 /home/aseps/MCP/.env
```

## 🔴 Tambahan daftar rotasi: token di `.git/config`

Selama recon, saya menjalankan `git remote -v` — dan perintah itu **mencetak token
GitHub plaintext** yang tertanam di URL remote:

```
https://asepsafrudin:ghp_…REDACTED…@github.com/asepsafrudin/mcp-universal-agent-system.git
```

Seharusnya `git config --get remote.origin.url | sed` dengan redaksi. Ini
pelanggaran §6d **lagi** (kedua kalinya di sesi ini) dan token **masuk daftar rotasi**.

Token ini juga menjelaskan misteri push: URL remote punya token tertanam, sehingga
`git push` pertama berhasil; percobaan berikutnya gagal karena saya memaksa
`credential.helper` dengan placeholder hasil rotasi.

**Rekomendasi:** hapus token dari URL remote dan pakai credential helper:
```bash
git remote set-url origin https://github.com/asepsafrudin/mcp-universal-agent-system.git
git config --global credential.helper store   # lalu isi sekali saat push pertama
```

## Next Steps

- [ ] **(User, sudo)** `sudo bash scripts/sync_systemd_env_v2.sh --apply`
- [ ] **(User)** verifikasi `/etc` bersih, lalu rename root `.env` → `.env.deprecated.20260929`
- [ ] **(User) 🔴 ROTASI kredensial** yang bocor oleh agent: `CLOUDFLARE_API_KEY`,
      `CLOUDFLARE_TUNNEL_TOKEN`, `HUGGINGFACE_API_KEY_CLINE_AGENTIC`,
      `SB_YOLO_KEY`/`SB_YOLO_TOKEN`, `SB_YOLO_DB_PASSWORD` (lihat §6c)
- [ ] **(User)** putuskan: `TEST_DATABASE_URL` (5434→5433 atau hapus) & hapus `MCP_API_KEY`
- [ ] **(User)** putuskan nilai benar untuk `SRIKANDI_PASS` (konflik `.env.integrations` vs `.env.messaging`)
- [ ] **(User)** hapus/rotasi `GITHUB_TOKEN` yang tertinggal sebagai placeholder di `.env.workspace`
- [x] **(Done)** Perjelas `.clinerules` §6 + Tier 2 `04-project-conventions.md` (§9)
- [x] **(Done)** Buat `scripts/check_env_health_v2.py` (§10)
- [x] **(Done)** `SRIKANDI_PASS` → satu sumber `.env.integrations` (§11)
- [x] **(Done)** Hapus `GITHUB_TOKEN` + sesuaikan 2 tool yang mereferensikannya (§11)
- [x] **(Done)** Prune `TEST_DATABASE_URL` + `MCP_API_KEY`; 4 flag lain terbukti bukan placeholder (§12)
- [x] **(Done)** Commit tooling TASK-154 → `4abfc22` (gitleaks clean) (§13)
- [x] **(Done)** Skrip finalisasi `finalize_env_migration_v2.sh` siap + teruji dry-run (§14)
- [ ] **(User, sudo)** `sudo bash scripts/finalize_env_migration_v2.sh --apply`
- [ ] **(User)** Hapus token dari `.git/config` (pakai credential helper)
- [ ] **(User)** commit sisanya bila disetujui: 12 script migrasi, unit systemd, aturan Tier-2/3, status report
- [ ] **(User)** putuskan `SIKERJA_PASSWORD_AMIR` (kredensial nyata tanpa konsumen kode)
- [ ] **(User)** tambahkan aturan: dilarang `cat`/`sed`/`git remote -v` tanpa redaksi pada file konfigurasi
- [ ] **(Terakhir, sesuai permintaan)** 🔴 ROTASI kredensial bocor: Cloudflare, HuggingFace,
      Supabase (§6c) + token GitHub di `.git/config` (§14)
- [ ] Supervisor Agent: sinkronkan `tasks_manifest.json`