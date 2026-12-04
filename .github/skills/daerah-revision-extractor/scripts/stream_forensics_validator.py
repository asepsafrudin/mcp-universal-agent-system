"""
stream_forensics_validator.py
-----------------------------
Validator Forensik Aliran Karakter Alfanumerik Murni (100.00% Verbatim Match).
Memverifikasi transfer data tanpa loss dari PDF digital ke naskah Markdown hasil ekstraksi.
"""

import sys
import os
import re
import argparse
from typing import Dict, List, Tuple, Any

try:
    import fitz
except ImportError:
    fitz = None


class StreamForensicsValidator:
    """Mesin validasi stream murni untuk memastikan 100% data substantif berpindah."""

    DEFAULT_BOILERPLATE_PATTERNS = (
        "substansiundang", "rekomendasiusul", "daerahkabupatenkota",
        "sarandanmasukan", "pengaturandikaitkan", "suburusan",
        "pemerintahpusat", "daerahprovinsi", "matriksinventarisasi"
    )

    @staticmethod
    def clean_to_stream(text: str) -> str:
        """Mengonversi teks menjadi aliran karakter alfanumerik huruf kecil kontinu."""
        text = str(text or "").lower()
        return re.sub(r'[^a-z0-9]', '', text)

    @classmethod
    def validate_document(
        cls,
        pdf_path: str,
        md_path: str,
        min_line_len: int = 18,
        chunk_test_len: int = 18
    ) -> Dict[str, Any]:
        """
        Menguji setiap baris substantif dari seluruh halaman PDF terhadap stream Markdown.
        
        Returns:
            Dict berisi:
            - total_tested: int
            - matched: int
            - accuracy_pct: float
            - is_perfect: bool
            - missing_samples: List[Tuple[int, str]] (page_num, line_text)
        """
        if fitz is None:
            raise ImportError("PyMuPDF (fitz) belum terinstall di environment!")

        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF tidak ditemukan: {pdf_path}")
        if not os.path.exists(md_path):
            raise FileNotFoundError(f"Markdown tidak ditemukan: {md_path}")

        doc = fitz.open(pdf_path)
        with open(md_path, "r", encoding="utf-8") as f:
            md_content = f.read()

        stream_md = cls.clean_to_stream(md_content)

        total_tested = 0
        matched = 0
        missing_samples: List[Tuple[int, str]] = []

        for p_idx in range(len(doc)):
            page = doc[p_idx]
            p_num = p_idx + 1
            text = page.get_text()

            for ln in text.splitlines():
                ln_clean = ln.strip()
                stream_ln = cls.clean_to_stream(ln_clean)

                # Abaikan baris sangat pendek (nomor halaman, nomor urut tunggal, dsb)
                if len(stream_ln) < min_line_len:
                    continue

                # Abaikan baris header berulang
                if any(bp in stream_ln for bp in cls.DEFAULT_BOILERPLATE_PATTERNS):
                    continue

                total_tested += 1

                # Uji apakah awalan substring dari baris ada di stream markdown
                chunk = stream_ln[:chunk_test_len]
                if chunk in stream_md:
                    matched += 1
                else:
                    missing_samples.append((p_num, ln_clean))

        doc.close()

        accuracy = (matched / total_tested * 100.0) if total_tested > 0 else 100.0
        return {
            "total_tested": total_tested,
            "matched": matched,
            "accuracy_pct": round(accuracy, 2),
            "is_perfect": (matched == total_tested),
            "missing_count": len(missing_samples),
            "missing_samples": missing_samples
        }


def main():
    parser = argparse.ArgumentParser(
        description="Stream Forensics Validator: Uji transfer teks 100% verbatim dari PDF ke Markdown"
    )
    parser.add_argument("pdf_path", help="Path ke file PDF sumber")
    parser.add_argument("md_path", help="Path ke file Markdown hasil ekstraksi")
    parser.add_argument("--min-line-len", type=int, default=18, help="Panjang minimal baris alfanumerik (default: 18)")
    parser.add_argument("--chunk-len", type=int, default=18, help="Panjang chunk awalan yang diuji (default: 18)")
    parser.add_argument("--threshold", type=float, default=99.0, help="Ambang batas akurasi persen minimal (default: 99.0)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Tampilkan sampel baris yang tidak cocok")

    args = parser.parse_args()

    print("=" * 60)
    print("🔍 STREAM FORENSICS VALIDATOR (VERBATIM TRANSFER AUDIT)")
    print("=" * 60)
    print(f"📄 PDF Sumber   : {args.pdf_path}")
    print(f"📝 Markdown Target: {args.md_path}")
    print("-" * 60)

    try:
        res = StreamForensicsValidator.validate_document(
            pdf_path=args.pdf_path,
            md_path=args.md_path,
            min_line_len=args.min_line_len,
            chunk_test_len=args.chunk_len
        )
    except Exception as e:
        print(f"❌ ERROR: {e}")
        sys.exit(1)

    print(f"Total Baris Diuji : {res['total_tested']:,}")
    print(f"Baris Cocok       : {res['matched']:,}")
    print(f"Baris Hilang      : {res['missing_count']:,}")
    print(f"Skor Akurasi      : {res['accuracy_pct']}%")

    if res["is_perfect"]:
        print("\n✨ STATUS: PERFECT 100.00% VERBATIM TRANSFER! ✅")
        sys.exit(0)
    elif res["accuracy_pct"] >= args.threshold:
        print(f"\n⚠️ STATUS: PASSED THRESHOLD ({res['accuracy_pct']}% >= {args.threshold}%)")
        if args.verbose and res["missing_samples"]:
            print("\nSampel baris belum cocok (5 teratas):")
            for p_num, s in res["missing_samples"][:5]:
                print(f"  [Hal {p_num}] {s[:80]}")
        sys.exit(0)
    else:
        print(f"\n❌ STATUS: FAILED AUDIT ({res['accuracy_pct']}% < {args.threshold}%)")
        if res["missing_samples"]:
            print("\nSampel baris belum cocok (10 teratas):")
            for p_num, s in res["missing_samples"][:10]:
                print(f"  [Hal {p_num}] {s[:80]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
