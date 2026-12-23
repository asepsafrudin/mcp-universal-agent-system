import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIGS_DATA_DIR = Path(os.getenv("KORESPONDENSI_DATA_DIR", BASE_DIR / "configs" / "data"))

# Core data files
MASTER_STRUKTUR_PATH = os.getenv(
    "MASTER_STRUKTUR_PATH", 
    str(CONFIGS_DATA_DIR / "master_struktur_bangda2026.json")
)

USER_P3K_PATH = os.getenv(
    "USER_P3K_PATH",
    "/home/aseps/MCP/mcp-data/document_management/storage/admin_data/struktur_organisasi/user_p3k.json"
)

POSISI_DICT_PATH = os.getenv(
    "POSISI_DICT_PATH",
    "/home/aseps/MCP/knowledge/korespondensi_posisi_dictionary_minimal_2026-04-09.json"
)

MCP_ROOT = Path(os.getenv("MCP_ROOT", BASE_DIR.parent.parent))
GDRIVE_INDEX_DIR = Path(
    os.getenv("GDRIVE_INDEX_DIR", str(MCP_ROOT / "storage" / "admin_data" / "gdrive_index"))
)
PRODUK_HUKUM_CORPUS_DIR = Path(
    os.getenv("PRODUK_HUKUM_CORPUS_DIR", str(MCP_ROOT / "storage" / "datasets" / "produk_hukum_bangda"))
)
GDRIVE_README_PATH = Path(
    os.getenv(
        "GDRIVE_README_PATH",
        str(MCP_ROOT / "workspace" / "Gdrive-sync" / "dokumentasi-produk-hukum-kebijakan" / "README.md"),
    )
)
