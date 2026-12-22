"""
Unit dan integration tests untuk MCP Office Server (port 8017).
"""
from __future__ import annotations

from pathlib import Path

import pathlib

import pytest

from fastapi.testclient import TestClient

from servers import capability_guard, identity_rbac
from servers.office.main import app
from servers.office.tools.naskah_dinas_tools import check_redaksional
from servers.office.tools.path_guard import is_safe_path

# TASK-349 Fase F: `config/local` (0 berkas tracked) memuat data referensi
# naskah/taksonomi/preseden/slide; tanpa itu hasil tool kosong.
_CONFIG_LOCAL = Path(__file__).resolve().parents[2] / "config" / "local"
_butuh_config_local = pytest.mark.skipif(
    not _CONFIG_LOCAL.is_dir() or not any(_CONFIG_LOCAL.iterdir()),
    reason="butuh data config/local (tidak di-commit) — TASK-349 Fase F",
)


# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])


@pytest.fixture(autouse=True)
def _grant_full_office_capabilities(monkeypatch):
    """Test fungsional office berjalan sebagai SUPERADMIN.

    Kontrak RBAC/capability diuji terpisah di ``test_rbac_ltm_plan.py``; fixture ini
    mencegah test fungsional bergantung pada isi PostgreSQL.
    """
    monkeypatch.setattr(
        capability_guard,
        "capabilities_for_email",
        lambda _email, **_kwargs: identity_rbac.ROLE_CAPABILITIES[
            identity_rbac.FunctionalRole.SUPERADMIN
        ],
    )

EXPECTED_OFFICE_TOOLS = {
    "read_docx",
    "docx_inspect",
    "docx_diff",
    "pdf_geometry",
    "write_docx",
    "render_docx_template",
    "convert_to_pdf",
    "read_xlsx",
    "extract_text_pdf",
    "validate_naskah_dinas_text",
    "compose_naskah_dinas_skeleton",
    "generate_nota_dinas",
    "generate_surat_dinas",
    "draft_naskah_canvas",
    "lookup_struktur_bangda",
    "lookup_kode_klasifikasi_surat",
    "allocate_nomor_puu",
    "query_register_puu",
    "preview_nota_dinas_markdown",
    "lookup_taksonomi_nota_dinas",
    "query_preseden_naskah_dinas",
    "compress_pdf",
    "read_slide_catalog_resource",
    "search_slide_assets",
    "validate_slide_density",
    "verify_slide_numbers",
    "compile_deck_outline",
    "render_visual_block",
    "compose_briefing_canvas",
    "mutate_visual_canvas",
    "display_interactive_form",
    "validate_lkjip_document",
    "audit_mr_consistency",
    "audit_fraud_risk_workbook",
}


def test_health_and_tools_discovery():
    """Memastikan server office menemukan seluruh 12 tool tanpa leak namespace."""
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["server"] == "office"
        assert set(body["tools"]) == EXPECTED_OFFICE_TOOLS

        tools_resp = client.get("/tools")
        assert tools_resp.status_code == 200
        assert tools_resp.json()["count"] == len(EXPECTED_OFFICE_TOOLS)


def test_sitasi_statutori_bukan_kurung_terlarang() -> None:
    """Kurung pada sitasi resmi (ayat/huruf/angka) tidak boleh dilaporkan."""
    violations = check_redaksional(
        points=[
            "Penyiapan data dukung berpedoman pada Pasal 8 ayat (3) peraturan menteri tersebut.",
            "Ketentuan huruf (a) dan angka (2) telah disesuaikan pada lampiran.",
        ]
    )
    assert not any("kurung" in v for v in violations), violations


def test_kurung_penjelas_tetap_ditolak() -> None:
    violations = check_redaksional(points=["Kegiatan (internal) dilaksanakan pada Desember."])
    assert any("kurung" in v for v in violations)


def test_angka_berganda_dalam_kurung_tetap_ditolak() -> None:
    violations = check_redaksional(points=["Rapat dilaksanakan dalam 2 (dua) tahap."])
    assert any("kurung" in v for v in violations)


def test_redaksional_validator_catches_violations():
    """Validator harus menolak sapaan, kalimat dalam kurung, pola Judul: Isi, istilah asing, dan frasa mendikte."""
    violations = check_redaksional(
        hal="Penyampaian Konsep (Draft) Terkait Core Business",
        opening="Dengan hormat kami sampaikan kepada Bapak Sekretaris Ditjen.",
        points=[
            "Kewenangan: Penerbitan surat edaran ini sesuai aturan.",
            "Disarankan kepada Sekretaris Direktorat Jenderal untuk menandatangani naskah.",
        ],
    )
    assert len(violations) == 5
    assert any("kurung" in v for v in violations)
    assert any("bahasa asing" in v for v in violations)
    assert any("sapaan" in v for v in violations)
    assert any("Judul: Penjelasan" in v for v in violations)
    assert any("mendikte" in v for v in violations)

    clean = check_redaksional(
        hal="Penyampaian Hasil Pencermatan Draf Surat Edaran Menteri Dalam Negeri",
        opening="Menindaklanjuti disposisi Sekretaris Ditjen, dilaporkan hal sebagai berikut:",
        points=[
            "Substansi Perundang-undangan berkoordinasi dengan Subdirektorat Kesehatan telah mencermati draf dimaksud."
        ],
        closing_request="Berkenan dengan hal tersebut, disampaikan konsep dimaksud untuk mohon perkenan tanda tangan.",
        closing="Demikian dilaporkan, mohon arahan Sekretaris Ditjen lebih lanjut.",
    )
    assert clean == []


def test_redaksional_validator_catches_spacing_and_typos():
    """Validator harus mendeteksi spasi sebelum titik dua dan ejaan tidak baku naskah dinas."""
    violations = check_redaksional(
        opening="Tim mempunyai tugas sebagi berikut :",
        points=[
            "Undang-undang Nomor 1 Tahun 2004 disampaikan kepada Eselon 1.",
        ],
        closing="Apabila dikemudian hari terdapat kekeliruan akan diperbaiki.",
    )
    assert any("titik dua" in v for v in violations)
    assert any("sebagi" in v for v in violations)
    assert any("Undang-undang" in v for v in violations)
    assert any("Eselon 1" in v for v in violations)
    assert any("dikemudian" in v for v in violations)


def test_path_guard_rejects_system_and_relative_paths():
    assert is_safe_path(_REPO + "/storage/naskah_dinas_output/test.docx")
    assert is_safe_path("/tmp/test_office.docx")
    assert not is_safe_path("relative/path.docx")
    assert not is_safe_path("/etc/passwd")
    assert not is_safe_path("/root/secret.docx")


@_butuh_config_local
def test_generate_nota_dinas_tier1_and_tier2(tmp_path):
    """Menguji pembuatan Nota Dinas Tier 1 dan Tier 2 melalui endpoint /tools/call."""
    out1 = str(tmp_path / "tier1_test.docx")
    out2 = str(tmp_path / "tier2_test.docx")

    with TestClient(app) as client:
        r1 = client.post(
            "/tools/call",
            json={
                "tool": "generate_nota_dinas",
                "payload": {
                    "tier": 1,
                    "tanggal": "12 November 2026",
                    "nomor": "100.4.4.1/001/PUU",
                    "hal": "Penyampaian Hasil Pencermatan Draf Surat Edaran",
                    "opening": "Menindaklanjuti disposisi Sekretaris Ditjen, dengan ini dilaporkan:",
                    "points": [
                        "Pengaturan larangan rokok elektrik disusun dalam bentuk Surat Edaran Menteri Dalam Negeri.",
                        "Substansi Perundang-undangan berkoordinasi dengan Subdirektorat Kesehatan telah mencermati draf dimaksud.",
                    ],
                    "closing_request": "Berkenan dengan hal tersebut, disampaikan konsep Nota Dinas Sekretaris Ditjen.",
                    "closing": "Demikian dilaporkan, mohon arahan Sekretaris Ditjen lebih lanjut.",
                    "output_path": out1,
                },
            },
        )
        assert r1.status_code == 200
        assert r1.json()["success"] is True
        assert pathlib.Path(out1).is_file()

        r2 = client.post(
            "/tools/call",
            json={
                "tool": "generate_nota_dinas",
                "payload": {
                    "tier": 2,
                    "tanggal": "12 November 2026",
                    "nomor": "100.4.2/001/Set/Bangda",
                    "hal": "Penyampaian Hasil Pencermatan Draf Surat Edaran",
                    "opening": "Menindaklanjuti arahan Direktur Jenderal, dengan hormat dilaporkan:",
                    "points": [
                        "Surat Edaran dimaksud bertujuan mewujudkan lingkungan kerja pemerintahan yang sehat.",
                        "Sekretariat Direktorat Jenderal telah memverifikasi kesesuaian dasar hukum dan tata naskah dinas.",
                    ],
                    "closing_request": "Mohon perkenan Direktur Jenderal untuk menandatangani surat pengantar.",
                    "closing": "Demikian dilaporkan dan mohon arahan Direktur Jenderal lebih lanjut.",
                    "output_path": out2,
                },
            },
        )
        assert r2.status_code == 200
        assert r2.json()["success"] is True
        assert pathlib.Path(out2).is_file()


@_butuh_config_local
def test_generate_surat_dinas_tier3_and_strict_guard(tmp_path):
    """Menguji pembuatan Surat Dinas Tier 3 dan penolakan strict guardrail."""
    out3 = str(tmp_path / "tier3_test.docx")
    with TestClient(app) as client:
        bad = client.post(
            "/tools/call",
            json={
                "tool": "generate_surat_dinas",
                "payload": {
                    "tanggal": "12 November 2026",
                    "nomor": "400.5.2/001/Bangda",
                    "hal": "Penyampaian Draf Surat Edaran",
                    "tujuan": "Kepala Biro Hukum Kementerian Dalam Negeri",
                    "paragraphs": [
                        "Kepada Bapak Kepala Biro Hukum disampaikan hal berikut.",
                        "Terlampir disampaikan draf dimaksud.",
                        "Demikian disampaikan, terima kasih.",
                    ],
                    "output_path": out3,
                },
            },
        )
        assert bad.status_code == 200
        assert bad.json()["success"] is False
        assert bad.json()["error_code"] == "redaksional_violation"

        good = client.post(
            "/tools/call",
            json={
                "tool": "generate_surat_dinas",
                "payload": {
                    "tanggal": "12 November 2026",
                    "nomor": "400.5.2/001/Bangda",
                    "hal": "Penyampaian Draf Surat Edaran Menteri Dalam Negeri",
                    "tujuan": "Kepala Biro Hukum Kementerian Dalam Negeri",
                    "paragraphs": [
                        "Dalam rangka mewujudkan lingkungan kerja yang sehat, diperlukan langkah terarah.",
                        "Sehubungan dengan hal tersebut, terlampir disampaikan Draf Surat Edaran dimaksud.",
                        "Demikian disampaikan, atas perhatian dan kerja samanya, diucapkan terima kasih.",
                    ],
                    "output_path": out3,
                },
            },
        )
        assert good.status_code == 200
        assert good.json()["success"] is True
        assert pathlib.Path(out3).is_file()


def test_office_server_has_no_legal_imports():
    """Memastikan batas tegas domain: servers/office tidak mengimpor modul legal."""
    import ast

    office_dir = pathlib.Path(__file__).resolve().parents[1] / "office"
    for py_file in office_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "legal" not in alias.name.lower(), f"Boundary leak in {py_file}: {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert "legal" not in node.module.lower(), f"Boundary leak in {py_file}: {node.module}"


def test_compose_skeleton_and_anti_duplication():
    """Menguji algoritma komposisi kerangka kalimat dan deteksi duplikasi Tier 1 vs Tier 2."""
    with TestClient(app) as client:
        r1 = client.post(
            "/tools/call",
            json={
                "tool": "compose_naskah_dinas_skeleton",
                "payload": {
                    "tier": 1,
                    "trigger_type": "disposisi",
                    "trigger_ref": "disposisi Sekretaris Ditjen tanggal 12 November 2026",
                    "objek_naskah": "Draf Surat Edaran Menteri Dalam Negeri tentang Larangan Penggunaan Rokok Elektrik",
                    "subdit_pengusul": "Subdirektorat Kesehatan Direktorat SUPD III",
                },
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()["data"]
        assert d1["opening"].startswith("Menindaklanjuti")
        assert "Subdirektorat Kesehatan Direktorat SUPD III" in d1["recommended_coordination_point"]
        assert "Sekretaris Ditjen" in d1["closing"]

        r_dup = client.post(
            "/tools/call",
            json={
                "tool": "validate_naskah_dinas_text",
                "payload": {
                    "points": [d1["recommended_coordination_point"]],
                    "prior_tier_points": [d1["recommended_coordination_point"]],
                },
            },
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["data"]["valid"] is False
        assert any("terlalu mirip" in v for v in r_dup.json()["data"]["violations"])


@_butuh_config_local
def test_reference_lookup_tools():
    """Menguji lookup struktur organisasi resmi dan kode klasifikasi surat."""
    with TestClient(app) as client:
        r_org = client.post(
            "/tools/call",
            json={"tool": "lookup_struktur_bangda", "payload": {"query": "SUPD_III"}},
        )
        assert r_org.status_code == 200
        org_data = r_org.json()["data"]
        assert org_data["count"] >= 1
        assert org_data["matches"][0]["id"] == "SUPD_III"

        r_kode = client.post(
            "/tools/call",
            json={"tool": "lookup_kode_klasifikasi_surat", "payload": {"query": "kesehatan"}},
        )
        assert r_kode.status_code == 200
        kode_data = r_kode.json()["data"]
        assert kode_data["count"] >= 1
        assert kode_data["matches"][0]["kode"] == "400.5.2"


def test_mcp_initialize_and_file_download_guard():
    """Menguji handshake MCP initialize serta guard endpoint unduhan /files/{filename}."""
    with TestClient(app) as client:
        init_resp = client.post(
            "/messages/",
            json={"jsonrpc": "2.0", "id": 99, "method": "initialize", "params": {}},
        )
        assert init_resp.status_code == 200
        init_result = init_resp.json()["result"]
        assert init_result["serverInfo"]["name"] == "mcp-office-server"
        assert "download_url" in init_result.get("instructions", "")

        notif_resp = client.post(
            "/messages/",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert notif_resp.status_code == 202

        list_resp = client.post(
            "/messages/",
            json={"jsonrpc": "2.0", "id": 100, "method": "tools/list", "params": {}},
        )
        assert list_resp.status_code == 200
        tools = list_resp.json()["result"]["tools"]
        assert len(tools) == len(EXPECTED_OFFICE_TOOLS)
        assert all(t["inputSchema"]["type"] == "object" for t in tools)
        for tool in tools:
            for prop in tool["inputSchema"]["properties"].values():
                if prop.get("type") == "array":
                    assert "items" in prop

        bad_dl = client.get("/files/..%2F..%2Fetc%2Fpasswd")
        assert bad_dl.status_code in (400, 404)

        missing_dl = client.get("/files/tidak_ada.docx")
        assert missing_dl.status_code == 404


def test_signed_download_url_verification(monkeypatch):
    """Menguji pembuatan dan verifikasi HMAC signed URL untuk /office-files/{filename}."""
    from urllib.parse import parse_qs, urlparse
    from servers.office.tools.download_signer import OUTPUT_DIR, build_signed_download_url

    monkeypatch.setenv("OFFICE_DOWNLOAD_SECRET", "test-secret-key")
    monkeypatch.setenv("OFFICE_PUBLIC_BASE_URL", "https://satria.supd2.net/office-files")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dummy = OUTPUT_DIR / "_test_signed_dl.docx"
    dummy.write_bytes(b"PK\x03\x04dummy")
    try:
        url = build_signed_download_url(dummy, ttl_seconds=60)
        assert url is not None and url.startswith("https://satria.supd2.net/office-files/_test_signed_dl.docx?")
        qs = parse_qs(urlparse(url).query)
        exp = qs["exp"][0]
        sig = qs["sig"][0]

        with TestClient(app) as client:
            ok = client.get(f"/office-files/{dummy.name}?exp={exp}&sig={sig}")
            assert ok.status_code == 200
            assert ok.content == b"PK\x03\x04dummy"

            no_sig = client.get(f"/office-files/{dummy.name}")
            assert no_sig.status_code == 403

            bad_sig = client.get(f"/office-files/{dummy.name}?exp={exp}&sig=deadbeef")
            assert bad_sig.status_code == 403

            expired = client.get(f"/office-files/{dummy.name}?exp=1000&sig={sig}")
            assert expired.status_code == 403
    finally:
        dummy.unlink(missing_ok=True)


def test_mcp_bearer_auth_guard(monkeypatch):
    """Menguji penegakan Bearer token pada /messages/ saat OFFICE_MCP_TOKEN aktif."""
    monkeypatch.setenv("OFFICE_MCP_TOKEN", "unit-test-bearer-token")
    with TestClient(app) as client:
        unauth = client.post(
            "/messages/",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert unauth.status_code == 401

        wrong = client.post(
            "/messages/",
            headers={"Authorization": "Bearer wrong-token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert wrong.status_code == 401

        ok = client.post(
            "/messages/",
            headers={"Authorization": "Bearer unit-test-bearer-token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert ok.status_code == 200
        assert len(ok.json()["result"]["tools"]) == len(EXPECTED_OFFICE_TOOLS)


def test_office_stdio_runner():
    """Menguji subprocess stdio runner (scripts/ops/run_mcp_office_stdio.py) untuk integrasi Antigravity."""
    import json
    import subprocess
    import sys

    script_path = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ops" / "run_mcp_office_stdio.py"
    assert script_path.is_file()

    proc = subprocess.Popen(
        [sys.executable, str(script_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        # Handshake initialize
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-antigravity", "version": "1.0"},
            },
        }
        proc.stdin.write(json.dumps(init_req) + "\n")
        proc.stdin.flush()
        init_raw = proc.stdout.readline()
        if not init_raw:
            # TASK-349 Fase F: sertakan stderr/returncode agar kegagalan startup terlihat.
            try:
                sisa_err = proc.stderr.read() if proc.stderr else ""
            except Exception:  # pragma: no cover - defensif
                sisa_err = "<stderr tidak terbaca>"
            raise AssertionError(
                "Tidak ada balasan initialize dari stdio runner "
                f"(returncode={proc.poll()}, stderr={sisa_err[-800:]!r})"
            )
        init_resp = json.loads(init_raw)
        assert init_resp.get("result", {}).get("serverInfo", {}).get("name") == "mcp-office-server"

        # List tools
        tools_req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        proc.stdin.write(json.dumps(tools_req) + "\n")
        proc.stdin.flush()
        tools_raw = proc.stdout.readline()
        assert tools_raw, "Tidak ada balasan tools/list dari stdio runner"
        tools_resp = json.loads(tools_raw)
        tool_names = {t["name"] for t in tools_resp.get("result", {}).get("tools", [])}
        assert tool_names == EXPECTED_OFFICE_TOOLS
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_preview_nota_dinas_markdown():
    """Menguji tool preview_nota_dinas_markdown beserta linting dan opsi alternatif."""
    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            json={
                "tool": "preview_nota_dinas_markdown",
                "payload": {
                    "tier": 1,
                    "hal": "Penyampaian Hasil Pengkajian Rancangan Regulasi",
                    "opening": "Menindaklanjuti disposisi Sekretaris Direktorat Jenderal, bersama ini dilaporkan hal-hal sebagai berikut:",
                    "points": [
                        "Substansi Perundang-Undangan telah melakukan pencermatan teknis perumusan regulasi.",
                        "Kajian hukum menunjukkan materi muatan telah selaras dengan ketentuan peraturan perundang-undangan."
                    ],
                    "closing_request": "Sehubungan dengan hal tersebut, bersama ini disampaikan naskah akhir untuk mohon perkenan tanda tangan.",
                    "closing": "Demikian disampaikan, mohon arahan Sekretaris Direktorat Jenderal lebih lanjut.",
                }
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        result = data["data"]
        assert result["valid"] is True
        assert "# NOTA DINAS (PRATINJAU DRAF TIER 1)" in result["markdown_preview"]
        assert "options" in result


@_butuh_config_local
def test_lookup_taksonomi_nota_dinas():
    """Menguji lookup taksonomi resmi, kode klasifikasi, formula pembuka, dan pantangan redaksional."""
    with TestClient(app) as client:
        # 1. Lookup kategori sk_kpa dengan filter tier 1
        resp = client.post(
            "/tools/call",
            json={
                "tool": "lookup_taksonomi_nota_dinas",
                "payload": {"kategori": "sk_kpa", "tier": "tier1"},
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        res = data["data"]
        assert res["status"] == "success"
        assert res["jumlah_klaster_ditemukan"] >= 1
        assert "sk_kpa" in res["klaster_taksonomi"]
        sk_info = res["klaster_taksonomi"]["sk_kpa"]
        assert sk_info["kode_klasifikasi"] == "100.4.3"
        assert "format_nomor_fokus" in sk_info
        assert "100.4.3" in sk_info["format_nomor_fokus"]
        assert "pantangan_redaksional" in res
        assert "checklist_7_gerbang" in res
        assert len(res["checklist_7_gerbang"]) == 7

        # 2. Lookup semua klaster tanpa filter
        resp_all = client.post(
            "/tools/call",
            json={
                "tool": "lookup_taksonomi_nota_dinas",
                "payload": {},
            },
        )
        assert resp_all.status_code == 200
        data_all = resp_all.json()
        assert data_all["data"]["jumlah_klaster_ditemukan"] >= 5


@_butuh_config_local
def test_query_preseden_naskah_dinas():
    """Menguji pencarian preseden naskah dinas, arsip SRIKANDI, dan aturan terpelajari."""
    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            json={
                "tool": "query_preseden_naskah_dinas",
                "payload": {"query": "tim penilai", "kategori": "all", "limit": 5},
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        res = data["data"]
        assert res["status"] == "success"
        assert "hasil" in res
        assert "statistik" in res
        # Harusnya menemukan aturan atau preseden relevan
        assert res["statistik"]["total_preseden_cocok"] >= 1 or res["statistik"]["total_aturan_cocok"] >= 1

        # Uji filter khusus database hasil scraping SRIKANDI
        resp_srk = client.post(
            "/tools/call",
            json={
                "tool": "query_preseden_naskah_dinas",
                "payload": {"query": "Bangda", "kategori": "srikandi", "limit": 5},
            },
        )
        assert resp_srk.status_code == 200
        res_srk = resp_srk.json()["data"]
        assert res_srk["status"] == "success"
        assert res_srk["statistik"]["total_srikandi_cocok"] >= 1
        assert len(res_srk["hasil"]["preseden_srikandi_cocok"]) >= 1


def test_write_docx_returns_download_url(monkeypatch):
    """Menguji write_docx mengembalikan download_url saat disimpan di storage/naskah_dinas_output/."""
    from servers.office.tools.download_signer import OUTPUT_DIR

    monkeypatch.setenv("OFFICE_DOWNLOAD_SECRET", "test-write-docx-secret")
    monkeypatch.setenv("OFFICE_PUBLIC_BASE_URL", "https://satria.supd2.net/office-files")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUTPUT_DIR / "_test_export_to_docs.docx"
    target.unlink(missing_ok=True)
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/tools/call",
                json={
                    "tool": "write_docx",
                    "payload": {
                        "file_path": str(target),
                        "title": "Hasil Audit Regulasi",
                        "content": [
                            {"type": "heading", "text": "Ringkasan Eksekutif", "level": 1},
                            {"type": "paragraph", "text": "Pasal 12 selaras dengan UU 23/2014."},
                        ],
                    },
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["success"] is True
            res = body["data"]
            assert res["success"] is True
            assert res["download_url"].startswith(
                "https://satria.supd2.net/office-files/_test_export_to_docs.docx?"
            )
    finally:
        target.unlink(missing_ok=True)


@_butuh_config_local
def test_slide_guardrail_mcp_tools():
    """Menguji ke-5 tool MCP Slide Guardrail v2.1 melalui endpoint /tools/call di mcp-office-server."""
    with TestClient(app) as client:
        # 1. read_slide_catalog_resource
        r_cat = client.post(
            "/tools/call",
            json={"tool": "read_slide_catalog_resource", "payload": {"uri": "slide://templates/index"}},
        )
        assert r_cat.status_code == 200
        assert r_cat.json()["data"]["schema_version"] == "2.1"

        # 2. search_slide_assets
        r_search = client.post(
            "/tools/call",
            json={
                "tool": "search_slide_assets",
                "payload": {"query": "dokumen sumber kpi", "provenance": "factual"},
            },
        )
        assert r_search.status_code == 200
        assert len(r_search.json()["data"]["results"]) >= 1

        # 3. verify_slide_numbers
        r_ver = client.post(
            "/tools/call",
            json={
                "tool": "verify_slide_numbers",
                "payload": {
                    "claims": [
                        {
                            "claim_id": "c_office_1",
                            "type": "delta_points",
                            "series": [24.5, 51.0, 78.4],
                            "stated": "naik sekitar 26-27 poin per kuartal",
                        }
                    ]
                },
            },
        )
        assert r_ver.status_code == 200
        ver_item = r_ver.json()["data"]["results"][0]
        assert ver_item["verified"] is True
        ver_id = ver_item["verification_id"]

        # 4. validate_slide_density
        r_dens = client.post(
            "/tools/call",
            json={
                "tool": "validate_slide_density",
                "payload": {
                    "template_id": "tpl_two_column_a8f91c2b4e",
                    "slot_mappings": [
                        {
                            "slot_id": "slot_1_slide_title",
                            "component_type": "slide_title",
                            "payload": {"text": "Judul Ringkas"},
                        }
                    ],
                },
            },
        )
        assert r_dens.status_code == 200
        assert r_dens.json()["data"]["valid"] is True

        # 5. compile_deck_outline (+ export_deckcraft_commands & export_speaker_script)
        r_comp = client.post(
            "/tools/call",
            json={
                "tool": "compile_deck_outline",
                "payload": {
                    "topic": "Evaluasi Triwulan III",
                    "target_audience": "pimpinan",
                    "mode": "final",
                    "export_deckcraft_commands": True,
                    "export_speaker_script": True,
                    "slides": [
                        {
                            "slide_number": 1,
                            "template_id": "tpl_two_column_a8f91c2b4e",
                            "slots_data": [
                                {
                                    "slot_id": "slot_1_slide_title",
                                    "component_type": "slide_title",
                                    "payload": {"text": "Serapan Anggaran Melampaui Target"},
                                },
                                {
                                    "slot_id": "slot_2_narrative_block",
                                    "component_type": "narrative_block",
                                    "provenance": "factual",
                                    "source_citation": "Laporan Q3 Hal. 14",
                                    "payload": {"bullets": ["Realisasi mencapai 78,4%."]},
                                },
                                {
                                    "slot_id": "slot_3_chart_or_visual",
                                    "component_type": "chart_dataset",
                                    "provenance": "factual",
                                    "source_citation": "Laporan Q3 Hal. 15",
                                    "verification_ids": [ver_id],
                                    "payload": {
                                        "chart_type": "bar",
                                        "value_semantics": "cumulative",
                                        "unit": "persen",
                                        "alt_text": "Grafik batang realisasi Q1 24,5%, Q2 51,0%, Q3 78,4%.",
                                        "data_points": [
                                            {"label": "Q1", "value": 24.5},
                                            {"label": "Q2", "value": 51.0},
                                            {"label": "Q3", "value": 78.4},
                                        ],
                                        "key_takeaway": "Realisasi naik sekitar 26-27 poin per kuartal.",
                                    },
                                },
                            ],
                            "speaker_notes": {
                                "text": "Sampaikan capaian 78,4%.",
                                "source_citation": "Laporan Q3 Hal. 14",
                            },
                        }
                    ],
                },
            },
        )
        assert r_comp.status_code == 200
        comp_data = r_comp.json()["data"]
        assert comp_data["ok"] is True
        assert len(comp_data["deckcraft_commands"]) > 10
        assert "Naskah Bicara" in comp_data["speaker_script_markdown"]
        # Pastikan hook telemetri akurasi katalog otomatis terlampir pada output compile_deck_outline
        telemetry = comp_data["agent_accuracy_telemetry"]
        assert telemetry["catalog_inspected_before_compile"] is True
        assert telemetry["first_pass_density_pass_rate_pct"] == 100.0
        assert telemetry["semantic_catalog_fit_score"] == 1.0









def test_write_docx_schema_and_content_normalization():
    """Pastikan skema MCP write_docx mendeklarasikan items object dan menormalisasi string/JSON/dict."""
    from servers.office.main import _tool_to_mcp_schema
    from servers.office.tools.office_primitives import OfficeWriteDocxTool

    tool = OfficeWriteDocxTool()
    schema = _tool_to_mcp_schema(tool.tool_definition.to_dict())
    content_prop = schema["inputSchema"]["properties"]["content"]
    assert content_prop["type"] == "array"
    assert content_prop["items"]["type"] == "object"

    normalized = tool._normalize_content([
        "Paragraf polos",
        '{"type": "heading", "text": "Judul", "level": 1}',
        {"type": "paragraph", "text": "Paragraf dict"},
    ])
    assert normalized == [
        {"type": "paragraph", "text": "Paragraf polos"},
        {"type": "heading", "text": "Judul", "level": 1},
        {"type": "paragraph", "text": "Paragraf dict"},
    ]


def test_lookup_struktur_bangda_supd_roman_and_digit_aliases():
    """Pastikan lookup_struktur_bangda mengenali 'SUPD II', 'SUPD 2', dan 'Setditjen'."""
    from servers.office.tools.reference_lookup_tools import _search_struktur_sync

    for q in ("SUPD II", "SUPD 2", "SUPD_II"):
        res = _search_struktur_sync(q, include_detail=True)
        assert res["count"] == 1, f"Query {q!r} seharusnya menemukan 1 unit, dapat {res['count']}"
        assert res["matches"][0]["id"] == "SUPD_II"

    res_set = _search_struktur_sync("Setditjen")
    assert res_set["count"] == 1
    assert res_set["matches"][0]["id"] == "SEKRETARIAT"
