# Prompt Sesi Baru — Triage 47 Alert Dependabot (13 high / 26 moderate / 8 low)

> Berkas ini berisi prompt siap-paste untuk sesi baru. Tempel **hanya blok terfence di bawah** sebagai pesan pertama.
>
> **SUPERSEDED (2026-12-30):** 47 alert telah diselesaikan lewat [TASK-368](../tasks/02_completed/TASK-368-triage-dependabot-alerts.md) — upgrade `russh 0.54.5 → 0.67.1`, `jsonwebtoken 9.3.1 → 12.0.0`, `russh-cryptovec 0.66.2`, `pageant 0.2.5`, `rsa 0.10.0`; `.github/dependabot.yml` ditambahkan; verifikasi API: **alert open 0** (commit `07242f70`, merge `e2210f1e`). Prompt ini disimpan sebagai arsip histori dan **jangan dipakai ulang**.

```text
BACA DULU (urut):
1. Cargo.toml (workspace members)
2. services/mcp-rust-hub/Cargo.toml (russh 0.54, jsonwebtoken 9, fitur russh: ring/flate2/rsa)
3. Cargo.lock (versi terkunci: russh 0.54.5, russh-cryptovec 0.52.0, jsonwebtoken 9.3.1, rsa 0.9.10, pageant 0.1.0)
4. .github/workflows/ci.yml (gate yang tersedia; TIDAK ada .github/dependabot.yml di repo)
5. docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md (konteks terakhir, bila relevan)
6. tasks/tasks_manifest.json + tasks/04_backlog/ (konvensi task; nomor task berikutnya yang tersedia saat sesi)

KONTEKS TERVERIFIKASI (ditarik via gh api pada 2026-12-30, state=open):
- Repo: asepsafrudin/mcp-universal-agent-system, branch main, PRIVATE. `gh` CLI sudah login (akun asepsafrudin, scope repo/workflow).
- Total alert terbuka: 47 -> high 13, medium 26, low 8.
- Duplikasi manifest: 25 alert di manifest `Cargo.lock` + 22 di `services/mcp-rust-hub/Cargo.toml` = 47; setelah dedup GHSA+package -> 25 kejadian unik.
- Sebaran paket: russh 42, jsonwebtoken 2, rsa 1, pageant 1, russh-cryptovec 1.
- 6 GHSA high (semuanya russh; masing-masing muncul 2x di dua manifest):
  GHSA-vp5q-ff62-jwqv, GHSA-47hw-gvq5-r2gm, GHSA-4r3c-5hpg-58qr, GHSA-wwx6-x28x-8259, GHSA-g9f8-wqj9-fjw5, GHSA-f5v4-2wr6-hqmg.
- GHSA high tambahan pada paket `russh-cryptovec`: GHSA-g9f8-wqj9-fjw5 (1 alert).
- Ghsa lain: lihat respons API; 1 medium jsonwebtoken (GHSA-h395-gr6q-cpjc), 1 medium rsa (GHSA-c38w-74pg-36hr), 1 medium pageant (GHSA-g4mp-vgx3-xrvm).
- Penggunaan aktual: russh dipakai langsung oleh `services/mcp-rust-hub` (modul bridge MikroTik SSH); rsa adalah transitive dari russh (internal-russh-forked-ssh-key); pageant hanya dependency target Windows (tidak muncul di `cargo tree` target Linux/WSL); jsonwebtoken dipakai `services/mcp-rust-hub/src/modules/bridge/vision.rs` (encode RS256).
- `cargo-audit` tidak terpasang di mesin; `Cargo.lock` workspace ada di root.

TUGAS:
1. Tarik ulang alert live (read-only) dan cocokkan angka: `gh api "repos/asepsafrudin/mcp-universal-agent-system/dependabot/alerts?state=open&per_page=100" --paginate`. Simpan JSON mentah ke `storage/reports/` (gitignored). Bila angka berbeda dari 47/13/26/8, catat perbedaannya di laporan.
2. Deduplikasi: buat tabel 25 kejadian unik (GHSA, paket, severity, manifest, versi terkunci saat ini). Ambil **minimum patched version** tiap advisory (via `gh api /advisories/<GHSA-ID>` atau OSV) dan tentukan apakah satu upgrade paket menyelesaikan banyak advisory sekaligus (mis. target versi russh terbaru yang memperbaiki semua/russh high).
3. Analisis eksposur nyata (jangan hanya severity): cek siapa yang memanggil `russh` di `services/mcp-rust-hub/src/modules/bridge/mikrotik.rs` (server-side SSH client? fitur mana yang aktif: ring/flate2/rsa), apakah layanan hanya bind 127.0.0.1 / dipakai lokal, apakah `pageant` relevan di Linux/WSL, apakah `jsonwebtoken` hanya meng-encode (bukan decode/verify) JWT Vision. Kelompokkan alert: (A) benar-benar terdampak, (B) tidak relevan/feature-gated, (C) transitive yang ikut naik.
4. Susun rencana upgrade minimal: perubahan `Cargo.toml`/`Cargo.lock` (mis. `cargo update -p russh --precise <versi>` / bump di `services/mcp-rust-hub/Cargo.toml`), dampak semver/breaking API (russh 0.54 -> versi patched), cek `cargo build -p mcp-rust-hub --release`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, dan parity test Python `servers/tests/test_rust_*.py` + `servers/tests/test_contract_stdio_matrix.py -k bridge` (bridge mikrotik tidak boleh regresi).
5. GATE 0 — keputusan owner (jangan ubah Cargo.toml/Cargo.lock/alert sebelum dijawab):
   - D1: Apakah perbaiki semua 13 high sekarang (termasuk yang mungkin non-eksploitatif) atau hanya yang eksposur nyatanya relevan? Rekomendasi: upgrade `russh` ke versi patched terbaru dulu karena menyelesaikan mayoritas alert sekaligus; verifikasi build + parity bridge.
   - D2: Bolehkah bump major/breaking pada russh/jsonwebtoken bila diperlukan, atau batasi ke patch/minor semver?
   - D3: Kebijakan dismiss: alert mana yang layak di-dismiss dengan alasan (mis. `pageant` Windows-only, fitur server russh yang tidak dipakai) — dismiss hanya atas persetujuan owner, jangan otomatis.
   - D4: Apakah perlu menambahkan `.github/dependabot.yml` (ecosystem `cargo` untuk `/` dan `/services/mcp-rust-hub`, schedule mingguan, groups) + dependabot secret/limit? Rekomendasi: ya, agar alert berikutnya di-PR otomatis (bukan hanya notifikasi).
   - D5: Apakah alert yang selesai diperbaiki cukup ditutup otomatis oleh GitHub setelah lockfile baru ter-push, atau perlu dismiss manual (dengan catatan)?
6. Setelah Gate 0 dijawab: tulis laporan triage `storage/reports/dependabot-triage-<tanggal>.md` (tabel 25 GHSA unik: severity, paket, manifest, versi sekarang, patched version, eksposur, rekomendasi, kandidat dismiss), lalu buat task backlog `tasks/04_backlog/TASK-<berikutnya>-triage-dependabot-alerts.md` mengikuti template `tasks/template.md` dan sinkronkan `tasks_manifest.json` via `scripts/maintenance/sync_tasks_manifest.py`. Eksekusi upgrade sebagai perubahan terpisah yang dapat di-rollback, jalankan gate uji, lalu laporkan output `gh api` ulang (jumlah alert sebelum vs sesudah).

BATASAN / GUARDRAIL:
- Fase 1–5 (sampai Gate 0 dijawab) STRICTLY READ-ONLY terhadap kode: jangan edit `Cargo.toml`, `Cargo.lock`, jangan `cargo update`, jangan dismiss/close alert, jangan push.
- Jangan menebak versi patched: buktikan dengan GHSA/OSV API atau output `cargo`/advisory; sertakan GHSA ID + evidence di laporan.
- Jangan `cargo update` massal; targetkan paket alert saja. Jangan mengubah dependency non-alert.
- Jangan pernah `--no-verify`, force-push, atau commit tanpa persetujuan owner. Jangan menyentuh file `.env`/kredensial.
- Jangan menyatakan alert selesai hanya karena PR dibuat; verifikasi alert state via API setelah lockfile baru ada di default branch.
- Hormati konvensi repo: no sudo, centralized venv `/home/aseps/MCP/.venv`, tidak menaruh file residu di root (laporan mentah di `storage/reports/`).

PERINTAH TERSEDIA:
- Tarik alert: `gh api "repos/asepsafrudin/mcp-universal-agent-system/dependabot/alerts?state=open&per_page=100" --paginate`
- Detail advisory: `gh api /advisories/<GHSA-ID>`
- Pohon dependency: `cargo tree -p mcp-rust-hub -i russh`, `cargo tree -p mcp-rust-hub --target all -i pageant`
- Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release`
- Gate Python: `.venv/bin/python -m pytest servers/tests/test_rust_bridge_parity.py servers/tests/test_rust_fs_parity.py -q`
- Sinkron task: `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`

DELIVERABLE:
(a) Laporan triage `storage/reports/dependabot-triage-<tanggal>.md` berisi 47 alert -> 25 GHSA unik, versi terkunci vs minimum patched, analisis eksposur, rekomendasi per kelompok, dan kandidat dismiss;
(b) Ringkasan Gate 0 D1–D5 dengan rekomendasi agent + jawaban owner;
(c) Setelah disetujui: diff upgrade minimal + hasil gate Rust/Python + status alert terbaru via `gh api`;
(d) Task backlog (dan status report bila dikerjakan) sesuai konvensi repo.

DEFINISI SELESAI:
- Semua klaim alert/versi patched punya bukti (GHSA ID/API output).
- Laporan triage ada dan terbaca; Gate 0 terjawab sebelum mutasi.
- Bila upgrade dieksekusi: `cargo build/clippy/fmt/test` hijau, parity test bridge & fs hijau, push disetujui owner, dan hitungan alert open via API dilaporkan ulang (target: high = 0 untuk paket yang relevan, atau sisa alert terdokumentasi dengan alasan dismiss).

MULAI DENGAN:
Jalankan langkah 1 (tarik alert live + simpan JSON ke `storage/reports/`), lalu tampilkan ringkasan dedup 25 GHSA unik dan daftar 6 GHSA high russh — JANGAN ubah `Cargo.toml`/`Cargo.lock` atau dismiss alert sebelum jawaban Gate 0 D1–D5 dari owner.
```
