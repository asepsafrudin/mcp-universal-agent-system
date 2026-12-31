"""
Unit dan integration tests untuk Modular MCP ULA Server (port 8018) - Fase 2.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

import pytest

from fastapi.testclient import TestClient
import fitz

from servers.ula import main as ula_main
from servers.ula.main import app
from servers.ula.tools.path_guard import is_safe_path
from servers.ula.tools.pdf_extractor import parse_letter_metadata_from_text


# TASK-349 Fase F: DB ULA adalah artefak data (tidak di-commit).
_ULA_DB = Path(__file__).resolve().parents[2] / "storage" / "ula_discovery" / "ula_discovery.db"
_butuh_ula_db = pytest.mark.skipif(
    not _ULA_DB.is_file(),
    reason="butuh storage/ula_discovery/ula_discovery.db (tidak di-commit) — TASK-349 Fase F",
)

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])


@pytest.fixture(autouse=True)
def _grant_full_ula_capabilities(monkeypatch, request):
    """Test fungsional ULA berjalan tanpa gerbang capability.

    Dua test kontrak RBAC (whitelist & SSE) sengaja **tidak** di-bypass karena
    keduanya justru memverifikasi perilaku otorisasi. Kontrak capability itu
    sendiri diuji di ``test_rbac_ltm_plan.py``.
    """
    if request.node.name in {
        "test_user_whitelist_access_control",
        "test_mcp_sse_ping_instructions_and_bearer_token",
    }:
        return
    monkeypatch.setattr(ula_main, "_enforce_tool_access", lambda _tool, _email: None)


@pytest.fixture(autouse=True)
def _isolate_ula_storage(monkeypatch, tmp_path):
    """Isolasi DB intake/SLA dan direktori lampiran ke tmp_path agar tes tidak mengotori DB operasional."""
    from servers.ula.tools import db as ula_db
    from servers.ula.tools import intake_tools as ula_intake
    from servers.ula.tools import pdf_extractor as ula_pdf

    test_db = tmp_path / "ula_test.db"
    test_att = tmp_path / "ula_discovery" / "attachments"
    test_att.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("ULA_DISABLE_REALTIME", "1")
    monkeypatch.setattr(ula_db, "DB_PATH", test_db)
    monkeypatch.setattr(ula_intake, "_ULA_ATTACHMENTS_DIR", test_att)
    monkeypatch.setattr(ula_pdf, "_ULA_ARCHIVE_ROOT", test_att)

EXPECTED_ULA_TOOLS = {
    "ula_register_intake",
    "ula_search_intake",
    "ula_update_intake_status",
    "ula_get_register_status",
    "ula_track_disposisi_sla",
    "ula_dispatch_sla_reminder",
    "ula_check_klasifikasi_dan_pra_kirim",
    "ula_generate_daily_rekap",
    "ula_discovery_get_status",
    "ula_search_archive",
    "ula_search_srikandi_archive",
    "ula_search_korespondensi_bangda",
    "ula_track_surat_detail",
    "srikandi_register_profile",
    "srikandi_list_profiles",
    "srikandi_check_session",
    "srikandi_purge_expired_sessions",
    "display_interactive_form",
}


def test_health_and_tools_discovery():
    """Memastikan server ULA menemukan seluruh 6 perkakas modular."""
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["server"] == "ula"
        assert set(body["tools"]) == EXPECTED_ULA_TOOLS

        tools_resp = client.get("/tools")
        assert tools_resp.status_code == 200
        assert tools_resp.json()["count"] == len(EXPECTED_ULA_TOOLS)


def test_parse_letter_metadata_heuristics():
    """Heuristik parser harus mendeteksi nomor, tanggal, kode klasifikasi, dan perihal."""
    sample_text = (
        "PEMERINTAH PROVINSI JAWA TIMUR\n"
        "BADAN PERENCANAAN PEMBANGUNAN DAERAH\n\n"
        "Nomor: 050.13/9876/Bappeda\n"
        "Sifat: PENTING\n"
        "Lampiran: 1 (satu) Berkas Dokumen\n"
        "Hal: Permohonan Fasilitasi Evaluasi RKPD Tahun 2027\n\n"
        "Surabaya, 15 November 2026\n"
        "Kepada Yth. Direktur Jenderal Bina Pembangunan Daerah\n"
    )
    meta = parse_letter_metadata_from_text(sample_text)
    assert meta["nomor_surat"] == "050.13/9876/Bappeda"
    assert meta["kode_klasifikasi"] == "050.13"
    assert meta["sifat_surat"] == "PENTING"
    assert "Fasilitasi Evaluasi RKPD" in meta["perihal"]
    assert meta["tanggal_surat"] == "15 November 2026"
    assert "PEMERINTAH PROVINSI JAWA TIMUR" in meta["pengirim_terdeteksi"]


def test_ula_register_intake_with_real_pdf():
    """Intake berkas dengan lampiran PDF nyata harus mengekstrak metadata dan menyimpan ke SQLite."""
    # Buat PDF surat uji coba sementara
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        doc = fitz.open()
        page = doc.new_page()
        content = (
            "PEMERINTAH PROVINSI BALI\n"
            "DINAS LINGKUNGAN HIDUP\n\n"
            "Nomor : 100.4.3/1234/DLH-BALI\n"
            "Sifat : KILAT\n"
            "Lampiran : 2 Berkas\n"
            "Hal : Permohonan Asistensi Kebijakan Pengelolaan Pesisir Terpadu\n\n"
            "Denpasar, 16 November 2026\n"
        )
        page.insert_text(fitz.Point(50, 72), content, fontsize=11)
        doc.save(str(tmp_path))
        doc.close()

        with TestClient(app) as client:
            payload = {
                "tool": "ula_register_intake",
                "payload": {
                    "kanal_asal": "KURIR",
                    "pengirim": "-",  # Biarkan diperkaya otomatis dari PDF
                    "perihal": "-",   # Biarkan diperkaya otomatis dari PDF
                    "lampiran_path": str(tmp_path),
                    "unit_tujuan": "DIT_SUPD_II",
                    "catatan_loket": "Diterima oleh petugas loket ULA Lt. 1",
                },
            }
            resp = client.post("/tools/call", json=payload)
            assert resp.status_code == 200
            res = resp.json()
            assert res["success"] is True
            data = res["data"]

            assert "ULA-INTAKE-" in data["intake_id"]
            assert "/L/" in data["nomor_resi_sementara"]
            assert data["kategori_berkas"] == "EKSTERNAL"
            assert data["kanal_asal"] == "KURIR"
            assert data["unit_tujuan"] == "DIT_SUPD_II"
            assert "PEMERINTAH PROVINSI BALI" in data["pengirim"]
            assert "Permohonan Asistensi" in data["perihal"]
            assert data["sifat_surat"] == "KILAT"

            # Periksa ekstraksi metadata terstruktur
            meta = data["metadata_terekstrak"]
            assert meta["success"] is True
            assert meta["total_pages"] == 1
            heuristics = meta["metadata_heuristics"]
            assert heuristics["nomor_surat"] == "100.4.3/1234/DLH-BALI"
            assert heuristics["kode_klasifikasi"] == "100.4.3"

    finally:
        if tmp_path.is_file():
            tmp_path.unlink()


def test_ula_register_intake_validation():
    """Validasi penolakan jika parameter wajib kosong dan tidak ada PDF."""
    with TestClient(app) as client:
        payload = {
            "tool": "ula_register_intake",
            "payload": {
                "kanal_asal": "FISIK_LOKET",
                "pengirim": "",
                "perihal": "",
            },
        }
        resp = client.post("/tools/call", json=payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is False
        assert "INVALID_PARAMETER" in res["error_code"]


def _seed_sample_intake(client: TestClient) -> None:
    """Isi satu entri intake contoh pada DB uji terisolasi."""
    res = client.post(
        "/tools/call",
        json={
            "tool": "ula_register_intake",
            "payload": {
                "kanal_asal": "FISIK_LOKET",
                "pengirim": "Pemda Uji Isolasi",
                "perihal": "Permohonan Uji Disposisi SLA",
                "unit_tujuan": "DIT_SUPD_II",
            },
        },
    )
    assert res.status_code == 200
    assert res.json()["success"] is True


def test_ula_track_disposisi_sla_real_db():
    """Pemantauan SLA harus membaca dari database intake SQLite WAL."""
    with TestClient(app) as client:
        _seed_sample_intake(client)
        payload = {
            "tool": "ula_track_disposisi_sla",
            "payload": {
                "status_sla": "SEMUA",
            },
        }
        resp = client.post("/tools/call", json=payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is True
        data = res["data"]
        assert data["standar_sla_hari"] == 3
        assert "ringkasan_beban_unit" in data
        assert data["total_tiket_aktif"] >= 1


def test_sla_audit_sync_reports_missing_event_loop(monkeypatch, caplog):
    from servers.ula.tools import sla_tools

    def _raise_no_loop(_coro):
        _coro.close()
        raise RuntimeError("no loop")

    monkeypatch.setattr(sla_tools.asyncio, "create_task", _raise_no_loop)
    with caplog.at_level("WARNING", logger="servers.ula.tools.sla_tools"):
        sla_tools._schedule_audit_sync({"audit_id": "audit-test"})
    assert "tidak ada event loop aktif" in caplog.text.lower()


def test_ula_dispatch_sla_reminder_hitl_and_audit():
    """Pengingat SLA wajib HITL dan mencatat audit log ke database."""
    with TestClient(app) as client:
        # 1. Draft (approved_by_operator=False)
        draft_payload = {
            "tool": "ula_dispatch_sla_reminder",
            "payload": {
                "intake_or_surat_id": "ULA-INTAKE-TEST-AUDIT",
                "penerima_pic": "TU SUPD II",
                "alasan_eskalasi": "Sisa 6 jam batas disposisi",
                "approved_by_operator": False,
            },
        }
        resp = client.post("/tools/call", json=draft_payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is True
        data = res["data"]
        assert data["status"] == "DRAFT_REQUIRES_OPERATOR_APPROVAL"
        assert data["butuh_konfirmasi_operator"] is True
        assert "AUDIT-REMINDER-" in data["audit_id"]

        # 2. Approved (approved_by_operator=True)
        send_payload = {
            "tool": "ula_dispatch_sla_reminder",
            "payload": {
                "intake_or_surat_id": "ULA-INTAKE-TEST-AUDIT",
                "penerima_pic": "TU SUPD II",
                "alasan_eskalasi": "Sisa 6 jam batas disposisi",
                "approved_by_operator": True,
            },
        }
        resp_send = client.post("/tools/call", json=send_payload)
        assert resp_send.status_code == 200
        res_send = resp_send.json()
        assert res_send["success"] is True
        assert res_send["data"]["status"] == "DISPATCHED_TO_QUEUE"
        assert res_send["data"]["butuh_konfirmasi_operator"] is False


def test_ula_check_klasifikasi_dan_pra_kirim():
    """Pemeriksaan kode klasifikasi harus mendeteksi format yang tidak baku."""
    with TestClient(app) as client:
        valid_payload = {
            "tool": "ula_check_klasifikasi_dan_pra_kirim",
            "payload": {
                "jenis_naskah": "SURAT_DINAS",
                "kode_klasifikasi": "100.4.3",
                "unit_pengolah": "SUBDIT_PUU",
                "daftar_lampiran": ["berkas.pdf"],
            },
        }
        resp = client.post("/tools/call", json=valid_payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is True
        assert res["data"]["checklist_lolos"] is True


def test_ula_generate_daily_rekap_real_db():
    """Penyusunan rekap harian menghitung data riil dari database intake."""
    with TestClient(app) as client:
        _seed_sample_intake(client)
        payload = {
            "tool": "ula_generate_daily_rekap",
            "payload": {
                "format_keluaran": "MARKDOWN",
            },
        }
        resp = client.post("/tools/call", json=payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is True
        data = res["data"]
        assert "Laporan Rekapitulasi Harian ULA" in data["laporan_markdown"]
        assert data["ringkasan_angka"]["total_masuk_hari_ini"] >= 1


@_butuh_ula_db
def test_ula_discovery_get_status():
    """Pemeriksaan status discovery dari database ula_discovery.db."""
    with TestClient(app) as client:
        payload = {
            "tool": "ula_discovery_get_status",
            "payload": {"include_details": True},
        }
        resp = client.post("/tools/call", json=payload)
        assert resp.status_code == 200
        res = resp.json()
        assert res["success"] is True
        assert "total_sesi" in res["data"]


def test_path_guard_security():
    """Path guard harus menolak akses ke direktori sistem dan folder secret."""
    assert is_safe_path(_REPO + "/storage/surat.pdf") is True
    assert is_safe_path("/etc/passwd") is False
    assert is_safe_path(_REPO + "/config/env/.env.workspace") is False
    assert is_safe_path(_REPO + "/.git/config") is False
    from tempfile import gettempdir

    temp_root = Path(gettempdir()).resolve()
    assert is_safe_path(str(temp_root / "ula-intake.pdf")) is True
    assert is_safe_path("/tmp_evil/intake.pdf") is False
    assert is_safe_path("/tmp/other-user/intake.pdf") is (temp_root == Path("/tmp").resolve())
    assert is_safe_path("relative/path/test.pdf") is False


def test_api_intake_crud_endpoints():
    """Menguji endpoint REST API /api/intake, detail, dan pembaruan status."""
    with TestClient(app) as client:
        # 1. Buat satu tiket intake via tool untuk diuji via REST
        res = client.post("/tools/call", json={
            "tool": "ula_register_intake",
            "payload": {
                "kanal_asal": "WHATSAPP",
                "pengirim": "Dinas Koperasi Kab. Garut",
                "perihal": "Permohonan Fasilitasi Raperda",
                "unit_tujuan": "DIT_SUPD_III",
            },
        }).json()
        intake_id = res["data"]["intake_id"]

        # 2. List intake records via GET /api/intake
        resp_list = client.get("/api/intake?kanal=WHATSAPP&limit=10")
        assert resp_list.status_code == 200
        body_list = resp_list.json()
        assert body_list["total"] >= 1
        assert any(it["intake_id"] == intake_id for it in body_list["items"])

        # 3. Get single detail via GET /api/intake/{intake_id}
        resp_detail = client.get(f"/api/intake/{intake_id}")
        assert resp_detail.status_code == 200
        body_detail = resp_detail.json()
        assert body_detail["pengirim"] == "Dinas Koperasi Kab. Garut"
        assert body_detail["status_sync_srikandi"] == "PENDING_SRIKANDI_UPLOAD"

        # 4. Patch status via PATCH /api/intake/{intake_id}
        resp_patch = client.patch(
            f"/api/intake/{intake_id}",
            json={
                "status_sync_srikandi": "SYNCED_TO_SRIKANDI",
                "nomor_agenda_srikandi": "SRK-2026-9901",
                "catatan_loket": "Telah diunggah ke SRIKANDI oleh Operator Asep",
            },
        )
        assert resp_patch.status_code == 200
        body_patch = resp_patch.json()
        assert body_patch["success"] is True
        assert body_patch["data"]["status_sync_srikandi"] == "SYNCED_TO_SRIKANDI"
        assert body_patch["data"]["nomor_agenda_srikandi"] == "SRK-2026-9901"


def test_api_monitoring_and_discovery_endpoints():
    """Menguji endpoint REST API SLA summary, daily rekap, dan audit logs."""
    with TestClient(app) as client:
        # SLA Summary
        resp_sla = client.get("/api/sla/summary?batas_jam=24")
        assert resp_sla.status_code == 200
        sla_data = resp_sla.json()
        assert "beban_unit" in sla_data
        assert "total_tiket" in sla_data

        # Daily Rekap
        resp_rekap = client.get("/api/rekap/daily")
        assert resp_rekap.status_code == 200
        rekap_data = resp_rekap.json()
        assert "total_masuk_hari_ini" in rekap_data

        # Audit Logs
        resp_audit = client.get("/api/audit/reminders?limit=10")
        assert resp_audit.status_code == 200
        audit_data = resp_audit.json()
        assert "items" in audit_data

        # Discovery sessions
        resp_disc = client.get("/api/discovery/sessions")
        assert resp_disc.status_code == 200
        disc_data = resp_disc.json()
        assert "sessions" in disc_data


@_butuh_ula_db
def test_user_whitelist_access_control():
    """Memastikan hanya akun Haidir dan Admin yang diizinkan mengakses SSE/Tools ULA."""
    import asyncio
    from servers.ula.main import _SSE_SESSIONS

    with TestClient(app) as client:
        # 1. Akun tidak berwenang pada /sse -> DITOLAK (403 Forbidden)
        resp_unauth = client.get("/sse", headers={"X-User-Email": "orang_lain@example.com"})
        assert resp_unauth.status_code == 403
        assert "tidak berwenang" in resp_unauth.json()["detail"]

        # 2. REST call_tool dengan akun tidak berwenang -> DITOLAK (403 Forbidden)
        resp_call_unauth = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={"X-User-Email": "hacker@test.com"},
        )
        assert resp_call_unauth.status_code == 403

        # 3. REST call_tool dengan akun Haidir -> DIIZINKAN (200 OK)
        resp_call_haidir = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={"X-User-Email": "agenda.ulabangda@gmail.com"},
        )
        assert resp_call_haidir.status_code == 200
        assert resp_call_haidir.json()["success"] is True

        # 4. REST call_tool dengan akun Admin (Asep) -> DIIZINKAN (200 OK)
        resp_call_admin = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={"X-User-Email": "asepsafrudin@gmail.com"},
        )
        assert resp_call_admin.status_code == 200
        assert resp_call_admin.json()["success"] is True

        # 5. Akses /messages dengan email tidak berwenang -> DITOLAK (403 Forbidden)
        test_session_id = "test-session-auth"
        _SSE_SESSIONS[test_session_id] = {"queue": asyncio.Queue(), "email": "hacker@test.com"}
        try:
            resp_msg_unauth = client.post(
                f"/messages?session_id={test_session_id}",
                json={"method": "tools/list", "id": 1},
                headers={"X-User-Email": "hacker@test.com"},
            )
            assert resp_msg_unauth.status_code == 403
        finally:
            _SSE_SESSIONS.pop(test_session_id, None)


@_butuh_ula_db
def test_mcp_sse_ping_instructions_and_bearer_token(monkeypatch):
    """Memastikan metode ping, instructions saat initialize, dan Bearer token bekerja."""
    import asyncio
    from servers.ula.main import _SSE_SESSIONS

    with TestClient(app) as client:
        sid = "test-session-ping"
        queue: asyncio.Queue = asyncio.Queue()
        _SSE_SESSIONS[sid] = {"queue": queue, "email": "asepsafrudin@gmail.com"}
        try:
            init_resp = client.post(
                f"/messages?session_id={sid}",
                json={"jsonrpc": "2.0", "method": "initialize", "id": 1},
            )
            assert init_resp.status_code == 202
            init_msg = queue.get_nowait()
            assert "instructions" in init_msg["result"]
            assert "SOP mcp-ula-server" in init_msg["result"]["instructions"]

            ping_resp = client.post(
                f"/messages?session_id={sid}",
                json={"jsonrpc": "2.0", "method": "ping", "id": 99},
            )
            assert ping_resp.status_code == 202
            assert queue.get_nowait() == {"jsonrpc": "2.0", "id": 99, "result": {}}
        finally:
            _SSE_SESSIONS.pop(sid, None)

        # Aktifkan ULA_MCP_TOKEN sementara via monkeypatch
        monkeypatch.setenv("ULA_MCP_TOKEN", "test-ula-token")

        no_tok_sse = client.get("/sse")
        assert no_tok_sse.status_code == 401

        no_tok_call = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
        )
        assert no_tok_call.status_code == 401

        ok_call = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={
                "Authorization": "Bearer test-ula-token",
                "X-User-Email": "asepsafrudin@gmail.com",
            },
        )
        assert ok_call.status_code == 200
        assert ok_call.json()["success"] is True

        # S1-1: placeholder LibreChat yang belum tersubstitusi HARUS ditolak
        # (fail-closed), bukan dianggap pengguna sah.
        placeholder_call = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={
                "Authorization": "Bearer test-ula-token",
                "X-User-Email": "{{LIBRECHAT_USER_EMAIL}}",
            },
        )
        assert placeholder_call.status_code == 403

        # Non-ULA user saat ULA_MCP_TOKEN aktif: tools/list SSE mengembalikan [] secara graceful
        sid_retail = "test-session-retail-graceful"
        q_retail: asyncio.Queue = asyncio.Queue()
        _SSE_SESSIONS[sid_retail] = {"queue": q_retail, "email": "retail@example.com"}
        try:
            list_resp = client.post(
                f"/messages?session_id={sid_retail}",
                json={"jsonrpc": "2.0", "method": "tools/list", "id": 10},
                headers={
                    "Authorization": "Bearer test-ula-token",
                    "X-User-Email": "retail@example.com",
                },
            )
            assert list_resp.status_code == 202
            assert q_retail.get_nowait()["result"]["tools"] == []

            # Namun eksekusi tools/call tetap ditolak 403
            call_resp = client.post(
                f"/messages?session_id={sid_retail}",
                json={
                    "jsonrpc": "2.0",
                    "method": "tools/call",
                    "id": 11,
                    "params": {"name": "ula_discovery_get_status", "arguments": {}},
                },
                headers={
                    "Authorization": "Bearer test-ula-token",
                    "X-User-Email": "retail@example.com",
                },
            )
            assert call_resp.status_code == 403
        finally:
            _SSE_SESSIONS.pop(sid_retail, None)


def test_ula_search_update_and_upload_path_resolution():
    """Memastikan ula_search_intake, ula_update_intake_status, dan resolusi path PDF berjalan."""
    with TestClient(app) as client:
        create_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_register_intake",
                "payload": {
                    "kanal_asal": "FISIK_LOKET",
                    "pengirim": "Bappeda Provinsi Papua Pegunungan",
                    "perihal": "Permohonan Fasilitasi Ranperda Papua RPJMD",
                    "unit_tujuan": "DIT_SUPD_I",
                },
            },
        ).json()
        assert create_res["success"] is True
        intake_id = create_res["data"]["intake_id"]

        search_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_search_intake",
                "payload": {"search": "Ranperda Papua"},
            },
        ).json()
        assert search_res["success"] is True
        assert any(it["intake_id"] == intake_id for it in search_res["data"]["items"])

        update_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_update_intake_status",
                "payload": {
                    "intake_id": intake_id,
                    "status_sync_srikandi": "SYNCED_TO_SRIKANDI",
                    "nomor_agenda_srikandi": "SRK-ULA-2026-088",
                    "catatan_loket": "Selesai sinkronisasi SRIKANDI oleh Haidir",
                },
            },
        ).json()
        assert update_res["success"] is True
        assert update_res["data"]["status_sync_srikandi"] == "SYNCED_TO_SRIKANDI"
        assert update_res["data"]["nomor_agenda_srikandi"] == "SRK-ULA-2026-088"

        # Uji resolusi lampiran_path="latest" membaca PDF nyata terbaru dari storage/librechat/uploads
        from servers.ula.tools.intake_tools import _resolve_upload_path

        resolved = _resolve_upload_path("latest")
        assert resolved.endswith(".pdf")
        assert Path(resolved).is_file()


def test_ula_register_intake_formats_external_and_internal():
    """Uji coba format nomor resi resmi ULA: 0001/L/YYYY (eksternal) dan 0001/{unit}/Bangda/YYYY (internal)."""
    with TestClient(app) as client:
        # 1. Registrasi Berkas Eksternal (Pemda)
        ext_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_register_intake",
                "payload": {
                    "kanal_asal": "FISIK_LOKET",
                    "kategori_berkas": "EKSTERNAL",
                    "pengirim": "Bappeda Provinsi Jawa Barat",
                    "perihal": "Konsultasi Rancangan Perda RTRW Prov Jabar 2026-2046",
                    "unit_tujuan": "DIT_SUPD_II",
                },
            },
        ).json()
        assert ext_res["success"] is True
        ext_data = ext_res["data"]
        assert ext_data["kategori_berkas"] == "EKSTERNAL"
        assert "/L/2026" in ext_data["nomor_resi_sementara"]
        # Harus berupa format 4 digit nomor urut, misal: '0001/L/2026'
        parts = ext_data["nomor_resi_sementara"].split("/")
        assert len(parts) == 3
        assert len(parts[0]) == 4
        assert parts[1] == "L"
        assert parts[2] == "2026"

        # 2. Registrasi Berkas Internal (Nota Dinas antar Direktorat Bangda)
        int_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_register_intake",
                "payload": {
                    "kanal_asal": "FISIK_LOKET",
                    "kategori_berkas": "INTERNAL",
                    "pengirim": "Direktorat SUPD II",
                    "perihal": "Nota Dinas Permohonan Penugasan Narasumber Rapat Fasilitasi",
                    "unit_tujuan": "SEKRETARIAT",
                },
            },
        ).json()
        assert int_res["success"] is True
        int_data = int_res["data"]
        assert int_data["kategori_berkas"] == "INTERNAL"
        assert "/SUPD II/Bangda/2026" in int_data["nomor_resi_sementara"]
        parts_int = int_data["nomor_resi_sementara"].split("/")
        assert len(parts_int) == 4
        assert len(parts_int[0]) == 4
        assert parts_int[1] == "SUPD II"
        assert parts_int[2] == "Bangda"
        assert parts_int[3] == "2026"

        # 3. Uji tool ula_get_register_status
        status_res = client.post(
            "/tools/call",
            json={
                "tool": "ula_get_register_status",
                "payload": {
                    "tahun": 2026,
                    "kategori": "EKSTERNAL",
                },
            },
        ).json()
        assert status_res["success"] is True
        st_data = status_res["data"]
        assert st_data["tahun"] == 2026
        assert len(st_data["buku_register"]) >= 2
        assert st_data["preview_berikutnya"]["kategori"] == "EKSTERNAL"
        assert "/L/2026" in st_data["preview_berikutnya"]["format_berikutnya"]


def _local_ocr_ready() -> bool:
    """Rust oar-ocr (PP-OCRv5) atau biner tesseract + data bahasa ind & eng tersedia.

    Runner CI tidak memasang model oar-ocr maupun tesseract/tessdata `ind`,
    sehingga tes auto-OCR harus dilaporkan SKIP beralasan alih-alih gagal (TASK-348 Fase C).
    """
    try:
        from shared import ocr_worker

        if ocr_worker.is_oar_worker_available():
            return True
    except Exception:  # noqa: BLE001
        pass

    if not shutil.which("tesseract"):
        return False
    try:
        out = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20
        ).stdout
    except Exception:  # noqa: BLE001
        return False
    langs = {line.strip() for line in out.splitlines() if line.strip()}
    return {"ind", "eng"}.issubset(langs)


@pytest.mark.skipif(
    not _local_ocr_ready(),
    reason="butuh oar-ocr atau tesseract + data bahasa ind & eng untuk auto-OCR (tidak tersedia di runner CI)",
)
def test_scanned_pdf_auto_ocr_preview_and_archive():
    """
    Simulasi berkas fisik hasil mesin scanner (PDF raster murni tanpa font/teks):
    1. Mode preview_only=True harus menjalankan Auto-OCR dan mengenali metadata surat.
    2. Mode preview_only=False harus mengarsipkan berkas ke storage/ula_discovery/attachments.
    """
    from PIL import Image, ImageDraw, ImageFont

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        scanned_pdf_path = Path(tmp.name)

    try:
        # 1. Buat citra bitmap layaknya hasil mesin scanner (tanpa layer teks PDF)
        img = Image.new("RGB", (1200, 900), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
        except Exception:
            font = ImageFont.load_default()

        lines = [
            "PEMERINTAH PROVINSI JAWA TENGAH",
            "BADAN PERENCANAAN PEMBANGUNAN DAERAH",
            "",
            "Nomor : 050/4421/Bappeda-Jtg",
            "Sifat : PENTING",
            "Lampiran : 1 (Satu) Berkas",
            "Perihal : Konsultasi Evaluasi Ranperda RPJPD Tahun 2025-2045",
            "",
            "Semarang, 17 November 2026",
            "Kepada Yth. Direktur SUPD II Ditjen Bina Pembangunan Daerah",
        ]
        y_pos = 60
        for line in lines:
            draw.text((80, y_pos), line, fill=(0, 0, 0), font=font)
            y_pos += 48

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_png:
            png_path = Path(tmp_png.name)
        img.save(str(png_path), "PNG")

        # Masukkan PNG ke dalam PDF murni sebagai gambar raster (0 font di PDF)
        doc = fitz.open()
        page = doc.new_page(width=600, height=450)
        page.insert_image(fitz.Rect(0, 0, 600, 450), filename=str(png_path))
        doc.save(str(scanned_pdf_path))
        doc.close()
        png_path.unlink(missing_ok=True)

        with TestClient(app) as client:
            # Langkah A: Uji Preview Mode (preview_only=True)
            preview_resp = client.post(
                "/tools/call",
                json={
                    "tool": "ula_register_intake",
                    "payload": {
                        "kanal_asal": "FISIK_LOKET",
                        "pengirim": "-",
                        "perihal": "-",
                        "lampiran_path": str(scanned_pdf_path),
                        "preview_only": True,
                    },
                },
            ).json()
            assert preview_resp["success"] is True
            prev_data = preview_resp["data"]
            assert prev_data["mode"] == "PREVIEW_ONLY"
            assert prev_data["butuh_konfirmasi_operator"] is True
            assert prev_data["metadata_terekstrak"]["is_scanned_pdf"] is True
            assert "ocr_" in prev_data["metadata_terekstrak"]["method"]
            assert "JAWA TENGAH" in prev_data["pengirim"].upper()
            assert "RPJPD" in prev_data["perihal"].upper()
            assert prev_data["sifat_surat"] == "PENTING"
            assert prev_data["unit_tujuan"] == "DIT_SUPD_II"

            # Langkah B: Uji Finalisasi Registrasi (preview_only=False)
            reg_resp = client.post(
                "/tools/call",
                json={
                    "tool": "ula_register_intake",
                    "payload": {
                        "kanal_asal": "FISIK_LOKET",
                        "pengirim": prev_data["pengirim"],
                        "perihal": prev_data["perihal"],
                        "sifat_surat": prev_data["sifat_surat"],
                        "unit_tujuan": prev_data["unit_tujuan"],
                        "lampiran_path": str(scanned_pdf_path),
                        "preview_only": False,
                    },
                },
            ).json()
            assert reg_resp["success"] is True
            reg_data = reg_resp["data"]
            assert "ULA-INTAKE-" in reg_data["intake_id"]
            assert "/L/2026" in reg_data["nomor_resi_sementara"]
            # Pastikan berkas telah diarsipkan ke folder permanen storage/ula_discovery/attachments
            archived_file = Path(reg_data["lampiran_path"])
            assert archived_file.is_file()
            assert "ula_discovery/attachments" in str(archived_file)
            assert reg_data["metadata_terekstrak"]["archive_info"]["success"] is True
    finally:
        scanned_pdf_path.unlink(missing_ok=True)


def test_supabase_storage_and_table_sync_mocked(monkeypatch):
    """Memastikan push_intake_to_supabase mengunggah file PDF ke Supabase Storage Bucket dan mengirim URI ke tabel."""
    import asyncio
    import httpx
    from servers.ula.tools import supabase_client

    monkeypatch.setattr(supabase_client, "get_supabase_config", lambda: ("https://mock.supabase.co", "mock-secret-key"))
    monkeypatch.setattr(supabase_client, "_BUCKET_VERIFIED", False)

    calls: list[tuple[str, str]] = []

    class DummyResp:
        def __init__(self, status_code: int, text: str = "{}"):
            self.status_code = status_code
            self.text = text

        def json(self):
            return {}

    class DummyAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url: str, **kwargs):
            calls.append(("GET", url))
            return DummyResp(200)

        async def post(self, url: str, **kwargs):
            calls.append(("POST", url))
            return DummyResp(201)

    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(b"%PDF-1.4 dummy scan content")
        pdf_path = Path(tmp.name)

    try:
        intake_payload = {
            "intake_id": "ULA-INTAKE-20261117-MOCK01",
            "nomor_resi_sementara": "0099/L/2026",
            "waktu_registrasi_utc": "2026-11-17T08:00:00+00:00",
            "kanal_asal": "FISIK_LOKET",
            "pengirim": "Bappeda Prov Bali",
            "perihal": "Uji Coba Upload Supabase Storage",
            "sifat_surat": "PENTING",
            "unit_tujuan": "DIT_SUPD_II",
            "lampiran_path": str(pdf_path),
            "metadata_terekstrak": {},
            "status_sync_srikandi": "PENDING_SRIKANDI_UPLOAD",
        }
        ok = asyncio.run(supabase_client.push_intake_to_supabase(intake_payload))
        assert ok is True
        # Harus memanggil endpoint Storage Bucket dan endpoint REST ula_intake_records
        assert any("/storage/v1/object/ula-attachments/" in url for _, url in calls)
        assert any("/rest/v1/ula_intake_records" in url for _, url in calls)
    finally:
        pdf_path.unlink(missing_ok=True)


def test_verbatim_geometric_sorting_and_lembar_disposisi():
    """
    Memastikan transformasi fisik-ke-digital bertumpu pada verbatim sumber:
    1. Urutan koordinat geometris (y0, x0) menempatkan footer kantor di bawah meskipun ditulis duluan di stream PDF.
    2. Menghasilkan source_sha256, verbatim_retention_pct 100%, verbatim_markdown, dan file .verbatim.md.
    3. Mengenali arketipe LEMBAR_DISPOSISI secara akurat.
    """
    from servers.ula.tools.pdf_extractor import extract_pdf_and_parse_metadata

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        ccm_pdf_path = Path(tmp.name)

    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        # Sengaja tulis footer kantor (y=780) LEBIH DULU di dalam stream PDF seperti scanner Samsung
        page.insert_text(
            fitz.Point(50, 780),
            "Office: Kementerian Kesehatan RI, Gedung D Lantai 3\nE-mail: sekretariat.ccm@gmail.com",
            fontsize=10,
        )
        # Tulis kop surat sebenarnya di bagian atas halaman (y=60)
        page.insert_text(
            fitz.Point(50, 60),
            "Komite Koordinasi Penanggulangan AIDS Tuberkulosis dan Malaria di Indonesia\n"
            "Country Coordinating Mechanism\n"
            "Jakarta, 5 November 2026\n"
            "No\n: 475/CCM /SEC/X I/2026\n"
            "Perihal : Perwakilan Kementerian Dalam Negeri di CCM Indonesia untuk periode 2027-2029\n\n"
            "Yang terhormat\n"
            "Dr. Ir. Restuardy Daud, M.Sc., CGRE.\n"
            "Direktur Jenderal Bina Pembangunan Daerah\n\n"
            "Bersama ini kami menyampaikan terima kasih atas dukungan Direktorat SUPD III.\n\n"
            "Prof. Asnawi Abdullah, PhD\n"
            "Ketua Country Coordinating Mechanism Indonesia",
            fontsize=11,
        )
        doc.save(str(ccm_pdf_path))
        doc.close()

        res = extract_pdf_and_parse_metadata(ccm_pdf_path)
        assert res["success"] is True
        assert len(res["source_sha256"]) == 64
        assert res["verbatim_retention_pct"] == 100.0
        heur = res["metadata_heuristics"]
        assert heur["arketipe_dokumen"] == "SURAT_DINAS_MASUK"
        assert heur["nomor_surat"] == "475/CCM/SEC/XI/2026"
        assert "sekretariat.ccm@gmail.com" not in heur["pengirim_terdeteksi"]
        assert "Komite Koordinasi Penanggulangan AIDS" in heur["pengirim_terdeteksi"]
        assert heur["perihal"] == "Perwakilan Kementerian Dalam Negeri di CCM Indonesia untuk periode 2027-2029"
        assert "Yang terhormat" not in heur["perihal"]
        assert "Prof. Asnawi Abdullah" in heur["penandatangan"]
        assert heur["unit_tujuan_terdeteksi"] == "DIT_SUPD_III"
    finally:
        ccm_pdf_path.unlink(missing_ok=True)

    # Uji Arketipe LEMBAR_DISPOSISI
    disposisi_text = (
        "KEMENTERIAN DALAM NEGERI\n"
        "DIREKTUR JENDERAL BINA PEMBANGUNAN DAERAH\n"
        "LEMBAR DISPOSISI\n"
        "Surat dari : Kementerian KKP\n"
        "Diterima tgl. : 16 Sep 2026\n"
        "No. Agenda : 1463/L\n"
        "No. Surat :\nB.754/DJPDSPKP.2/PDS.120/IX/2026\n"
        "Tgl. Surat : 14 Sep 2026\n"
        "Hal : Permohonan masukan atas rancangan perpres SLIN\n"
        "Diteruskan kepada Yth. Sdr. :\n"
    )
    disp_meta = parse_letter_metadata_from_text(disposisi_text)
    assert disp_meta["arketipe_dokumen"] == "LEMBAR_DISPOSISI"
    assert disp_meta["pengirim_terdeteksi"] == "Kementerian KKP"
    assert disp_meta["nomor_agenda_disposisi"] == "1463/L"
    assert disp_meta["nomor_surat"] == "B.754/DJPDSPKP.2/PDS.120/IX/2026"
    assert disp_meta["tanggal_surat"] == "14 Sep 2026"
    assert disp_meta["perihal"] == "Permohonan masukan atas rancangan perpres SLIN"


def test_ula_search_archive_mocked(monkeypatch):
    """Pencarian arsip ULA di Supabase mengembalikan gdrive_url dan metadata terstruktur."""
    from servers.ula.tools import archive_tools

    async def _fake_search(**kwargs):
        return {
            "success": True,
            "source": "supabase_cloud",
            "table": "ula_archive_correspondence",
            "total": 1,
            "limit": kwargs.get("limit", 10),
            "offset": kwargs.get("offset", 0),
            "items": [
                {
                    "doc_id": "2024:0339-L - Agenda ULABangda.pdf",
                    "tahun": 2024,
                    "no_surat": "S-484/DPUPR-3.2/II/2024",
                    "hal": "Evaluasi rancangan Perda RTRW",
                    "gdrive_url": "https://drive.google.com/file/d/1tTmUZ_f_TdDKBiXiOKfQia7g9Kqc0S3T/view",
                }
            ],
        }

    with TestClient(app) as client:
        monkeypatch.setattr(archive_tools, "search_cloud_archive", _fake_search)
        resp = client.post(
            "/tools/call",
            json={"tool": "ula_search_archive", "payload": {"query": "RTRW", "limit": 5}},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["total"] == 1
        assert "drive.google.com" in body["data"]["items"][0]["gdrive_url"]


def test_supabase_realtime_payload_sync():
    """Event postgres_changes dari Supabase Realtime harus sinkron ke SQLite lokal."""
    from servers.ula.tools.db import get_single_intake
    from servers.ula.tools.supabase_realtime import handle_postgres_change_payload

    ins = handle_postgres_change_payload(
        {
            "data": {
                "table": "ula_intake_records",
                "type": "INSERT",
                "record": {
                    "intake_id": "ULA-RT-TEST-001",
                    "nomor_resi_sementara": "9999/L/2026",
                    "kanal_asal": "WHATSAPP",
                    "pengirim": "Pemprov Uji Realtime",
                    "perihal": "Sinkronisasi Realtime",
                    "unit_tujuan": "SETDITJEN",
                    "status_sync_srikandi": "PENDING_SRIKANDI_UPLOAD",
                },
            }
        }
    )
    assert ins["applied"] is True
    row = get_single_intake("ULA-RT-TEST-001")
    assert row is not None
    assert row["pengirim"] == "Pemprov Uji Realtime"

    upd = handle_postgres_change_payload(
        {
            "data": {
                "table": "ula_intake_records",
                "type": "UPDATE",
                "record": {
                    "intake_id": "ULA-RT-TEST-001",
                    "status_sync_srikandi": "SYNCED_TO_SRIKANDI",
                    "nomor_agenda_srikandi": "AGD-2026-99",
                },
            }
        }
    )
    assert upd["applied"] is True
    row_upd = get_single_intake("ULA-RT-TEST-001")
    assert row_upd is not None
    assert row_upd["status_sync_srikandi"] == "SYNCED_TO_SRIKANDI"
    assert row_upd["nomor_agenda_srikandi"] == "AGD-2026-99"

    arc = handle_postgres_change_payload(
        {
            "data": {
                "table": "ula_archive_correspondence",
                "type": "INSERT",
                "record": {"doc_id": "2026:0001-L.pdf"},
            }
        }
    )
    assert arc["applied"] is True
    assert arc["id"] == "2026:0001-L.pdf"

    dlt = handle_postgres_change_payload(
        {
            "data": {
                "table": "ula_intake_records",
                "type": "DELETE",
                "old_record": {"intake_id": "ULA-RT-TEST-001"},
            }
        }
    )
    assert dlt["applied"] is True
    assert get_single_intake("ULA-RT-TEST-001") is None






def test_parse_archive_date_and_srikandi_date_filter(tmp_path):
    """Pastikan parse_archive_date & filter date_from/days_back pada search_srikandi_archive akurat."""
    import asyncio
    from datetime import date
    import sqlite3
    from servers.ula.tools.srikandi_archive import (
        parse_archive_date,
        resolve_date_from,
        search_srikandi_archive,
    )

    assert parse_archive_date("Senin, 14 Desember 2026 pukul 11:42") == date(2026, 12, 14)
    assert parse_archive_date("2026-12-10T08:00:00") == date(2026, 12, 10)
    assert parse_archive_date("14/12/2026") == date(2026, 12, 14)
    assert resolve_date_from(None, 5, today=date(2026, 12, 18)) == date(2026, 12, 13)

    db_file = tmp_path / "srikandi_test.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            """
            CREATE TABLE srikandi_surat (
                id INTEGER PRIMARY KEY,
                profile_id TEXT,
                module_source TEXT,
                nomor_naskah TEXT,
                tanggal_naskah TEXT,
                tanggal_diterima TEXT,
                tanggal_surat TEXT,
                pengirim TEXT,
                penerima TEXT,
                perihal TEXT,
                sifat_naskah TEXT,
                status_disposisi TEXT,
                isi_ringkas TEXT,
                local_file_path TEXT,
                detail_url TEXT,
                detail_metadata TEXT,
                verifikator_json TEXT,
                penandatangan_json TEXT,
                linimasa_json TEXT,
                lampiran_urls TEXT,
                raw_text TEXT,
                scraped_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE srikandi_lampiran (
                id INTEGER PRIMARY KEY,
                nomor_naskah TEXT,
                filename TEXT,
                file_type TEXT,
                file_size INTEGER,
                local_path TEXT,
                download_url TEXT,
                downloaded_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE srikandi_vector_index (
                id INTEGER PRIMARY KEY,
                nomor_naskah TEXT,
                perihal TEXT,
                tanggal_naskah TEXT,
                pengirim TEXT,
                filename TEXT,
                local_path TEXT,
                chunk_index INTEGER,
                chunk_text TEXT
            )
            """
        )
        conn.execute(
            "INSERT INTO srikandi_surat (id, module_source, nomor_naskah, tanggal_naskah, pengirim, perihal) VALUES (1, 'verifikasi_naskah', '600.9/100/SUPDII', 'Rabu, 25 November 2026', 'Direktur SUPD II', 'Surat Lama')"
        )
        conn.execute(
            "INSERT INTO srikandi_surat (id, module_source, nomor_naskah, tanggal_naskah, pengirim, perihal) VALUES (2, 'verifikasi_naskah', '600.9/259/SUPDII', 'Senin, 14 Desember 2026', 'Direktur SUPD II', 'Surat Baru')"
        )

    res = asyncio.run(
        search_srikandi_archive(query="SUPD II", date_from="2026-12-13", db_path=db_file)
    )
    assert res["success"] is True
    assert res["date_from_applied"] == "2026-12-13"
    assert res["total"] == 1
    assert res["items"][0]["nomor_naskah"] == "600.9/259/SUPDII"
