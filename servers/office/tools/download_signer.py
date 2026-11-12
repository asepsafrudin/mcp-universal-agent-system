"""Helper signed URL (HMAC-SHA256) untuk unduhan berkas hasil mcp-office-server."""
import hashlib
import hmac
import os
import pathlib
import time
from typing import Optional, Tuple
from urllib.parse import quote

_ROOT = pathlib.Path(__file__).resolve().parents[3]
OUTPUT_DIR = (_ROOT / "storage" / "naskah_dinas_output").resolve()
_DEFAULT_BASE_URL = "http://127.0.0.1:8017/office-files"


def _compute_sig(secret: str, filename: str, exp: int) -> str:
    payload = f"{filename}:{exp}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def build_signed_download_url(file_path: pathlib.Path, ttl_seconds: int = 3600) -> Optional[str]:
    """Bangun URL unduhan untuk berkas di storage/naskah_dinas_output/ (dengan HMAC bila secret diset)."""
    resolved = file_path.resolve()
    if resolved.parent != OUTPUT_DIR:
        return None
    base_url = os.environ.get("OFFICE_PUBLIC_BASE_URL", _DEFAULT_BASE_URL).strip() or _DEFAULT_BASE_URL
    url = f"{base_url.rstrip('/')}/{quote(resolved.name)}"
    secret = os.environ.get("OFFICE_DOWNLOAD_SECRET", "").strip()
    if secret:
        exp = int(time.time()) + max(1, ttl_seconds)
        sig = _compute_sig(secret, resolved.name, exp)
        url = f"{url}?exp={exp}&sig={sig}"
    return url


def verify_download_signature(
    filename: str,
    exp: Optional[int],
    sig: Optional[str],
) -> Tuple[bool, str]:
    """Verifikasi parameter exp & sig bila OFFICE_DOWNLOAD_SECRET aktif."""
    secret = os.environ.get("OFFICE_DOWNLOAD_SECRET", "").strip()
    if not secret:
        return True, ""
    if exp is None or not sig:
        return False, "Token unduhan wajib disertakan"
    if int(time.time()) > exp:
        return False, "Tautan unduhan telah kedaluwarsa"
    expected = _compute_sig(secret, filename, exp)
    if not hmac.compare_digest(expected, sig):
        return False, "Tanda tangan unduhan tidak valid"
    return True, ""

