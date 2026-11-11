# -*- coding: utf-8 -*-
"""
Unit & Integration Tests — TASK-301:
Integrasi SATRIA WhatsApp Concierge untuk Permohonan Berkas PDF Sumber & Whitelist Administrator.

Menguji:
1. Fase 1: Whitelist & Hak Akses Administrator (`085717223889` / `SUPER_ADMIN` / `asep_safrudin`)
   beserta izin `pdf_archive_canvas_preview` dan `pdf_archive_approve_request`.
2. Fase 2: Percakapan Interaktif SATRIA Bot (`intent_pdf_archive_request`):
   - Bypass otomatis untuk Admin (`085717223889`) tanpa OTP & langsung mengeluarkan tautan Canvas one-time token.
   - Alur verifikasi berjenjang ASN Non-Admin (NIP 18 digit + Email `.go.id` -> `SETUJU` Pakta Integritas UU PDP No. 27/2022 -> Disposisi ke `085717223889` -> Persetujuan Admin).
3. Fase 3: Engine Secure View-Only Canvas (`/preview/canvas/{slug}?auth={token}`) + Dynamic Watermark Overlay
   (`"PREVIEW TERBATAS KEMENDAGRI — {NAMA} / {NIP} — {WAKTU}"`) + One-Time Token Protection + Rasterisasi halaman.
4. Fase 4: Penyematan tombol `[💬 Minta Akses Preview Asli via WhatsApp SATRIA]` pada `/dokumen/{slug}.html`.
5. Fase 5: Pencatatan Audit Trail di `storage/admin_data/satria_access.db`.
"""

from __future__ import annotations

import asyncio
import re
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "core/mcp-unified") not in sys.path:
    sys.path.insert(0, str(ROOT / "core/mcp-unified"))
if str(ROOT / "workspace/evaluasi-uu23-2014/serve") not in sys.path:
    sys.path.insert(0, str(ROOT / "workspace/evaluasi-uu23-2014/serve"))

from integrations.whatsapp.pdf_archive_concierge import (  # noqa: E402
    DEFAULT_DB_PATH,
    ensure_sumber_pdf,
    intent_pdf_archive_request,
    is_pdf_archive_intent,
    issue_canvas_token,
)
from integrations.whatsapp.tool_selector import IntentType, satria_tool_selector  # noqa: E402
from integrations.whatsapp.whitelist_guard import (  # noqa: E402
    can_approve_pdf_request,
    can_preview_pdf_canvas,
    get_pdf_disposition_admin,
    get_whitelist_user,
    is_admin_user,
)
import serve_reports  # noqa: E402


def test_fase1_admin_whitelist_and_permissions():
    """Fase 1: Pastikan nomor 085717223889 terdaftar sebagai SUPER_ADMIN dan memegang hak akses PDF."""
    for sender in ("085717223889", "+6285717223889", "6285717223889@s.whatsapp.net", "191022999048285@lid"):
        assert get_whitelist_user(sender) is not None, f"Admin {sender} harus terdaftar di whitelist"
        assert is_admin_user(sender), f"Admin {sender} harus SUPER_ADMIN"
        assert can_preview_pdf_canvas(sender), f"Admin {sender} wajib punya pdf_archive_canvas_preview"
        assert can_approve_pdf_request(sender), f"Admin {sender} wajib punya pdf_archive_approve_request"

    entry = get_whitelist_user("085717223889")
    assert entry is not None
    assert entry["user_id"] == "asep_safrudin"
    assert entry["nip"] == "197809112025211014"
    assert entry["role"] == "SUPER_ADMIN"

    disp = get_pdf_disposition_admin()
    assert disp["user_id"] == "asep_safrudin"
    assert "6285717223889" in disp["phone_number"]


def test_fase2_intent_detection_and_tool_selector():
    """Fase 2: Pastikan pesan deep-link WhatsApp terdeteksi sebagai intent_pdf_archive_request."""
    msg = "Halo SATRIA, saya ingin preview PDF sumber kode: SARM_DAERAH_01_Jatim"
    assert is_pdf_archive_intent("085717223889", msg) is True

    intent_res = satria_tool_selector.classify_intent(msg)
    assert intent_res.intent == IntentType.PDF_ARCHIVE_REQUEST
    selected_tools = [st.tool.name for st in satria_tool_selector.select(msg)]
    assert "intent_pdf_archive_request" in selected_tools


def test_fase2_admin_bypass_flow_instant_canvas_link(tmp_path):
    """Fase 2: Pengirim Admin (085717223889) langsung mendapat tautan Canvas tanpa OTP."""
    db_path = tmp_path / "satria_access_test.db"
    msg = "Halo SATRIA, saya ingin preview PDF sumber kode: SARM_DAERAH_01_Jatim"

    reply = asyncio.run(
        intent_pdf_archive_request(
            sender_phone="085717223889",
            message_text=msg,
            sender_name="Asep Safrudin",
            db_path=db_path,
        )
    )

    assert "AKSES VIP SUPER ADMIN" in reply
    assert "Bypass OTP & Persetujuan Manual Aktif" in reply
    assert "/preview/canvas/SARM_DAERAH_01_Jatim?auth=adm_" in reply
    assert "View-Only / Print-Disabled Canvas Mode" in reply


def test_fase2_non_admin_asn_verification_and_admin_approval_flow(tmp_path):
    """Fase 2: Alur ASN Non-Admin (NIP 18 digit + Email .go.id -> Pakta Integritas -> Disposisi Admin -> Setujui)."""
    db_path = tmp_path / "satria_access_asn.db"
    asn_phone = "081299887766"
    sent_notifications: list[tuple[str, str]] = []

    async def fake_notify(to_phone: str, text: str) -> bool:
        sent_notifications.append((to_phone, text))
        return True

    # Langkah 1: ASN klik tombol WhatsApp deep-link
    reply1 = asyncio.run(
        intent_pdf_archive_request(
            sender_phone=asn_phone,
            message_text="Halo SATRIA, saya ingin preview PDF sumber kode: SARM_KL_12_Kemendag",
            sender_name="Budi Santoso",
            notify_fn=fake_notify,
            db_path=db_path,
        )
    )
    assert "Identifikasi Aparatur (ASN)" in reply1
    assert "NIP (18 digit)" in reply1
    m_req = re.search(r"(REQ-\d{8}-[A-F0-9]+)", reply1)
    assert m_req, "Nomor tiket REQ-... harus diterbitkan"
    req_id = m_req.group(1)

    # Langkah 2: ASN kirim NIP 18 digit + Email kedinasan (.go.id)
    assert is_pdf_archive_intent(
        asn_phone,
        "198504122010011009#budi.santoso@kemendagri.go.id",
        db_path=db_path,
    )
    reply2 = asyncio.run(
        intent_pdf_archive_request(
            sender_phone=asn_phone,
            message_text="198504122010011009#budi.santoso@kemendagri.go.id",
            sender_name="Budi Santoso, S.H.",
            notify_fn=fake_notify,
            db_path=db_path,
        )
    )
    assert "PAKTA INTEGRITAS KEPATUHAN UU PDP NO. 27/2022" in reply2
    assert "SETUJU" in reply2

    # Langkah 3: ASN balas SETUJU -> sistem kirim notifikasi disposisi ke Admin +6285717223889
    assert is_pdf_archive_intent(asn_phone, "SETUJU", db_path=db_path)
    reply3 = asyncio.run(
        intent_pdf_archive_request(
            sender_phone=asn_phone,
            message_text="SETUJU",
            sender_name="Budi Santoso, S.H.",
            notify_fn=fake_notify,
            db_path=db_path,
        )
    )
    assert "PAKTA INTEGRITAS DITERIMA" in reply3
    assert "085717223889" in reply3
    assert len(sent_notifications) == 1
    admin_to, admin_msg = sent_notifications[0]
    assert "6285717223889" in admin_to
    assert req_id in admin_msg
    assert "198504122010011009" in admin_msg
    assert "budi.santoso@kemendagri.go.id" in admin_msg

    # Langkah 4: Admin (085717223889) membalas SETUJUI {request_id}
    sent_notifications.clear()
    reply4 = asyncio.run(
        intent_pdf_archive_request(
            sender_phone="085717223889",
            message_text=f"SETUJUI {req_id}",
            sender_name="Asep Safrudin",
            notify_fn=fake_notify,
            db_path=db_path,
        )
    )
    assert "DISPOSISI PERSETUJUAN BERHASIL" in reply4
    assert "/preview/canvas/SARM_KL_12_Kemendag?auth=usr_" in reply4
    assert len(sent_notifications) == 1
    user_to, user_msg = sent_notifications[0]
    assert "6281299887766" in user_to
    assert "/preview/canvas/SARM_KL_12_Kemendag?auth=usr_" in user_msg


def test_fase3_and_fase5_canvas_viewer_and_audit_trail():
    """Fase 3 & 5: Uji endpoint /preview/canvas/{slug}?auth={token}, proteksi view-only, watermark, & audit DB."""
    slug = "SARM_DAERAH_01_Jatim"
    pdf_path = ensure_sumber_pdf(slug)
    assert pdf_path is not None and pdf_path.exists()

    # Terbitkan token ke database audit utama storage/admin_data/satria_access.db
    token_info = issue_canvas_token(
        slug=slug,
        phone="+6285717223889",
        user_id="asep_safrudin",
        full_name="Asep Safrudin, S.Kom",
        nip="197809112025211014",
        role="SUPER_ADMIN",
        is_admin=True,
        db_path=DEFAULT_DB_PATH,
    )
    token = token_info["token"]
    token_id = token_info["token_id"]

    client = TestClient(serve_reports.app)

    # 1. Buka halaman Canvas Viewer dengan token valid
    resp = client.get(f"/preview/canvas/{slug}?auth={token}")
    assert resp.status_code == 200
    html = resp.text

    # Pastikan elemen Canvas & proteksi View-Only + Dynamic Watermark ada
    assert "<canvas" in html
    assert "PREVIEW TERBATAS KEMENDAGRI — Asep Safrudin, S.Kom / 197809112025211014 —" in html
    assert "contextmenu" in html
    assert "@media print" in html
    assert "Tanpa Unduh" in html
    assert "Print-Disabled" in html

    # Ekstrak data-rt untuk menguji pengambilan citra bitmap halaman 1
    m = re.search(r'data-rt="([^"]+)"', html)
    assert m, "Atribut data-rt (render_token) harus disematkan di elemen #canvas-container"
    render_token = m.group(1)

    page_resp = client.get(f"/preview/canvas/{slug}/page/1?rt={render_token}")
    assert page_resp.status_code == 200
    assert page_resp.headers["content-type"] == "image/png"
    assert page_resp.content.startswith(b"\x89PNG")

    # 2. One-Time Token: percobaan membuka ulang tautan yang sama wajib ditolak (403)
    replay_resp = client.get(f"/preview/canvas/{slug}?auth={token}")
    assert replay_resp.status_code == 403
    assert "TOKEN PREVIEW TIDAK VALID / KEDALUWARSA" in replay_resp.text

    # 3. Fase 5: Verifikasi pencatatan di storage/admin_data/satria_access.db
    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
        row_audit = conn.execute(
            "SELECT slug, full_name, role, result, detail "
            "FROM pdf_preview_audit WHERE token_id = ? AND action = 'canvas_open' AND result = 'opened'",
            (token_id,),
        ).fetchone()
        assert row_audit is not None
        assert row_audit[0] == slug
        assert row_audit[1] == "Asep Safrudin, S.Kom"
        assert row_audit[2] == "SUPER_ADMIN"
        assert "PREVIEW TERBATAS KEMENDAGRI" in row_audit[4]

        row_access = conn.execute(
            "SELECT action, result, detail FROM access_audit WHERE action = 'pdf_canvas_open' ORDER BY id DESC LIMIT 2",
        ).fetchall()
        assert len(row_access) >= 1


def test_fase4_whatsapp_satria_button_in_dokumen_html():
    """Fase 4: Pastikan tombol WhatsApp SATRIA tampil di halaman baca /dokumen/{slug}.html (internal & publik)."""
    slug = "SARM_DAERAH_01_Jatim"
    expected_href = (
        f"https://wa.me/6285217973038?text=Halo%20SATRIA,%20saya%20ingin%20preview%20PDF%20sumber%20kode:%20{slug}"
    )

    for folder in ("saran_masukan_html", "saran_masukan_html_publik"):
        html_file = ROOT / "storage/reports" / folder / f"{slug}.html"
        assert html_file.exists(), f"Berkas {html_file} harus tersedia"
        content = html_file.read_text(encoding="utf-8")
        assert expected_href in content, f"Tautan wa.me SATRIA tidak ditemukan di {html_file}"
        assert "💬 Minta Akses Preview Asli via WhatsApp SATRIA" in content
