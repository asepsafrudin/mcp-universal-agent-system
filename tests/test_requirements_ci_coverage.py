"""Drift test: `requirements-ci.txt` harus menutup seluruh import pihak-ketiga di
`servers/` + `shared/` + `core/agent_framework` (TASK-347 Fase B).

Konteks: `make test` di CI hanya bisa dikoleksi bila setiap modul yang diimpor dapat
diresolusi dari `requirements-ci.txt`. Sebelum TASK-347, `mcp` (SDK) tidak dideklarasikan
sehingga `pytest servers/tests/test_stdio_runner.py --collect-only` gagal di runner bersih
(`ModuleNotFoundError: No module named 'mcp'`).

Filosofi sama dengan `servers/tests/test_modular_manifest.py` dan `tests/test_tasks_manifest.py`:
manifes tidak boleh diam-diam menyimpang dari kode.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements-ci.txt"
SCAN_DIRS = (
    "servers",
    "shared",
    "core/agent_framework",
)
# Catatan cakupan: `services/satria-mcp` dan `apps/satria-bot` ikut dijalankan
# `make test`, tetapi mengandalkan sys.path lintas proyek (satria-billing, skill scripts)
# sehingga tidak dipindai di sini. Kebutuhan paketnya diverifikasi lewat `make test`
# di venv bersih dan dicatat di TASK-347.
LOCAL_TOP_LEVEL = {"apps", "servers", "shared", "core", "scripts", "tests", "utils"}

# Nama paket != nama modul. Pemetaan ini hanya boleh menyebut paket yang benar-benar
# dideklarasikan (dijaga test_pemetaan_hanya_untuk_paket_terdeklarasi).
PACKAGE_MODULES: dict[str, set[str]] = {
    "pyyaml": {"yaml"},
    "scikit-learn": {"sklearn"},
    "python-docx": {"docx"},
    "python-pptx": {"pptx"},
    "pytest-asyncio": {"pytest_asyncio"},
    "pytest-cov": {"pytest_cov"},
    "google-api-python-client": {"googleapiclient", "google"},
    "pymupdf": {"fitz", "pymupdf"},
    "pillow": {"PIL"},
    "beautifulsoup4": {"bs4"},
    "psycopg2-binary": {"psycopg2"},
    "psycopg": {"psycopg"},
    "pypdf2": {"PyPDF2"},
    "agent-framework-core": {"agent_framework"},
    "agent-framework-ollama": {"agent_framework_ollama"},
    "agent-framework-gemini": {"agent_framework_gemini"},
    "agent-framework-openai": {"agent_framework_openai"},
    "agent-framework-anthropic": {"agent_framework_anthropic"},
    "pydantic-settings": {"pydantic_settings"},
}

# Modul yang disediakan secara transitif oleh paket yang sudah dideklarasikan.
PROVIDED_TRANSITIVELY = {
    "pydantic",   # via fastapi (dipakai langsung di 13 berkas)
    "starlette",  # via fastapi
}

# Modul lokal repo yang diimpor absolut setelah manipulasi sys.path (bukan dependensi pip).
LOCAL_SYS_PATH_MODULES: dict[str, str] = {
    "slide_engine": "workspace/evaluasi-uu23-2014/scripts/slide_engine",
    "config": "services/satria-mcp/src/config.py",
    "dispatcher": "services/satria-mcp/src/dispatcher.py",
    "upstream_bridge": "services/satria-mcp/src/upstream_bridge.py",
    # core/agent_framework/* saling mengimpor sebagai modul top-level (bukan relatif);
    # resolusi terjadi lewat sys.path yang diatur pemanggil.
    "client": "core/agent_framework/client.py",
    "session_store": "core/agent_framework/session_store.py",
    "telemetry": "core/agent_framework/telemetry.py",
    "prompt_builder": "core/agent_framework/prompt_builder.py",
    "bidirectional_server": "core/agent_framework/bidirectional_server.py",
    "mcp_registry": "core/agent_framework/mcp_registry.py",
}

# Sisa monolit yang diimpor lazily dalam try/except (TASK-314). Bukan dependensi CI;
# wajib dibersihkan pada TASK-346 Fase B. Dibatasi ke satu berkas agar kebocoran baru gagal.
LEGACY_DEAD_IMPORTS: dict[str, str] = {
    "mcp_unified": "shared/legal/research/vane_connector.py",
    "memory": "shared/legal/research/vane_connector.py",
    "tools": "shared/legal/research/vane_connector.py",
    "integrations": "shared/browser/srikandi/auth_manager.py",
}


def _declared_packages() -> list[str]:
    """Nama paket (huruf kecil) dari requirements-ci.txt; komentar & opsi diabaikan."""
    names: list[str] = []
    for raw in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = re.split(r"[<>=!~\[; ]", line, 1)[0].strip().lower()
        if name:
            names.append(name)
    return names


def _local_stems() -> set[str]:
    """Nama modul lokal hasil import sibling absolut (konvensi di pohon services/workspace).

    Pohon `services/satria-mcp` dan `apps/satria-bot` mengandalkan `sys.path`
    yang disisipkan pemanggil, lalu mengimpor modul sibling secara absolut
    (`from dispatcher import …`). Nama yang punya berkas/paket nyata di dalam repo
    dianggap lokal, bukan dependensi pip.
    """
    stems: set[str] = set()
    for folder in SCAN_DIRS:
        base = ROOT / folder
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if "__pycache__" not in str(path):
                stems.add(path.stem)
        for sub in base.rglob("*"):
            if sub.is_dir() and (sub / "__init__.py").is_file():
                stems.add(sub.name)
    return stems


def _allowed_modules() -> tuple[set[str], set[str]]:
    declared = set(_declared_packages())
    allowed = set(LOCAL_TOP_LEVEL) | set(LOCAL_SYS_PATH_MODULES) | set(LEGACY_DEAD_IMPORTS)
    allowed |= PROVIDED_TRANSITIVELY
    allowed |= _local_stems()
    for pkg in declared:
        allowed.add(pkg.replace("-", "_"))
        allowed |= PACKAGE_MODULES.get(pkg, set())
    return allowed, declared


def _absolute_imports() -> dict[str, set[str]]:
    """Modul top-level hasil import absolut → himpunan berkas (relatif ROOT)."""
    found: dict[str, set[str]] = {}
    for folder in SCAN_DIRS:
        for path in (ROOT / folder).rglob("*.py"):
            if "__pycache__" in str(path):
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            rel = str(path.relative_to(ROOT))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        found.setdefault(alias.name.split(".")[0], set()).add(rel)
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    found.setdefault(node.module.split(".")[0], set()).add(rel)
    return found



def test_tidak_ada_paket_ganda() -> None:
    names = _declared_packages()
    duplikat = sorted({n for n in names if names.count(n) > 1})
    assert not duplikat, f"paket dideklarasikan lebih dari sekali di requirements-ci.txt: {duplikat}"


def test_import_pihak_ketiga_dideklarasikan() -> None:
    allowed, declared = _allowed_modules()
    missing = {
        module: sorted(files)[:3]
        for module, files in _absolute_imports().items()
        if module not in sys.stdlib_module_names and module not in allowed
    }
    assert not missing, (
        f"Import pihak-ketiga belum dideklarasikan di requirements-ci.txt "
        f"({len(declared)} paket terdeklarasi). Tambahkan paketnya atau perbarui "
        f"PACKAGE_MODULES/LOCAL_SYS_PATH_MODULES dengan alasan: {missing}"
    )


def test_pemetaan_hanya_untuk_paket_terdeklarasi() -> None:
    declared = set(_declared_packages())
    yatim = sorted(pkg for pkg in PACKAGE_MODULES if pkg not in declared)
    assert not yatim, (
        "PACKAGE_MODULES menyebut paket yang tidak ada di requirements-ci.txt "
        f"(pemetaan basi): {yatim}"
    )


def test_modul_lokal_sys_path_benar_benar_ada() -> None:
    """Validasi allowlist lokal — dilewati untuk modul di dalam submodule yang tidak
    ter-checkout (mis. CI tanpa `submodules: true`, sehingga `core/` kosong)."""
    hilang: dict[str, str] = {}
    dilewati: list[str] = []
    for mod, rel in LOCAL_SYS_PATH_MODULES.items():
        target = ROOT / rel
        if target.exists():
            continue
        if target.parent.exists():
            hilang[mod] = rel          # induk ada → berkas wajib ada
        else:
            dilewati.append(mod)       # induk absen (submodule tak ter-checkout)
    assert not hilang, f"modul lokal yang di-allowlist tidak ditemukan di repo: {hilang}"
    if dilewati:
        print(f"[skip] modul di dalam pohon yang tidak ter-checkout: {sorted(dilewati)}")


def test_legacy_dead_imports_tetap_terbatas() -> None:
    imports = _absolute_imports()
    menyimpang = {
        mod: sorted(imports.get(mod, set()) - {berkas})
        for mod, berkas in LEGACY_DEAD_IMPORTS.items()
        if imports.get(mod, set()) - {berkas}
    }
    assert not menyimpang, (
        "Sisa monolit (mcp_unified/memory/tools) diimpor dari berkas baru; "
        f"bersihkan (TASK-346 Fase B) sebelum menyebar: {menyimpang}"
    )
