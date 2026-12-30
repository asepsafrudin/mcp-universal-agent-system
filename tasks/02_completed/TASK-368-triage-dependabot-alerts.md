# TASK-368: Triage dan Remediasi 47 Alert Dependabot (russh/jsonwebtoken)

**Dibuat:** 2026-12-30
**Status:** COMPLETED (2026-12-30 — merge `07242f70` di `main`, alert open 47 → 0)
**Priority:** HIGH
**Assignee:** Agent / aseps

---

## Deskripsi

Menindaklanjuti 47 alert Dependabot `open` (13 high / 26 medium / 8 low) di
`asepsafrudin/mcp-universal-agent-system` branch `main` yang terdeduplikasi menjadi
25 kejadian unik (GHSA + paket) pada `russh`, `russh-cryptovec`, `rsa`, `pageant`,
dan `jsonwebtoken`. Tujuan: triase eksposur nyata, rencanakan upgrade minimal, lalu
eksekusi upgrade yang menyelesaikan seluruh alert yang relevan tanpa regresi bridge
MikroTik.

Laporan triase lengkap: `storage/reports/dependabot-triage-2026-12-30.md`
Raw alert API: `storage/reports/dependabot-alerts-open-2026-12-30.json`

### Keputusan Gate 0 (owner, 2026-12-30)
- D1: perbaiki seluruh alert (bukan hanya eksposur) — **disetujui**.
- D2: bump major/breaking `russh`/`jsonwebtoken` — **disetujui**.
- D3: tanpa dismiss otomatis; semua diselesaikan upgrade — **disetujui**.
- D4: tambahkan `.github/dependabot.yml` (cargo `/` + `/services/mcp-rust-hub`, mingguan, groups) — **disetujui**.
- D5: alert ditutup otomatis setelah lockfile baru masuk `main` — **disetujui**.

## Acceptance Criteria

- [x] (Wajib) Tabel 25 GHSA unik lengkap dengan versi terkunci, range rentan, minimum patched, manifest, bukti API, dan analisis eksposur (A/B/C) di `storage/reports/dependabot-triage-2026-12-30.md`.
- [x] (Wajib) Upgrade ter-target: `russh 0.54.5 → 0.67.1`, `jsonwebtoken 9.3.1 → 12.0.0` (min patched 10.3.0; 12.0.0 dipilih agar `rust_crypto` memakai `rsa ^0.10` dan menghapus `rsa 0.9.10`).
- [x] (Wajib) Transitive alert ikut naik: `russh-cryptovec 0.52.0 → 0.66.2`, `pageant 0.1.0 → 0.2.5`, `rsa 0.9.10 → 0.10.0`.
- [x] (Wajib) Gate Rust hijau: `cargo fmt --check`, `cargo build -p mcp-rust-hub --release`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib` (44 passed).
- [x] (Wajib) Gate Python hijau: `test_rust_bridge_parity.py` + `test_rust_fs_parity.py` (8 passed); `test_contract_stdio_matrix.py -k bridge` (1 passed).
- [x] (Wajib) `.github/dependabot.yml` ditambahkan untuk ecosystem cargo `/` dan `/services/mcp-rust-hub`.
- [x] Verifikasi alert `open` via `gh api` setelah lockfile baru ter-merge ke `main` — hasil: **open 0** (critical 0 / high 0 / medium 0 / low 0), commit `07242f70`.

## Subtasks

- [x] 368-A: Tarik live alert, simpan raw JSON, dedup 47 → 25 GHSA+paket.
- [x] 368-B: Verifikasi minimum patched version via Dependabot/GHSA API + crates.io; tentukan target konvergensi.
- [x] 368-C: Analisis eksposur nyata `mikrotik.rs` (SSH client), `vision.rs` (JWT encode), `pageant` (Windows-only), `rsa` (transitive).
- [x] 368-D: Eksekusi upgrade `Cargo.toml`/`Cargo.lock` + adaptasi `Handler::check_server_key` (`PublicKeyOrCertificate`).
- [x] 368-E: Jalankan seluruh gate Rust + Python dan simpan laporan triase.
- [x] 368-F: Commit/push dan verifikasi ulang alert Dependabot via API (open 47 → 0).

## Dependensi

- Depends on: TASK-351 (remediasi Dependabot 90 → 0 sebelumnya)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Fitur cipher/kex russh 0.67.1 di-feature-gate sehingga negosiasi MikroTik berubah | Aktifkan setara perilaku 0.54: `cipher-aes-cbc/ctr/gcm`, `kex-dh/ecdh`, `key-ecdsa`, `hash-sha1`, tetap memakai `ring` (tanpa `aws-lc-rs`). |
| `jsonwebtoken 10.3.0` menarik `rsa 0.9.10` yang tetap rentan | Pakai `jsonwebtoken 12.0.0` + `features = ["rust_crypto"]` yang memakai `rsa ^0.10`; verifikasi `rsa 0.9.10` hilang dari `Cargo.lock`. |
| Regresi bridge MikroTik | Gate parity `test_rust_bridge_parity.py` dan `test_contract_stdio_matrix.py -k bridge` dijalankan dan hijau. |
| Perubahan tak dapat di-rollback | Perubahan terisolasi pada `Cargo.toml`, `Cargo.lock`, `mikrotik.rs`, `.github/dependabot.yml`; dapat di-revert satu commit. |

## Catatan

- Adaptasi API russh 0.67.1: `check_server_key` menerima `&russh::keys::PublicKeyOrCertificate`;
  kode memanggil `.public_key()` lalu `check_known_hosts_path`.
- `russh 0.67.1` MSRV 1.89; toolchain lokal `rustc 1.100.1` memenuhi.
- Alert tetap `open` sampai lockfile baru masuk branch default `main`; pengukuran ulang
  via `gh api .../dependabot/alerts?state=open` wajib setelah merge.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | Agent | Task dibuat setelah triase 47 alert (25 unik); laporan `storage/reports/dependabot-triage-2026-12-30.md`. |
| 2026-12-30 | BACKLOG (eksekusi lokal selesai) | Agent | Gate 0 dijawab owner. Upgrade `russh 0.54.5 → 0.67.1`, `jsonwebtoken 9.3.1 → 12.0.0`; `rsa 0.9.10` hilang (sisa `rsa 0.10.0`), `russh-cryptovec 0.66.2`, `pageant 0.2.5`; `.github/dependabot.yml` ditambahkan. Gate Rust/Python seluruhnya hijau. Menunggu persetujuan commit/push untuk verifikasi alert via API. |
