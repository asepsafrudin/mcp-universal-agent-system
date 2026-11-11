import re
import logging

logger = logging.getLogger(__name__)

class NomorNDParser:
    """
    Parser cerdas untuk memecah struktur Nomor Nota Dinas (ND).
    Contoh: 500.4/123/PUU -> Kode: 500.4, Nomor: 123, Unit: PUU
    """
    
    def __init__(self):
        # Pattern standard: Kode/Nomor/Unit
        self.pattern = re.compile(r"([0-9\.]+)\s*/\s*([0-9]+)\s*/\s*([A-Z0-9\-\.]+)", re.IGNORECASE)

    def parse(self, nomor_nd: str, hal: str = ""):
        """Memecah nomor ND menjadi komponen-komponennya."""
        if not nomor_nd:
            return {
                "kode_klasifikasi": "-",
                "nomor_urut": "-",
                "unit_pengolah": "-",
                "is_valid": False
            }
            
        match = self.pattern.search(nomor_nd)
        if match:
            return {
                "kode_klasifikasi": match.group(1),
                "nomor_urut": match.group(2),
                "unit_pengolah": match.group(3),
                "is_valid": True
            }
        
        # Fallback jika pola tidak standar
        parts = str(nomor_nd).split('/')
        return {
            "kode_klasifikasi": parts[0] if len(parts) > 0 else "-",
            "nomor_urut": parts[1] if len(parts) > 1 else "-",
            "unit_pengolah": parts[2] if len(parts) > 2 else "-",
            "is_valid": False
        }
