"""
color_detector.py
-----------------
Detektor dan Formatter Semantik Visual & Tipografi Dokumen.
Merekam dan memformat teks beranotasi visual (merah untuk usulan norma baru,
strikethrough untuk norma dicabut, bold/underline untuk tajuk klaster, italic untuk istilah).
"""

import re
from typing import Union, Tuple, Dict, Any


class ColorDetector:
    """Detektor dan formatter semantik visual teks dokumen hukum & kebijakan."""

    # Regex dikompilasi sekali saat modul dimuat (bukan per pemanggilan)
    RE_ADJACENT_BOLD = re.compile(r"\*\*\s+\*\*")
    RE_ADJACENT_ITALIC = re.compile(r"(?<!\*)\*\s+\*(?!\*)")
    RE_ADJACENT_RED = re.compile(r'</span>(\s*)<span style="color:red">')

    @staticmethod
    def int_to_rgb(color_val: int) -> Tuple[int, int, int]:
        """Konversi integer sRGB 24-bit PyMuPDF ke tuple (R, G, B) rentang 0-255."""
        r = (color_val >> 16) & 255
        g = (color_val >> 8) & 255
        b = color_val & 255
        return r, g, b

    @classmethod
    def parse_rgb(cls, color: Union[int, Tuple[float, float, float], Tuple[int, int, int]]) -> Tuple[int, int, int]:
        """Normalisasi berbagai format representasi warna menjadi (R, G, B) rentang 0-255."""
        if isinstance(color, int):
            return cls.int_to_rgb(color)
        elif isinstance(color, (tuple, list)):
            if len(color) >= 3:
                # Cek apakah format float 0.0 - 1.0 (PDF native color space)
                if any(isinstance(x, float) and x <= 1.0 for x in color):
                    return int(color[0] * 255), int(color[1] * 255), int(color[2] * 255)
                return int(color[0]), int(color[1]), int(color[2])
        return 0, 0, 0

    @classmethod
    def is_red(cls, color: Union[int, Tuple[Any, ...]]) -> bool:
        """
        Deteksi apakah warna teks merupakan warna merah (penanda usulan norma baru).
        Mencakup Pure Red (#FF0000), Crimson (#DC143C), Dark Red (#8B0000), dan Marun terang.
        """
        r, g, b = cls.parse_rgb(color)
        # Karakteristik teks merah: Komponen R dominan, sementara G dan B rendah
        return r >= 140 and g <= 85 and b <= 85

    @classmethod
    def is_blue(cls, color: Union[int, Tuple[Any, ...]]) -> bool:
        """Deteksi apakah warna teks merupakan warna biru (sering dipakai catatan/komentar)."""
        r, g, b = cls.parse_rgb(color)
        return b >= 140 and r <= 85 and g <= 100

    @classmethod
    def is_green(cls, color: Union[int, Tuple[Any, ...]]) -> bool:
        """Deteksi teks hijau (penanda catatan persetujuan)."""
        r, g, b = cls.parse_rgb(color)
        return g >= 130 and r <= 90 and b <= 90

    @classmethod
    def format_span(
        cls,
        text: str,
        flags: int = 0,
        font: str = "",
        color: Union[int, Tuple[Any, ...]] = 0,
        is_strikethrough: bool = False,
        is_underline: bool = False,
    ) -> str:
        """
        Format teks span menjadi teks beranotasi Markdown/HTML terstandarisasi.
        """
        if not text:
            return ""

        # Pisahkan whitespace tepi: penanda Markdown (**, *, ~~) yang menempel pada
        # spasi tidak dirender sebagai format oleh parser CommonMark/GFM.
        core = text.strip()
        if not core:
            return text
        leading_ws = text[: len(text) - len(text.lstrip())]
        trailing_ws = text[len(text.rstrip()):]

        font_lower = font.lower()
        is_bold = bool(flags & 2) or ("bold" in font_lower) or ("black" in font_lower) or ("heavy" in font_lower)
        is_italic = bool(flags & 1) or ("italic" in font_lower) or ("oblique" in font_lower)
        is_red_text = cls.is_red(color)

        formatted = core

        # 1. Strikethrough (Norma dihapus/dicabut)
        if is_strikethrough:
            formatted = f"~~{formatted}~~"

        # 2. Teks Merah (Usulan baru)
        if is_red_text:
            formatted = f'<span style="color:red">{formatted}</span>'

        # 3. Underline & Bold (Tajuk klaster urusan)
        if is_underline and is_bold:
            formatted = f"**<u>{formatted}</u>**"
        elif is_bold and not formatted.startswith("**"):
            formatted = f"**{formatted}**"
        elif is_underline and not formatted.startswith("<u>"):
            formatted = f"<u>{formatted}</u>"

        if is_italic and not formatted.startswith("*") and not formatted.startswith("**"):
            formatted = f"*{formatted}*"

        return f"{leading_ws}{formatted}{trailing_ws}"

    @classmethod
    def clean_adjacent_markdown(cls, text: str) -> str:
        """
        Membersihkan noise penanda Markdown yang menempel berulang.
        Contoh: '**A** **B**' -> '**A B**'
        """
        if not text:
            return ""
        # Satukan bold berdekatan
        text = cls.RE_ADJACENT_BOLD.sub(" ", text)
        # Satukan italic berdekatan
        text = cls.RE_ADJACENT_ITALIC.sub(" ", text)
        # Satukan span merah berdekatan
        text = cls.RE_ADJACENT_RED.sub(r"\1", text)
        return text
