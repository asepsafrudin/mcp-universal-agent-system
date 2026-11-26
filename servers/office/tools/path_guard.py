"""
Path Guard untuk MCP Office Server.

Validasi jalur file lokal secara ketat agar tidak ada path traversal
maupun penulisan ke direktori sistem.

Sejak TASK-336, keputusan cakupan didelegasikan ke ``servers.office.path_scope``
yang menambahkan dimensi peran/unit. Signature ``is_safe_path`` sengaja tidak
berubah agar seluruh pemanggil (office_primitives, naskah_dinas_tools) tetap valid.
"""
import logging
import pathlib
from typing import FrozenSet

from servers.office import path_scope

logger = logging.getLogger(__name__)

ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset(path_scope.GLOBAL_BASE_PREFIXES)

ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset(path_scope.ALWAYS_REJECT_PREFIXES)

SUPPORTED_OFFICE_EXTENSIONS: FrozenSet[str] = frozenset((
    ".docx", ".xlsx", ".pptx", ".pdf",
))


def is_safe_path(path_arg: str) -> bool:
    """Memastikan path absolut berada di bawah cakupan yang diizinkan.

    Konteks peran/unit dibaca dari ``ContextVar`` yang dipasang ``main.py`` per
    tool call. Tanpa konteks (mis. runner stdio) perilaku legacy dipertahankan;
    ``always_denied`` tetap ditolak pada kedua kondisi.
    """
    allowed, reason = path_scope.check(path_arg)
    if not allowed:
        logger.warning(
            "office_path_rejected reason=%s path=%s",
            reason,
            pathlib.Path(str(path_arg).strip()).name if path_arg else "",
        )
    return allowed


def validate_extension(path_arg: str, allowed_exts: FrozenSet[str]) -> bool:
    """Memeriksa ekstensi berkas sesuai daftar yang diizinkan."""
    ext = pathlib.Path(path_arg.strip()).suffix.lower()
    return ext in allowed_exts

