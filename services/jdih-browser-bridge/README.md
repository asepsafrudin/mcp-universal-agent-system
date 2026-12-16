# `services/jdih-browser-bridge` (Manifest V3 v1.1.0)

Ekstensi Chrome terisolasi untuk mengambil metadata dan PDF *in-origin* dari `https://jdih.jabarprov.go.id/*` dan mengirimkannya ke endpoint lokal `http://127.0.0.1:8110/v1/browser-bridge/*` pada `services/rust-crawler`.

## Pemasangan di Profil Chrome Terpisah
1. Buka Chrome dengan profil terpisah (`--user-data-dir=...`), aktifkan **Developer mode** di `chrome://extensions/`.
2. Klik **Load unpacked** dan pilih direktori `/home/aseps/MCP/services/jdih-browser-bridge`.
3. Buka **Inspect views: service worker** (`sw.js`) dan setel token lokal (harus sama dengan `BROWSER_BRIDGE_TOKEN` / `RUST_CRAWLER_INTERNAL_TOKEN` di `config/env/`):
   ```javascript
   await chrome.storage.local.set({ bridgeToken: "<ISI_TOKEN_DARI_ENV>" });
   ```
4. Pastikan layanan `rust-crawler` (`:8110`) dijalankan dengan `REDIS_URL` aktif agar endpoint `/v1/browser-bridge/*` dan *sweeper* `XAUTOCLAIM` aktif.
