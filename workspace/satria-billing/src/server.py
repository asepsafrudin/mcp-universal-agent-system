"""Server FastAPI Satria Billing (:8108) — Checkout Ritel & Webhook Midtrans Idempoten."""

from __future__ import annotations

import html
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from config import BillingSettings, load_settings
from ledger import (
    BillingStoreProtocol,
    CreditSinkProtocol,
    InMemoryBillingStore,
    InMemoryCreditSink,
    MongoLibreChatCreditSink,
    PostgresBillingStore,
    ensure_billing_schema,
)
from midtrans import (
    MidtransSnapClient,
    compute_midtrans_signature,
    is_failed_or_expired,
    is_paid_transaction,
    verify_midtrans_signature,
)
from packages import PACKAGE_BY_CODE, RETAIL_PACKAGES

logger = logging.getLogger("satria_billing")


class CheckoutRequest(BaseModel):
    """Permintaan pembuatan transaksi top-up."""

    email: str = Field(..., min_length=3, max_length=254)
    package_code: str = Field(..., min_length=2, max_length=32)


class MidtransWebhookPayload(BaseModel):
    """Subset field standar notifikasi HTTP POST dari Midtrans."""

    order_id: str
    status_code: str
    gross_amount: str
    signature_key: str
    transaction_status: str
    transaction_id: str = ""
    payment_type: str = "qris"
    fraud_status: str | None = None


_CHECKOUT_HTML = """<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>__MERCHANT_NAME__ — Layanan & Top-Up Kredit Satria AI</title>
  __SNAP_SCRIPT_TAG__
  <style>
    :root {
      --bg: #f4f6f8; --surface: #ffffff; --ink: #0f172a; --muted: #475569;
      --accent: #0f766e; --accent-hover: #0d5e57; --border: #e2e8f0;
    }
    * { box-sizing: border-box; }
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 2rem 1rem;
           background: var(--bg); color: var(--ink); line-height: 1.55; }
    .wrap { max-width: 860px; margin: 0 auto; display: grid; gap: 1.25rem; }
    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
            padding: 1.5rem; }
    header nav { display: flex; flex-wrap: wrap; gap: 1rem; font-size: 0.9rem;
                 margin-top: 0.75rem; }
    header nav a { color: var(--accent); text-decoration: none; font-weight: 600; }
    h1 { margin: 0 0 0.4rem; font-size: 1.5rem; }
    h2 { margin: 0 0 0.75rem; font-size: 1.15rem; }
    p.lead { margin: 0; color: var(--muted); }
    table { width: 100%; border-collapse: collapse; margin-top: 0.5rem; font-size: 0.93rem; }
    th, td { text-align: left; padding: 0.65rem 0.75rem; border-bottom: 1px solid var(--border); }
    th { background: #f8fafc; font-weight: 600; }
    label { display: block; margin-top: 0.9rem; font-weight: 600; font-size: 0.95rem; }
    input, select, button { width: 100%; padding: 0.7rem; margin-top: 0.35rem;
                            border-radius: 6px; border: 1px solid #cbd5e1; font-size: 1rem; }
    button { background: var(--accent); color: #fff; border: 0; font-weight: 600; cursor: pointer;
             margin-top: 1.2rem; }
    button:hover { background: var(--accent-hover); }
    .pay-link { display: inline-block; margin-top: 0.85rem; color: var(--accent);
                font-weight: 600; }
    .muted { color: var(--muted); font-size: 0.9rem; }
    ul { margin: 0.4rem 0 0; padding-left: 1.2rem; color: var(--muted); font-size: 0.92rem; }
    pre { background: #0f172a; color: #e2e8f0; padding: 1rem; border-radius: 8px;
          overflow-x: auto; font-size: 0.83rem; margin-top: 1rem; }
  </style>
</head>
<body>
  <div class="wrap">
    <header class="card">
      <h1>__MERCHANT_NAME__ — Satria AI Workspace</h1>
      <p class="lead">
        Platform asisten kerja AI untuk riset regulasi Indonesia, penyusunan dan telaah naskah
        hukum, serta ekstraksi dokumen (OCR) pada aplikasi
        <a href="https://satria.supd2.net" style="color:#0f766e;">satria.supd2.net</a>.
      </p>
      <nav>
        <a href="#paket">Daftar Paket</a>
        <a href="#checkout">Pembelian Kredit</a>
        <a href="#ketentuan">Syarat &amp; Refund</a>
        <a href="#privasi">Privasi Data</a>
        <a href="#kontak">Kontak Pengelola</a>
      </nav>
    </header>

    <section id="paket" class="card">
      <h2>Daftar Paket Kredit Layanan Digital</h2>
      <p class="muted">
        Seluruh paket merupakan saldo kredit layanan digital non-fisik (1.000.000 tokenCredits
        bernilai setara $1.00 penggunaan API LLM terkelola) beserta kuota pemrosesan dokumen.
      </p>
      <table>
        <thead>
          <tr>
            <th>Paket</th>
            <th>Harga (IDR)</th>
            <th>Saldo Kredit</th>
            <th>Kuota Tambahan</th>
          </tr>
        </thead>
        <tbody>
          __PACKAGE_ROWS__
        </tbody>
      </table>
    </section>

    <section id="checkout" class="card">
      <h2>Top-Up Kredit Akun Satria AI</h2>
      <p class="muted">
        Masukkan email yang sudah terdaftar di <a href="https://satria.supd2.net">satria.supd2.net</a>,
        pilih paket, lalu selesaikan pembayaran melalui QRIS / Virtual Account / E-Wallet Midtrans.
      </p>
      <label for="email">Email Akun LibreChat</label>
      <input id="email" type="email" placeholder="nama@domain.id" required>
      <label for="pkg">Pilih Paket</label>
      <select id="pkg">
        __PACKAGE_OPTIONS__
      </select>
      <button onclick="buatOrder()">Lanjutkan Pembayaran</button>
      <div id="pay-action"></div>
      <pre id="out" style="display:none;"></pre>
    </section>

    <section id="ketentuan" class="card">
      <h2>Syarat Layanan &amp; Kebijakan Pengembalian Dana (Refund Policy)</h2>
      <ul>
        <li>
          <strong>Pengiriman Layanan Otomatis:</strong> Kredit dan kuota fitur Pro ditambahkan
          secara otomatis ke akun pengguna segera setelah notifikasi pembayaran berstatus berhasil
          (<em>settlement</em>) diterima dari Midtrans.
        </li>
        <li>
          <strong>Kegagalan Kredit / Transaksi Ganda:</strong> Apabila dana telah terdebet namun
          saldo belum bertambah dalam 15 menit karena gangguan jaringan, pengguna dapat mengajukan
          rekonsiliasi atau pengembalian dana dengan menyertakan ID Order dan bukti bayar.
        </li>
        <li>
          <strong>Kredit Terpakai:</strong> Saldo kredit digital yang telah digunakan untuk
          pemrosesan AI/OCR tidak dapat dibatalkan atau diuangkan kembali.
        </li>
      </ul>
    </section>

    <section id="privasi" class="card">
      <h2>Kebijakan Privasi &amp; Keamanan Transaksi</h2>
      <ul>
        <li>
          <strong>Pemrosesan Pembayaran:</strong> Seluruh transaksi diproses melalui gateway resmi
          Midtrans. __MERCHANT_NAME__ tidak menyimpan nomor kartu, PIN, maupun kredensial bank
          pengguna.
        </li>
        <li>
          <strong>Isolasi Data Pengguna:</strong> Riwayat percakapan, korespondensi privat, dan
          dokumen yang diunggah pengguna diproses terisolasi per akun sesuai prinsip pelindungan
          data pribadi (UU No. 27 Tahun 2022).
        </li>
      </ul>
    </section>

    <footer id="kontak" class="card">
      <h2>Kontak &amp; Layanan Pengguna</h2>
      <p class="muted" style="margin:0;">
        Pengelola Layanan: <strong>__MERCHANT_NAME__</strong><br>
        Portal Aplikasi: <a href="__SUPPORT_CONTACT__">__SUPPORT_CONTACT__</a><br>
        Email Dukungan &amp; Sengketa Transaksi:
        <a href="mailto:__SUPPORT_EMAIL__">__SUPPORT_EMAIL__</a>
      </p>
    </footer>
  </div>
  <script>
    async function cekStatusOrder(orderId) {
      const res = await fetch('/api/v1/billing/orders/' + encodeURIComponent(orderId));
      const data = await res.json();
      document.getElementById('out').textContent = JSON.stringify(data, null, 2);
    }
    async function buatOrder() {
      const email = document.getElementById('email').value;
      const package_code = document.getElementById('pkg').value;
      const out = document.getElementById('out');
      const actionBox = document.getElementById('pay-action');
      actionBox.innerHTML = '';
      const res = await fetch('/api/v1/billing/checkout', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({email, package_code})
      });
      const data = await res.json();
      out.style.display = 'block';
      out.textContent = JSON.stringify(data, null, 2);
      if (!res.ok || !data.order) return;
      const order = data.order;
      if (data.payment_mode !== 'simulator' && order.snap_token && window.snap) {
        window.snap.pay(order.snap_token, {
          onSuccess: function() { cekStatusOrder(order.order_id); },
          onPending: function() { cekStatusOrder(order.order_id); },
          onError: function() { cekStatusOrder(order.order_id); }
        });
      }
      if (data.payment_mode !== 'simulator' && order.redirect_url) {
        const a = document.createElement('a');
        a.className = 'pay-link';
        a.href = order.redirect_url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.textContent = 'Buka Halaman Pembayaran Midtrans →';
        actionBox.appendChild(a);
      }
    }
  </script>
</body>
</html>
"""


def _render_checkout_html(cfg: BillingSettings) -> str:
    """Render HTML storefront + checkout dengan Snap.js dan informasi kepatuhan merchant."""
    client_key = cfg.midtrans_client_key.strip()
    has_real_client = (
        bool(client_key)
        and not client_key.startswith("replace-")
        and not client_key.startswith("sim-")
    )
    if has_real_client:
        snap_src = (
            "https://app.midtrans.com/snap/snap.js"
            if cfg.is_production
            else "https://app.sandbox.midtrans.com/snap/snap.js"
        )
        escaped_key = html.escape(client_key, quote=True)
        script_tag = f'<script src="{snap_src}" data-client-key="{escaped_key}"></script>'
    else:
        script_tag = ""

    rows_html: list[str] = []
    options_html: list[str] = []
    for pkg in RETAIL_PACKAGES:
        price_fmt = f"Rp {pkg.price_idr:,}".replace(",", ".")
        credits_fmt = f"{pkg.token_credits:,}".replace(",", ".")
        rows_html.append(
            "<tr>"
            f"<td><strong>{html.escape(pkg.name)}</strong></td>"
            f"<td>{price_fmt}</td>"
            f"<td>{credits_fmt}</td>"
            f"<td>{pkg.ocr_pages_quota} hal OCR + {pkg.heavy_ops_quota} analisis Pro</td>"
            "</tr>"
        )
        options_html.append(
            f'<option value="{html.escape(pkg.code, quote=True)}">'
            f"{html.escape(pkg.name)} — {price_fmt} ({credits_fmt} tokenCredits)"
            "</option>"
        )

    rendered = _CHECKOUT_HTML.replace("__SNAP_SCRIPT_TAG__", script_tag)
    rendered = rendered.replace("__MERCHANT_NAME__", html.escape(cfg.merchant_name))
    rendered = rendered.replace("__SUPPORT_EMAIL__", html.escape(cfg.support_email))
    rendered = rendered.replace("__SUPPORT_CONTACT__", html.escape(cfg.support_contact, quote=True))
    rendered = rendered.replace("__PACKAGE_ROWS__", "\n          ".join(rows_html))
    return rendered.replace("__PACKAGE_OPTIONS__", "\n        ".join(options_html))


def create_app(
    settings: BillingSettings | None = None,
    *,
    billing_store: BillingStoreProtocol | None = None,
    credit_sink: CreditSinkProtocol | None = None,
    use_external_backends: bool = False,
) -> FastAPI:
    """Bangun FastAPI app Satria Billing."""
    cfg = settings or load_settings()

    mongo_sink: MongoLibreChatCreditSink | None = None
    if credit_sink is not None:
        active_sink: CreditSinkProtocol = credit_sink
    elif use_external_backends and cfg.mongo_uri:
        mongo_sink = MongoLibreChatCreditSink(cfg.mongo_uri)
        active_sink = mongo_sink
    else:
        active_sink = InMemoryCreditSink()

    active_store: BillingStoreProtocol = billing_store or (
        PostgresBillingStore(cfg.pg_dsn)
        if use_external_backends and cfg.pg_dsn
        else InMemoryBillingStore()
    )
    snap_client = MidtransSnapClient(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if use_external_backends and cfg.pg_dsn:
            await ensure_billing_schema(cfg.pg_dsn)
        try:
            yield
        finally:
            if mongo_sink is not None:
                await mongo_sink.close()

    app = FastAPI(
        title="Satria Billing & Midtrans Gateway",
        description="Checkout top-up kredit LibreChat & aktivasi kuota Satria MCP.",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "satria-billing",
            "port": cfg.port,
            "is_production": cfg.is_production,
            "simulator_enabled": cfg.allow_local_simulator,
        }

    @app.get("/", response_class=HTMLResponse)
    @app.get("/billing", response_class=HTMLResponse)
    async def checkout_page() -> str:
        return _render_checkout_html(cfg)

    @app.get("/api/v1/billing/packages")
    async def list_packages() -> dict[str, Any]:
        """Daftar paket harga beserta katalog fitur aktif dari satria-mcp (:8107)."""
        mcp_features: list[dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{cfg.satria_mcp_url.rstrip('/')}/catalog")
                if resp.status_code == 200:
                    mcp_features = resp.json().get("features", [])
        except Exception as exc:  # noqa: BLE001
            logger.debug("Katalog satria-mcp belum tersedia: %s", exc)

        return {
            "packages": [p.model_dump() for p in RETAIL_PACKAGES],
            "mcp_features": mcp_features,
        }

    @app.post("/api/v1/billing/checkout")
    async def create_checkout(req: CheckoutRequest) -> dict[str, Any]:
        email = req.email.strip().lower()
        pkg = PACKAGE_BY_CODE.get(req.package_code.strip().lower())
        if pkg is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kode paket tidak ditemukan.",
            )

        user = await active_sink.find_user_by_email(email)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email belum terdaftar di LibreChat. Silakan daftar di LibreChat dahulu.",
            )

        order_id = f"SAT-{uuid.uuid4().hex[:12].upper()}"
        snap = await snap_client.create_snap_transaction(
            order_id=order_id,
            gross_amount=pkg.price_idr,
            customer_email=email,
            package_name=pkg.name,
        )
        order = await active_store.create_order(
            {
                "order_id": order_id,
                "email": email,
                "librechat_user_id": user["user_id"],
                "package_code": pkg.code,
                "amount_idr": pkg.price_idr,
                "token_credits": pkg.token_credits,
                "granted_tier": pkg.granted_tier,
                "ocr_pages_quota": pkg.ocr_pages_quota,
                "heavy_ops_quota": pkg.heavy_ops_quota,
                "snap_token": snap["snap_token"],
                "redirect_url": snap["redirect_url"],
            }
        )
        return {"order": order, "payment_mode": snap["mode"]}

    @app.get("/api/v1/billing/orders/{order_id}")
    async def get_order_status(order_id: str) -> dict[str, Any]:
        order = await active_store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
        return {"order": order}

    async def _process_webhook_payload(payload: MidtransWebhookPayload) -> dict[str, Any]:
        if not verify_midtrans_signature(
            order_id=payload.order_id,
            status_code=payload.status_code,
            gross_amount=payload.gross_amount,
            server_key=cfg.midtrans_server_key,
            signature_key=payload.signature_key,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Signature webhook Midtrans tidak valid.",
            )

        existing = await active_store.get_order(payload.order_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Order tidak ditemukan.")

        expected_amount = f"{existing['amount_idr']}.00"
        if payload.gross_amount not in {str(existing["amount_idr"]), expected_amount}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Nominal gross_amount webhook tidak cocok dengan nilai order.",
            )

        if is_paid_transaction(payload.transaction_status, payload.fraud_status):
            claimed = await active_store.claim_paid_order(
                order_id=payload.order_id,
                transaction_id=payload.transaction_id or f"tx-{payload.order_id}",
                payment_type=payload.payment_type,
            )
            if claimed is None:
                return {"status": "already_processed", "order_id": payload.order_id}

            new_balance = await active_sink.credit_user_balance(
                user_id=claimed["librechat_user_id"],
                token_credits=claimed["token_credits"],
                order_id=claimed["order_id"],
            )
            return {
                "status": "credited",
                "order_id": claimed["order_id"],
                "credited_tokens": claimed["token_credits"],
                "new_librechat_balance": new_balance,
                "granted_tier": claimed["granted_tier"],
            }

        if is_failed_or_expired(payload.transaction_status):
            await active_store.mark_order_status(
                payload.order_id,
                payload.transaction_status.strip().lower(),
            )
            return {"status": payload.transaction_status.lower(), "order_id": payload.order_id}

        return {"status": "ignored", "transaction_status": payload.transaction_status}

    @app.post("/api/v1/billing/midtrans/webhook")
    async def midtrans_webhook(payload: MidtransWebhookPayload) -> dict[str, Any]:
        """Terima notifikasi Midtrans secara idempoten dengan verifikasi SHA-512."""
        return await _process_webhook_payload(payload)

    @app.post("/api/v1/billing/simulator/pay/{order_id}")
    async def simulate_payment(order_id: str, request: Request) -> dict[str, Any]:
        """Endpoint simulator lokal bertanda tangan SHA-512 (terkunci di produksi & tunnel)."""
        if cfg.is_production or not cfg.allow_local_simulator:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Simulator pembayaran dinonaktifkan.",
            )
        if any(
            request.headers.get(h)
            for h in ("cf-connecting-ip", "cf-ray", "x-forwarded-for")
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Simulator pembayaran hanya diizinkan dari akses lokal langsung.",
            )
        order = await active_store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
        gross = f"{order['amount_idr']}.00"
        sig = compute_midtrans_signature(
            order_id=order_id,
            status_code="200",
            gross_amount=gross,
            server_key=cfg.midtrans_server_key,
        )
        payload = MidtransWebhookPayload(
            order_id=order_id,
            status_code="200",
            gross_amount=gross,
            signature_key=sig,
            transaction_status="settlement",
            transaction_id=f"sim-tx-{uuid.uuid4().hex[:8]}",
            payment_type="qris",
            fraud_status="accept",
        )
        return await _process_webhook_payload(payload)

    return app


app = create_app(use_external_backends=bool(load_settings().pg_dsn))

