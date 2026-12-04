"""
legacy_converter.py
-------------------
Konversi format Office legacy (.doc, .ppt) ke format OOXML modern (.docx, .pptx)
menggunakan LibreOffice headless, agar dapat diproses DOCXAdapter / PPTXAdapter
tanpa kehilangan gaya teks dan struktur tabel.

Konversi memakai direktori sementara yang dibersihkan otomatis; berkas sumber
tidak pernah diubah. Bila LibreOffice tidak tersedia, dilempar
LegacyConversionError dengan pesan eksplisit (tidak gagal diam-diam).
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional


class LegacyConversionError(RuntimeError):
    """Konversi format legacy gagal atau konverter tidak tersedia."""


class LegacyConverter:
    """Konverter .doc -> .docx dan .ppt -> .pptx via LibreOffice headless."""

    TARGET_BY_SUFFIX = {
        ".doc": "docx",
        ".ppt": "pptx",
    }
    SOFFICE_CANDIDATES = ("soffice", "libreoffice")
    TIMEOUT_SECONDS = 120

    @classmethod
    def find_soffice(cls) -> Optional[str]:
        """Cari biner LibreOffice (env LIBREOFFICE_BIN diutamakan)."""
        env_bin = os.getenv("LIBREOFFICE_BIN")
        if env_bin and Path(env_bin).exists():
            return env_bin
        for name in cls.SOFFICE_CANDIDATES:
            found = shutil.which(name)
            if found:
                return found
        return None

    @classmethod
    def is_available(cls) -> bool:
        return cls.find_soffice() is not None

    @classmethod
    def convert(cls, source_path: str, out_dir: str) -> Path:
        """
        Konversi satu berkas legacy ke OOXML di out_dir.

        Returns:
            Path berkas hasil konversi.

        Raises:
            LegacyConversionError: bila LibreOffice tidak ada, timeout, atau hasil tidak terbentuk.
        """
        src = Path(source_path)
        target = cls.TARGET_BY_SUFFIX.get(src.suffix.lower())
        if target is None:
            raise LegacyConversionError(f"Ekstensi tidak memerlukan konversi legacy: {src.suffix}")

        soffice = cls.find_soffice()
        if soffice is None:
            raise LegacyConversionError(
                f"Berkas {src.suffix} memerlukan LibreOffice untuk dikonversi ke .{target}, "
                "namun 'soffice' tidak ditemukan. Pasang LibreOffice atau set env LIBREOFFICE_BIN."
            )

        # Profil LibreOffice terisolasi agar tidak bentrok dengan instance lain / HOME read-only
        profile_dir = Path(out_dir) / "lo_profile"
        cmd = [
            soffice,
            f"-env:UserInstallation=file://{profile_dir}",
            "--headless",
            "--convert-to", target,
            "--outdir", str(out_dir),
            str(src),
        ]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, timeout=cls.TIMEOUT_SECONDS, check=False
            )
        except subprocess.TimeoutExpired as exc:
            raise LegacyConversionError(
                f"Konversi {src.name} melebihi {cls.TIMEOUT_SECONDS} detik."
            ) from exc

        result = Path(out_dir) / f"{src.stem}.{target}"
        if proc.returncode != 0 or not result.exists():
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()[:300]
            raise LegacyConversionError(
                f"Konversi {src.name} -> .{target} gagal (exit={proc.returncode}): {stderr}"
            )
        return result

    @classmethod
    def make_workdir(cls) -> str:
        """Direktori kerja sementara (ephemeral); pemanggil wajib menghapusnya."""
        return tempfile.mkdtemp(prefix="legacy_convert_")
