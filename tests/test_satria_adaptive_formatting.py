import unittest
import sys
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.legal_madya_handler import (
    _clean_and_format_reply,
    _is_summary_or_wrapup_request
)

class TestSatriaAdaptiveFormatting(unittest.TestCase):

    def setUp(self):
        self.user = {
            "full_name": "AMIR SALIM, SE",
            "jabatan": "Analis Kebijakan Ahli Muda",
            "unit_kerja": "Dit. SUPD II"
        }

    def test_summary_detection(self):
        """Uji deteksi kalimat penutup / resume / kesimpulan."""
        self.assertTrue(_is_summary_or_wrapup_request("simpulkan"))
        self.assertTrue(_is_summary_or_wrapup_request("tolong buatkan resume diskusi kita"))
        self.assertTrue(_is_summary_or_wrapup_request("kesimpulan akhir dari regulasi ini"))
        self.assertTrue(_is_summary_or_wrapup_request("terima kasih satria, cukup sekian"))
        self.assertTrue(_is_summary_or_wrapup_request("rekap hasil rapat"))
        
        # Pertanyaan biasa tidak boleh dianggap summary
        self.assertFalse(_is_summary_or_wrapup_request("apa dasar hukum pembagian urusan"))
        self.assertFalse(_is_summary_or_wrapup_request("cari posisi surat nomor 800.1.14.1/3275/Biro SDM"))
        self.assertFalse(_is_summary_or_wrapup_request("apakah ASN boleh jadi ketua RT"))

    def test_ongoing_dialogue_formatting_legal(self):
        """Uji format respon percakapan berjalan (Legal Madya) — langsung ke substansi."""
        raw_model_output = """
Yth. Bapak AMIR SALIM, SE,

Pembagian urusan pemerintahan konkuren diatur secara tegas dalam UU No. 23 Tahun 2014 Pasal 9 sampai dengan Pasal 18.
Urusan pemerintahan konkuren terdiri atas urusan wajib dan urusan pilihan.
        """
        formatted = _clean_and_format_reply(self.user, raw_model_output, persona="legal_madya", is_summary_session=False)
        
        # Pastikan TIDAK ADA header formal besar
        self.assertNotIn("🏛️ *PENDAPAT ASISTEN AHLI MADYA BANGDA — SATRIA*", formatted)
        self.assertNotIn("Yth. Bapak/Ibu", formatted)
        self.assertNotIn("Yth. Bapak AMIR SALIM", formatted)
        
        # Pastikan LANGSUNG KE SUBSTANSI
        self.assertTrue(formatted.startswith("Pembagian urusan pemerintahan konkuren"))
        
        # Pastikan DIAKHIRI footer inisial minimalis
        self.assertTrue(formatted.endswith("_— 🏛️ SATRIA Ahli Madya_"))

    def test_ongoing_dialogue_formatting_persuratan(self):
        """Uji format respon percakapan berjalan (Admin Persuratan) — langsung ke substansi."""
        raw_model_output = """
🏛️ *PENDAPAT ASISTEN AHLI MADYA BANGDA — SATRIA*
━━━━━━━━━━━━━━━━━━━━━━━━
Yth. Bapak/Ibu *AMIR SALIM, SE*,

Yth. Bapak *AMIR SALIM, SE*,

Berikut rincian posisi surat nomor 800.1.14.1/3275/Biro SDM:
- Pengirim: Biro SDM Kemendagri
- Status: Disposisi Sesditjen ke TU SUPD II
        """
        formatted = _clean_and_format_reply(self.user, raw_model_output, persona="admin_persuratan", is_summary_session=False)
        
        # Header formal dan sapaan dobel harus terhapus bersih
        self.assertNotIn("PENDAPAT ASISTEN", formatted)
        self.assertNotIn("Yth.", formatted)
        
        # Langsung ke substansi
        self.assertTrue(formatted.startswith("Berikut rincian posisi surat"))
        
        # Footer persuratan
        self.assertTrue(formatted.endswith("_— 📮 SATRIA Persuratan Bangda_"))

    def test_summary_session_formatting(self):
        """Uji format respon resume / kesimpulan akhir sesi — menggunakan header formal."""
        raw_model_output = """
Berikut kesimpulan menyeluruh atas telaah hukum netralitas ASN:
1. ASN diperbolehkan menjadi ketua RT/RW sepanjang tidak mengganggu jam kedinasan dan atas izin tertulis atasan.
2. Untuk pencalonan Kepala Desa, ASN wajib mengambil Cuti di Luar Tanggungan Negara (CLTN) dan diberhentikan sementara jika terpilih.
        """
        formatted = _clean_and_format_reply(self.user, raw_model_output, persona="legal_madya", is_summary_session=True)
        
        # Harus MEMILIKI Header Formal Resmi
        self.assertIn("🏛️ *RESUME & KESIMPULAN — SATRIA AHLI MADYA BANGDA*", formatted)
        self.assertIn("Yth. Bapak/Ibu *AMIR SALIM, SE*", formatted)
        self.assertIn("Berikut kesimpulan menyeluruh", formatted)

    def test_filler_removal_and_system_persona(self):
        """Uji pembersihan filler 'Baik, Pak...' dan persona system."""
        user_asep = {
            "full_name": "Asep Safrudin, S.Kom",
            "jabatan": "Pranata Komputer Ahli Muda",
            "unit_kerja": "Sekretariat Ditjen"
        }
        raw_model_output = """
Baik, Pak Asep. Saya sampaikan status model dan infrastruktur saat ini:
- PostgreSQL (Port 5433): Aktif
- PgVector: Aktif
        """
        formatted = _clean_and_format_reply(user_asep, raw_model_output, persona="system", is_summary_session=False)
        self.assertNotIn("Baik, Pak Asep", formatted)
        self.assertTrue(formatted.startswith("- PostgreSQL (Port 5433)"))
        self.assertTrue(formatted.endswith("_— ⚙️ SATRIA System_"))

    def test_double_footer_prevention(self):
        """Uji pencegahan footer ganda jika model sudah mencetak footer di akhir."""
        raw_model_output = """
Dasar hukum kewenangan pembagian urusan konkuren tercantum pada Pasal 9 UU No. 23/2014.

_— 🏛️ SATRIA Ahli Madya_
        """
        formatted = _clean_and_format_reply(self.user, raw_model_output, persona="legal_madya", is_summary_session=False)
        self.assertEqual(formatted.count("_— 🏛️ SATRIA Ahli Madya_"), 1)

if __name__ == "__main__":
    unittest.main()
