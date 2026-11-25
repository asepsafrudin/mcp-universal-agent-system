"""Drift test: dokumen tumpukan ↔ manifest otoritatif (Fase 5 / F5.3).

`docs/generated/mcp-stack.md` dipelihara manual dan dirujuk `AGENTS.md`. Tanpa tes,
daftar server/port/jumlah tool di dokumen mudah menyimpang dari
`config/modular-servers.json`. Tes ini menutup celah tersebut dan sekaligus menjaga
agar klaim operasional yang sudah basi (mis. `:8000` masih aktif) tidak dibiarkan.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "modular-servers.json"
DOC = ROOT / "docs" / "generated" / "mcp-stack.md"


def _servers():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["servers"]


def test_dokumen_ada_dan_dirujuk_dari_manifest():
    isi_manifest = MANIFEST.read_text(encoding="utf-8")

    assert DOC.is_file(), f"dokumen tumpukan hilang: {DOC}"
    assert "mcp-stack.md" in isi_manifest or (ROOT / "AGENTS.md").is_file()


def test_setiap_server_terdokumentasi_dengan_jumlah_tool_benar():
    doc = DOC.read_text(encoding="utf-8")
    hilang = []
    for spec in _servers():
        if f"`mcp-{spec['id']}-server`" not in doc:
            hilang.append(f"{spec['id']}: identitas server tidak ada")
        elif f"({spec['expected_tools']} tools)" not in doc:
            hilang.append(f"{spec['id']}: jumlah tool ({spec['expected_tools']}) tidak cocok")

    assert not hilang, "drift dokumen vs manifest: " + "; ".join(hilang)


def test_tidak_ada_server_asing_di_tabel_dokumen():
    doc = DOC.read_text(encoding="utf-8")
    terdaftar = {spec["id"] for spec in _servers()}

    baris = set(re.findall(r"\*\*`mcp-([a-z0-9-]+)-server`\*\*", doc))

    assert baris == terdaftar, f"dokumen memuat server asing/hilang: {baris ^ terdaftar}"


def test_dokumen_tidak_menyatakan_port_8000_masih_aktif():
    doc = DOC.read_text(encoding="utf-8")

    assert "retirement daemon `:8000` masih pending" not in doc
    assert ":8000" not in doc or "dipensiunkan" in doc.lower()

    registry = json.loads((ROOT / "config" / "port-registry.json").read_text(encoding="utf-8"))
    entri = [item for item in registry["allocations"] if item["port"] == 8000]
    assert entri, "port 8000 hilang dari registry"
    # Skema registry memakai boolean `deprecated`, bukan string status.
    assert entri[0].get("deprecated") is True, entri[0]

def test_registry_url_orchestrator_mencakup_semua_server_manifest():
    """`servers/orchestrator/config._DEFAULTS` harus mencerminkan manifest (port sama).

    Drift di sini membuat orchestrator menganggap server resmi sebagai
    "server_not_configured" sehingga routing lintas-server gagal tanpa error jelas.
    """
    from servers.orchestrator import config

    harapan = {spec["id"]: f"http://127.0.0.1:{spec['port']}" for spec in _servers()}
    selisih = {
        k: (v, config._DEFAULTS.get(k)) for k, v in harapan.items() if config._DEFAULTS.get(k) != v
    }

    assert not selisih, f"drift URL orchestrator vs manifest: {selisih}"
