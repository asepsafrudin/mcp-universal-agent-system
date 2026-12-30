---
name: hybrid-browser-crawler
description: SOP operasional web scraping eksplisit (baca_halaman_web), taksonomi diagnosa Cloudflare (cf-mitigated), Hybrid Browser-Assisted Bridge (rust-crawler :8110 + Redis Lua + Ekstensi MV3), verifikasi UI (ui-verifier), dan audit terisolasi HITL.
---

# Hybrid Browser-Assisted Crawler & UI Verifier Skill

Gunakan skill ini saat mengoperasikan, mengaudit, atau mengembangkan alur scraping web publik, fallback sumber hukum, ingesti PDF *in-origin* via ekstensi Chrome, atau verifikasi UI LibreChat.

## 1. Komponen & Lokasi Kanonik
- **Tool MCP Eksplisit:** `baca_halaman_web` di [services/satria-mcp](file:///home/aseps/MCP/services/satria-mcp/README.md) (`:8107/sse`), terpasang pada Agent Marketplace (`librechat_app.agents`).
- **Backend Crawler & Browser Bridge:** [services/rust-crawler](file:///home/aseps/MCP/services/rust-crawler/Cargo.toml) (`:8110`)
  - [taxonomy.rs](file:///home/aseps/MCP/services/rust-crawler/src/taxonomy.rs): klasifikasi `env:*`, `resp:*`, `block:*`, `data:*`, `alt:*` (`alt:bpk` → `peraturan.bpk.go.id`, `alt:jdih-pusat` → `jdihn.go.id`), plus `REJECTED_STRATEGIES_NOTE`.
  - [state_machine.rs](file:///home/aseps/MCP/services/rust-crawler/src/state_machine.rs): `JobState` & `next_state(..., require_authoritative_region)`.
  - [browser_bridge.rs](file:///home/aseps/MCP/services/rust-crawler/src/browser_bridge.rs): `/v1/browser-bridge/lease`, `/ingest`, `/fail`, Lua scripts (`LEASE_LUA`, `ACK_INGEST_LUA`, `RECLAIM_LUA`), dan *sweeper* `XAUTOCLAIM` 30 detik.
- **Ekstensi Chrome Manifest V3:** [services/jdih-browser-bridge](file:///home/aseps/MCP/services/jdih-browser-bridge/README.md) (`manifest.json` v1.1.0, `sw.js`, `content.js`).
- **Verifier UI Headless:** [services/ui-verifier](file:///home/aseps/MCP/services/ui-verifier/README.md) (`chromiumoxide 0.9`, skenario JSON, `--read-only`, `--login-password-env`).
- **Dokumen Arsitektur & SOP:**
  - [29-hybrid-browser-assisted-crawler-state-machine.md](file:///home/aseps/MCP/docs/02-architecture/29-hybrid-browser-assisted-crawler-state-machine.md)
  - [15-audit-terisolasi-tunnel-hitl.md](file:///home/aseps/MCP/docs/04-operations/15-audit-terisolasi-tunnel-hitl.md)

## 2. Aturan Hardening Wajib
1. **Dilarang Bypass CAPTCHA / Solver Otomatis:** ketika situs mengembalikan `cf-mitigated: challenge` (`resp:403-challenge` / `resp:200-challenge`), hentikan parsing otomatis; gunakan fallback `alt:bpk` / `alt:jdih-pusat` atau antrekan ke profil Chrome terpisah milik operator (`QUEUED_BROWSER`).
2. **Jangan Ekspor `cf_clearance`:** unduhan PDF harus terjadi di profil browser yang sama (`sw.js` + `declarativeNetRequest` `sessionRules`).
3. **Gate Ingesti Biner:** `/v1/browser-bridge/ingest` wajib menolak non-`%PDF-` (`422`), memverifikasi ulang `SHA-256`, menulis atomik (`*.tmp` → `rename`) ke `/home/aseps/MCP/storage/documents/browser_assisted/`, dan menjalankan `ACK_INGEST_LUA` sebelum `COMPLETED`.
4. **Higiene Secret & RBAC:** `BROWSER_BRIDGE_TOKEN` & `REDIS_URL` dimuat lewat `EnvironmentFile=` / `config/env/`; `bridgeToken` disimpan di `chrome.storage.local`. Dilarang menonaktifkan RBAC saat audit UI.

## 3. Harness Verifikasi
Jalankan harness deterministik sebelum menyatakan perubahan siap:
```bash
/home/aseps/MCP/.venv/bin/python scripts/ops/verify_crawler_bridge_harness.py --with-tests
```
