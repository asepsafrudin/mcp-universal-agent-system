# TASK-284 Status — Failure Mode Alur Izin Eksekusi Shell

**Task:** [TASK-284](../02_completed/TASK-284-failure-mode-alur-izin-eksekusi-shell.md)
**Last Updated:** 2026-10-26
**Updated By:** Command Code Agent

---

## Current Status: DONE (diagnosis + mitigasi + deny rule; verifikasi pasca-restart tertunda)

Penyebab berhasil diisolasi dan direproduksi deterministik. Mitigasi yang tidak
melemahkan guardrail sudah diterapkan (guard + panduan sesi). Perubahan aturan
`permissions.deny` **belum** diterapkan karena termasuk restrukturisasi izin
(ranah keputusan pemilik repo & TASK-190).

## 1. Reproduksi Minimal

| Perintah | Hasil | Kesimpulan |
|----------|-------|------------|
| `/home/aseps/MCP/.venv/bin/python -c "print('x')"` | **dijalankan** | bentuk parseable → allow |
| `/home/aseps/MCP/.venv/bin/python - <<'PY' … PY` | **"Permission denied by the user."** (instan, tanpa prompt) | bentuk opaque → jatuh ke ASK lalu deny |

Dialek heredoc apa pun konsisten gagal; tidak bergantung isi perintah. Uji ulang
2026-10-26 pada sesi ini menghasilkan gejala yang sama dua kali.

Tambahan yang teramati: ketika satu tool ditolak, tool lain dalam *batch* yang
sama dilewati (`Skipped — another tool call in this batch was denied`). Inilah
yang membuat sesi terasa "stuck" meski server MCP dan koneksi sehat.

## 2. Lapisan Penyebab (terverifikasi dari kode harness)

Bukan `run_shell` MCP (defect Fase 1) dan bukan timeout. Rantainya:

1. **Matcher izin — akar masalah.** Parser shell tidak dapat mengurai heredoc,
   sehingga perintah dianggap *opaque*. Sesuai aturan produk, allow-list bersifat
   **konservatif**: "an unparseable command never auto-allows — it prompts"
   (`reference/permissions.md`, *Known limits*). Maka perintah jatuh ke rung
   terakhir → **ASK**.
2. **Approval UI/harness — pesan menyesatkan.** `askClient()` meminta
   `session/request_permission` ke klien **tanpa timeout**; respons `cancelled`
   atau `error` dipetakan bersama reject biasa menjadi `deny`. Pemetaan ACP
   `tool_denied` menulis teks **hardcoded** `"Permission denied by the user."`
   tanpa alasan (`extension.js`: `tool_denied: nF(...,"Permission denied by the user.")`).
   Jadi tidak ada bedanya antara "user menolak", "prompt tidak terender", dan
   "klien membatalkan" — semuanya tampil identik.
3. **Urutan pipeline — kenapa hook tidak menolong.** `checkPermissions()` berjalan
   **sebelum** `executeOne()`; hanya tool berstatus `allow` yang masuk
   `executeOne`, tempat `mods.beforeToolCall` (PreToolUse hook) dieksekusi sebelum
   `execGuarded()`. Konsekuensi: **PreToolUse hook tidak bisa mendahului ASK**.
   Hook hanya berjalan untuk perintah yang sudah lolos gerbang izin.

Kesimpulan: lapisan penyebab = **matcher izin (opaque heredoc) + approval harness
yang memetakan cancel/error ke deny tanpa alasan**. Bukan timeout harness, bukan
MCP.

## 3. Mitigasi yang Diterapkan (tanpa melemahkan guardrail)

- `.commandcode/hooks/guard_shell.py` — menolak heredoc/here-string ke interpreter
  (`python*`, `bash`, `sh`) dengan **alasan actionable** + arahan bentuk aman.
  Pencocokan hanya pada operator di luar kutip (mencegah false positive pada
  `python -c "print(1 << 2)"`), dan **tidak** menyentuh heredoc `git commit -F`
  (bukan interpreter). Bersifat *defense-in-depth* setelah gerbang izin; **bukan**
  pencegah ASK-deny.
- `.commandcode/hooks/session_start.py` — menyuntik aturan ke konteks awal sesi:
  jangan pakai heredoc ke interpreter; pakai `python -c` atau berkas skrip.
  Ini mencegah gejala berulang sejak awal sesi.
- `scripts/test_hooks.sh` — 5 kasus baru (heredoc deny, here-string deny,
  `python -c` allow, bit-shift dalam kutip tidak salah tuduh, heredoc git tidak
  disentuh). Total **17 lulus / 0 gagal**; `ruff check` bersih.
- `.commandcode/settings.json → permissions.deny` — **6 deny rule** heredoc-interpreter
  (lihat butir 5). Ini satu-satunya lapisan yang berjalan **sebelum** ASK.

## 4. Pola Perintah Aman (agar tidak berulang)

| Kebutuhan | Pola aman | Hindari |
|-----------|-----------|---------|
| Skrip satu-baris | `python -c "…"` | `python - <<'PY'` |
| Skrip multi-baris | tulis ke berkas (`write_file` ke scratchpad/`storage/`) lalu `python3 <path>` | heredoc ke interpreter |
| Skrip permanen | taruh di `scripts/` (penamaan versi bila menimpa, Rule #4) | `bash -c` berisi heredoc |
| Commit message | `git commit -F <file>` / `-m` | (heredoc commit tidak terkena guard; tetap aman) |
| Perintah gabungan | setiap subperintah harus match allow-rule sendiri | asumsi satu `Shell(git:*)` menutup semua |

Catatan: perintah read-only (`ls`, `cat`, `grep`, `git status`) bebas prompt;
perintah gabungan hanya auto-allow bila **semua** subperintah match dan tidak ada
redirection.

## 5. Deny Rule Gerbang Izin — DITERAPKAN 2026-10-26

Diputuskan oleh pemilik repo (opsi B). Ditambahkan ke
`.commandcode/settings.json → permissions.deny`:

```json
"Shell(*python* - <<*)",
"Shell(*python* -<<*)",
"Shell(*python*<<<*)",
"Shell(*sh* - <<*)",
"Shell(*sh* -<<*)",
"Shell(*sh*<<<*)"
```

Rasional bentuk: `*` awal menutup `python`, `python3`, `.venv/bin/python`, dan
path absolut; `*sh*` menutup `bash`/`sh`/`zsh`; varian ` - <<`, ` -<<`, dan `<<<`
menutup heredoc dan here-string. Pola sengaja **tidak** memakai `*python*<<*`
polos agar `python -c "print(1 << 2)"` tidak ikut tertolak.

Bukti penerapan: `allow=2281` (tidak berubah), `ask=2`, `deny` **6 → 12**, JSON
valid; diff terhadap backup hanya 6 baris aturan. Backup:
`config/backups/commandcode-settings-task284-20261026-153745.json`.

**Efek berlaku setelah restart sesi** (settings dibaca saat startup). Deny rule
dievaluasi di `checkPermissions` dan `denyMessage`-nya dikirim ke model sebagai
hasil tool (`deniedOutcome`), jadi agen menerima alasan eksplisit walau UI ACP
tetap menampilkan teks generik.

**Konsekuensi yang disadari:** `deny` menang atas `allow`, sehingga heredoc
interpreter literal yang dulu di-approve juga terblokir. Itu memang tujuannya
(standardisasi ke `python -c` / berkas skrip).

**Rollback:** hapus 6 entri tersebut dari `permissions.deny`, atau pulihkan
backup di atas.

### Matriks verifikasi (jalankan setelah restart sesi)

| Perintah | Hasil yang diharapkan |
|----------|-----------------------|
| `python3 - <<'PY' … PY` | **deny** oleh policy (`*python* - <<*`), dengan alasan |
| `/home/aseps/MCP/.venv/bin/python - <<'PY' … PY` | **deny** (path absolut tertutup `*` awal) |
| `bash <<< "echo hi"` | **deny** (`*sh*<<<*`) |
| `python3 -c "print(1 << 2)"` | **jalan** (tidak tertolak) |
| `git commit -F - <<EOF … EOF` | **jalan** (bukan interpreter) |
| `cd /tmp && python3 - <<'PY' … PY` | **deny** (subperintah dievaluasi terpisah) |

## 6. Kaitan TASK-190 (inventarisasi allow-list)

Terukur 2026-10-26 pada `.commandcode/settings.json`:
`defaultMode=default`, `allow=2281`, `ask=2`, `deny=6`. Jumlah `allow` naik dari
**218** (TASK-190, 2026-10-14) menjadi **2.281** — pertumbuhan ini konsisten
dengan perilaku produk: persetujuan "don't ask again" untuk basis yang menjalankan
kode arbitrer (`python`, `bash`, `curl`) menyimpan **perintah persis**, bukan
prefix. Setiap heredoc baru = entri literal baru = tetap tidak cocok untuk heredoc
berikutnya. Ini memperkuat temuan auditability TASK-190, bukan menyelesaikannya.

## 7. Verifikasi

| Aspek | Status | Bukti |
|-------|--------|-------|
| Code | ✅ | `guard_shell.py` (+predikat opaque), `session_start.py` (+panduan) |
| Tests | ✅ | `bash scripts/test_hooks.sh` → 17 lulus, 0 gagal |
| Lint | ✅ | `ruff check .commandcode/hooks/…` → All checks passed |
| Settings | ✅ | JSON valid; `allow=2281`/`ask=2`/`deny=12`; diff vs backup = 6 deny rule |
| Efek runtime deny rule | ⏳ | Menunggu restart sesi; jalankan matriks di butir 5 |
| Manifest | ✅ | task dipindah ke `02_completed/`; `tasks_manifest.json` disinkronkan; `pytest tests/test_tasks_manifest.py` lulus |
| Docs | ✅ | laporan ini + gotcha di `docs/02-architecture/20-agentic-enforcement-hardening.md` |

## 8. Acceptance Criteria

- [x] Reproduksi minimal: satu perintah yang konsisten memicu gejala.
- [x] Lapisan penyebab: matcher izin (opaque) + approval harness (cancel→deny tanpa alasan); hook tidak dapat mendahului ASK.
- [x] Kegagalan eksplisit: guard memberi alasan actionable + panduan SessionStart, dan 6 deny rule di gerbang izin (berlaku setelah restart; matriks verifikasi di butir 5).
- [x] Pola perintah aman didokumentasikan (butir 4).
- [x] Tautan inventarisasi TASK-190 (butir 6).
