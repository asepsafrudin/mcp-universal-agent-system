"""
_bootstrap_path.py — Bootstrap path terpusat untuk Satria Bot (Audit Fase 0, P0-2).

Menjamin dua path kritis selalu ada di sys.path apa pun CWD proses:

1. <MCP_ROOT> (workspace/satria-bot maupun /home/aseps/MCP)
   — diperlukan agar paket namespace `scripts` root (/home/aseps/MCP/scripts)
     ter-resolve saat modul hub MCP mengimpor `scripts.load_env`
     (lihat core/mcp-unified/tools/media/unsplash_tools.py).
2. <MCP_ROOT>/core/mcp-unified
   — diperlukan untuk impor tools/, core/, integrations/, knowledge/ dari hub MCP.

Latar belakang: sebelum modul ini ada, tiap file menambahkan core/mcp-unified
secara manual tetapi TIDAK menambahkan MCP_ROOT. Akibatnya `import
tools.agent_memory_tools` gagal (No module named 'scripts.load_env') ketika
service berjalan dengan WorkingDirectory=workspace/satria-bot, dan seluruh
fitur LTM diam-diam nonaktif sementara /health tetap melaporkan aktif.

Modul ini idempoten — pemanggilan berulang tidak menduplikasi entri sys.path.
"""

import os
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
MCP_UNIFIED_PATH = MCP_ROOT / "core" / "mcp-unified"


def ensure_env() -> None:
    """Muat env dari config/env/.env.core dan .env.messaging jika belum ter-set di environment."""
    if not (os.getenv("MCP_WEBHOOK_SECRET") or os.getenv("WEBHOOK_SECRET")):
        for env_rel in ("config/env/.env.core", "config/env/.env.messaging"):
            env_file = MCP_ROOT / env_rel
            if env_file.exists():
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip("\"'")
                        if k not in os.environ:
                            os.environ[k] = v


def ensure_paths() -> None:
    """Tambahkan MCP_ROOT dan core/mcp-unified ke sys.path serta muat env bila belum ada."""
    for path in (MCP_ROOT, MCP_UNIFIED_PATH):
        entry = str(path)
        if entry not in sys.path:
            sys.path.insert(0, entry)
    ensure_env()


# Jalankan bootstrap saat modul diimpor, sehingga cukup `import _bootstrap_path`.
ensure_paths()
