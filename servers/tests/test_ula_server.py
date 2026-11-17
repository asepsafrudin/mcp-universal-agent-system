"""
Unit dan integration tests untuk Modular MCP ULA Server (port 8018) - Fase 2.
"""
from __future__ import annotations

from pathlib import Path
import tempfile

from fastapi.testclient import TestClient
import fitz

from servers.ula.main import app
from servers.ula.tools.path_guard import is_safe_path
from servers.ula.tools.pdf_extractor import parse_letter_metadata_from_text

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


def test_ula_track_disposisi_sla_real_db():
    """Pemantauan SLA harus membaca dari database intake SQLite WAL."""
    with TestClient(app) as client:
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
    assert is_safe_path("/home/aseps/MCP/storage/surat.pdf") is True
    assert is_safe_path("/etc/passwd") is False
    assert is_safe_path("/home/aseps/MCP/config/env/.env.workspace") is False
    assert is_safe_path("/home/aseps/MCP/.git/config") is False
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

        # Placeholder LibreChat yang belum tersubstitusi tidak boleh memicu 403 saat Bearer valid
        placeholder_call = client.post(
            "/tools/call",
            json={"tool": "ula_discovery_get_status", "payload": {}},
            headers={
                "Authorization": "Bearer test-ula-token",
                "X-User-Email": "{{LIBRECHAT_USER_EMAIL}}",
            },
        )
        assert placeholder_call.status_code == 200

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
