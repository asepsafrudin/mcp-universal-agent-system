# `workspace/satria-billing` — Layanan Checkout & Webhook Midtrans (`:8108`)

Layanan mikro terisolasi untuk pembelian paket kredit Ritel LibreChat (`1.000.000 tokenCredits = $1.00 USD`) dan aktivasi kuota tier `satria-mcp`.

## Fitur Utama (Sub-fase 2A)
- **Katalog Dinamis**: menggabungkan 3 paket harga Ritel (`hemat`, `analis`, `prosumer`) dengan daftar fitur aktif dari `satria-mcp` (`GET :8107/catalog`).
- **Midtrans Snap / QRIS**: mendukung API Midtrans Sandbox/Production via `httpx.AsyncClient` serta mode **Simulator Webhook bertanda tangan SHA-512** untuk pengujian lokal tanpa key Sandbox.
- **Idempotency & Audit**: setiap order disimpan di PostgreSQL `:5432` (`satria_billing_orders`), dan kredit saldo LibreChat (`balances` + `transactions` di MongoDB `:27017`) hanya dieksekusi tepat satu kali per `order_id`.

## Uji & Lint
```bash
/home/aseps/MCP/.venv/bin/ruff check workspace/satria-billing
/home/aseps/MCP/.venv/bin/python -m pytest workspace/satria-billing/tests -v
```

