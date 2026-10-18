"""
Color & Style Detector for Legal Documents.
Mendeteksi warna teks (merah, dsb), tebal, miring, dan atribut visual lainnya dari span PyMuPDF.
"""

import re
from typing import Union, Tuple, Dict, Any, Optional



class ColorDetector:
    """Detektor dan formatter semantik visual teks dokumen hukum."""

    @staticmethod
    def int_to_rgb(color_val: int) -> Tuple[int, int, int]:
        """Konversi integer sRGB 24-bit PyMuPDF ke tuple (R, G, B) rentang 0-255."""
        r = (color_val >> 16) & 255
        g = (color_val >> 8) & 255
        b = color_val & 255
        return r, g, b

    @classmethod
    def parse_rgb(cls, color: Union[int, Tuple[float, float, float], Tuple[int, int, int]]) -> Tuple[int, int, int]:
        """Normalisasi berbagai format warna menjadi (R, G, B) rentang 0-255."""
        if isinstance(color, int):
            return cls.int_to_rgb(color)
        elif isinstance(color, (tuple, list)):
            if len(color) >= 3:
                # Cek apakah float 0.0 - 1.0 atau integer 0 - 255
                if any(isinstance(x, float) and x <= 1.0 for x in color):
                    return int(color[0] * 255), int(color[1] * 255), int(color[2] * 255)
                return int(color[0]), int(color[1]), int(color[2])
        return 0, 0, 0

    @classmethod
    def is_red(cls, color: Union[int, Tuple[Any, ...]]) -> bool:
        """
        Deteksi apakah warna teks merupakan warna merah (penanda usulan norma baru).
        Mencakup variasi Pure Red (#FF0000), Crimson, Dark Red, dan Marun terang.
        """
        r, g, b = cls.parse_rgb(color)
        # Karakteristik teks merah: R signifikan lebih tinggi dari G dan B
        return r >= 150 and g <= 80 and b <= 80

    @classmethod
    def format_span(
        cls,
        span: Optional[Dict[str, Any]] = None,
        text: Optional[str] = None,
        flags: int = 0,
        font: str = "",
        color: Union[int, Tuple[Any, ...]] = 0,
        **kwargs,
    ) -> str:
        """
        Format teks span PyMuPDF menjadi teks beranotasi Markdown/HTML.
        Mendukung pemanggilan via kamus span maupun parameter individual terpisah.
        """
        if span is not None and isinstance(span, dict):
            text = span.get("text", "")
            flags = span.get("flags", flags)
            font = span.get("font", font)
            color = span.get("color", color)
        elif text is None:
            text = ""

        if not text:
            return ""

        font_lower = str(font).lower()
        is_bold = bool(flags & 2) or ("bold" in font_lower) or ("black" in font_lower) or ("heavy" in font_lower)
        is_italic = bool(flags & 1) or ("italic" in font_lower) or ("oblique" in font_lower)
        is_red_text = cls.is_red(color)


        formatted = text

        # Terapkan warna merah jika ada
        if is_red_text:
            formatted = f'<span style="color:red">{formatted}</span>'

        # Terapkan bold / italic
        # Catatan: Jika span hanya spasi, hindari wrapping
        if text.strip():
            if is_bold and not formatted.startswith("**"):
                formatted = f"**{formatted}**"
            if is_italic and not formatted.startswith("*"):
                formatted = f"*{formatted}*"

        return formatted

    @staticmethod
    def clean_adjacent_markdown(text: str) -> str:
        """
        Membersihkan noise penanda Markdown yang menempel berulang.
        Contoh: '**A** **B**' -> '**A B**'
        """
        if not text:
            return ""
        # Satukan bold berdekatan
        text = re.sub(r"\*\*\s+\*\*", " ", text)
        # Satukan italic berdekatan (bukan bold)
        text = re.sub(r"(?<!\*)\*\s+\*(?!\*)", " ", text)
        return text
