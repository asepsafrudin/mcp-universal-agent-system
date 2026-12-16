---
name: rust-engineering
description: Standar rekayasa, keamanan jaringan (SSRF), dan quality gate untuk kode Rust di Cargo workspace MCP Unified Hub.
---

# Rust Engineering Standards — MCP Unified Hub

Gunakan skill ini setiap kali membuat, mengubah, atau menguji kode Rust di repositori `/home/aseps/MCP`.

## 1. Toolchain & Gate Wajib
- Toolchain dikelola oleh `rust-toolchain.toml` (channel `stable`, komponen `rustfmt`, `clippy`, `rust-analyzer`).
- Di shell non-interaktif, pastikan binary Cargo diakses lewat `PATH="$HOME/.cargo/bin:$PATH"` atau langsung melalui target `Makefile`:
  - `make rust-lint` (`cargo fmt --check && cargo clippy --all-targets -- -D warnings`)
  - `make rust-test` (`cargo test --workspace`)
- **Dilarang** menyatakan pekerjaan selesai sebelum `make rust-lint` dan `make rust-test` lulus tanpa peringatan (*zero warnings*).

## 2. Kualitas Kode & Error Handling (`O3`, `K1–K4`)
- **Dilarang `.unwrap()` dan `.expect()`** di kode produksi (hanya diizinkan di dalam `#[cfg(test)]`). Gunakan propagasi `Result` dengan `thiserror` atau `anyhow`.
- Gunakan skema `serde` terketik dan error enum stabil (`code`, `error`, `retryable: bool`).
- **Larangan kebocoran detail internal (`K4`):** Pesan error HTTP ke klien tidak boleh membocorkan IP internal hasil DNS resolve, path lokal, atau stack trace. Detail teknis hanya ditulis ke log internal.

## 3. Arsitektur Layanan & Observability (`O1–O2`, `L1–L2`)
- Layanan Rust di ekosistem MCP berjalan sebagai **HTTP sidecar microservice** (`axum` + `tokio`), bukan `PyO3`, kecuali ada keputusan arsitektur eksplisit.
- Setiap service HTTP wajib:
  - Menyediakan `GET /health` (liveness) dan `GET /ready` (readiness).
  - Menggunakan *structured JSON logging* (`tracing` + `tracing-subscriber`) dengan `request_id` (`X-Request-Id`) dan *graceful shutdown* (`tokio::signal`).
  - **Higiene log (`L2`):** Dilarang mencatat isi halaman, *query string* URL (sering berisi token), atau kredensial ke log; cukup catat `host`/domain, status, ukuran, dan durasi.
  - Memuat konfigurasi/secret dari environment (`config/env/`), tanpa hardcode kredensial.
  - Didaftarkan di `config/port-registry.json` sebelum berjalan persisten pada port tetap.
  - Menyimpan data/cache keluaran di `storage/` (*Code is Code, Data is Storage*).

## 4. Keamanan Jaringan, Resource & Konten (`U1–U5`, `N1–N6`, `R1–R8`, `E1–E3`, `I1`)
- **Validasi URL (`U1–U5`):** Parse via crate `url`; hanya `http`/`https`; tolak `user:pass@host`; allowlist port (`80`, `443`); batasi panjang URL (≤ 2048 byte) dan tolak karakter kontrol / `%0d` / `%0a`.
- **SSRF Guard (`N1–N6`):** Resolusi DNS + validasi IP (`is_disallowed_ip`) + pinning (`resolve_to_addrs`), matikan redirect otomatis, dan validasi ulang setiap hop redirect (maks. 5).
- **Batas Resource (`R1–R8`):** Terapkan timeout eksplisit, *streaming body cutoff*, batas konkurensi (`tokio::sync::Semaphore`), dan truncation aman di batas karakter UTF-8.
- **Anti-Injeksi Konten (`E2–E3`, `I1`):** Buang tag non-konten (`script`, `style`, `noscript`, `svg`, `nav`, `footer`), elemen tersembunyi (`hidden`, `aria-hidden="true"`, `display:none`/`visibility:hidden`), dan karakter *zero-width*/bidi Unicode. Sertakan penanda eksplisit `trust: "untrusted_external"` pada respons.
