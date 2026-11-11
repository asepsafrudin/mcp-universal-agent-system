import re
import typing
from datetime import datetime

class CorrespondenceLogicService:
    """
    Centralized business logic for correspondence parsing and validation.
    """
    
    @staticmethod
    def parse_indonesian_date(date_str: str) -> typing.Optional[str]:
        """
        Parses various date formats including Indonesian month names.
        Returns YYYY-MM-DD format or the original string if parsing fails.
        """
        if not date_str:
            return None
        
        date_str = date_str.strip()
        
        # Indonesian months mapping
        months_id = {
            'januari': '01', 'februari': '02', 'febuari': '02', 'pebruari': '02', 'maret': '03', 'marei': '03', 'april': '04', 
            'mei': '05', 'juni': '06', 'juli': '07', 'agustus': '08', 'agust': '08',
            'september': '09', 'oktober': '10', 'november': '11', 'desember': '12',
            'jan': '01', 'feb': '02', 'peb': '02', 'mar': '03', 'apr': '04', 'may': '05', 'jun': '06',
            'jul': '07', 'agu': '08', 'ags': '08', 'sep': '09', 'okt': '10', 'nov': '11', 'des': '12'
        }
        
        # Try common formats first
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y'):
            try:
                return datetime.strptime(date_str, fmt).strftime('%Y-%m-%d')
            except ValueError:
                continue
                
        # Handle Indonesian month names (e.g., "6 Maret 2026", "14. April 2026", "14-April-2026", "14 Apr 2026")
        try:
            # Regex to match: day (1-2 digits), optional dot/dash/space, month (word), optional dot/dash/space, year (4 digits)
            match = re.search(r'(\d{1,2})[\.\-\s]+([a-zA-Z]+)[\.\-\s]+(\d{4})', date_str)
            if match:
                day = match.group(1).zfill(2)
                month_name = match.group(2).lower()
                year = match.group(3)
                
                if month_name in months_id:
                    month = months_id[month_name]
                    return f"{year}-{month}-{day}"
        except Exception:
            pass
            
        return None

    @staticmethod
    def format_display_date(date_str: str) -> str:
        """
        Converts any date string to 'D MMMM YYYY' (Indonesian) for display.
        """
        if not date_str:
            return "---"
        
        # 1. First parse to YYYY-MM-DD using existing logic
        iso_date = CorrespondenceLogicService.parse_indonesian_date(date_str)
        
        # 2. If it's in YYYY-MM-DD format, convert to display format
        if iso_date:
            try:
                dt = datetime.strptime(iso_date, '%Y-%m-%d')
                months_id_rev = {
                    1: 'Januari', 2: 'Februari', 3: 'Maret', 4: 'April', 
                    5: 'Mei', 6: 'Juni', 7: 'Juli', 8: 'Agustus', 
                    9: 'September', 10: 'Oktober', 11: 'November', 12: 'Desember'
                }
                return f"{dt.day} {months_id_rev[dt.month]} {dt.year}"
            except Exception:
                # If parsing fails, return original but capitalized
                return date_str.title()
        
        return date_str.title()

    @staticmethod
    def parse_nomor_nd(nomor_nd: str) -> dict:
        """
        Comprehensive parser for various government & external document number structures:
        - Standar Kemendagri/PUU: 100.4.2.3/008/PUU, 100.4.3/6818/Bangda, 100.4.4.1/6263/Bangda
        - Srikandi / Daerah: 900.1.14.1/2214/Srikandi/I.01/2026
        - Eksternal / Kementerian / Kampus: 082/Prodi FN-UBK/VII/2026, 800.2.2/4979/SJ
        """
        if not nomor_nd:
            return {
                "kode_klasifikasi": "-",
                "nomor_urut": "-",
                "unit_pengolah": "-",
                "tahun": "-",
                "format_tipe": "empty",
                "is_valid": False
            }
            
        nomor_clean = nomor_nd.strip()

        # 1. Pattern Multi-Segment Srikandi: e.g. 900.1.14.1/2214/Srikandi/I.01/2026
        pattern_srikandi = re.compile(
            r"^([0-9\.]+)\s*/\s*([0-9]+)\s*/\s*([A-Za-z0-9\-\.\_]+)\s*/\s*([A-Za-z0-9\.\_]+)\s*/\s*([0-9]{4})$"
        )
        m_srikandi = pattern_srikandi.match(nomor_clean)
        if m_srikandi:
            return {
                "kode_klasifikasi": m_srikandi.group(1),
                "nomor_urut": m_srikandi.group(2),
                "unit_pengolah": f"{m_srikandi.group(3)}/{m_srikandi.group(4)}",
                "tahun": m_srikandi.group(5),
                "format_tipe": "srikandi",
                "is_valid": True
            }

        # 2. Pattern 4-Segment: e.g. 082/Prodi FN-UBK/VII/2026 or 005/123/Bangda/2026
        pattern_4seg = re.compile(
            r"^([0-9A-Za-z\.\-]+)\s*/\s*([A-Za-z0-9\s\-\.\_]+)\s*/\s*([A-Za-z0-9\-\.\_]+)\s*/\s*([0-9]{4})$"
        )
        m_4seg = pattern_4seg.match(nomor_clean)
        if m_4seg:
            return {
                "kode_klasifikasi": m_4seg.group(1),
                "nomor_urut": m_4seg.group(1) if m_4seg.group(1).isdigit() else m_4seg.group(2),
                "unit_pengolah": m_4seg.group(2) if m_4seg.group(1).isdigit() else m_4seg.group(3),
                "tahun": m_4seg.group(4),
                "format_tipe": "4_segment",
                "is_valid": True
            }

        # 3. Pattern Standar 3-Segment: e.g. 100.4.2.3/008/PUU, 100.4.3/6818/Bangda, 800.2.2/4979/SJ
        pattern_std = re.compile(
            r"^([0-9\.]+)\s*/\s*([0-9]+)\s*/\s*([A-Za-z0-9\-\.\_]+)$"
        )
        m_std = pattern_std.match(nomor_clean)
        if m_std:
            return {
                "kode_klasifikasi": m_std.group(1),
                "nomor_urut": m_std.group(2),
                "unit_pengolah": m_std.group(3),
                "tahun": "-",
                "format_tipe": "standar_kemendagri",
                "is_valid": True
            }

        # 4. Pattern Eksternal Umum (mengandung slash): e.g. Nomor/Unit/Bulan/Tahun
        parts = [p.strip() for p in nomor_clean.split('/') if p.strip()]
        if len(parts) >= 3:
            kode = parts[0]
            nomor = parts[1]
            unit = "/".join(parts[2:])
            tahun = parts[-1] if re.match(r'^(19|20)\d{2}$', parts[-1]) else "-"
            return {
                "kode_klasifikasi": kode if len(kode) <= 25 else kode[:22] + "...",
                "nomor_urut": nomor,
                "unit_pengolah": unit,
                "tahun": tahun,
                "format_tipe": "eksternal_custom",
                "is_valid": True
            }

        # 5. Fallback jika format tidak terstruktur
        return {
            "kode_klasifikasi": parts[0] if parts else "-",
            "nomor_urut": parts[1] if len(parts) > 1 else "-",
            "unit_pengolah": parts[2] if len(parts) > 2 else "-",
            "tahun": "-",
            "format_tipe": "unstructured",
            "is_valid": False
        }

    @staticmethod
    def detect_metadata_anomalies(tanggal: str, nomor: str) -> dict:
        """
        Detects potential metadata swaps or invalid formats with improved accuracy.
        """
        anomalies = []
        is_swapped = False
        
        if not tanggal or not nomor:
            return {"has_anomaly": False, "anomalies": [], "is_swapped": False}

        # 1. Improved Pattern for document numbers
        # Validates that it has enough separators to be a document number
        nomor_pattern = re.compile(r'\d{3,}[\d\.]*/\d+/[A-Z]+', re.IGNORECASE)
        
        # 2. Check if Tanggal field looks like a Number
        tgl_is_nomor = bool(nomor_pattern.search(tanggal)) or (tanggal.count('/') >= 2 and not any(c.isalpha() for c in tanggal))
        
        # 3. Improved Pattern for Dates in Nomor field
        # Stricter year boundary (19xx or 20xx) and ensures not part of a larger number
        date_in_nomor_pattern = re.compile(r'(?<![0-9\.])\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}(?![0-9])')
        
        months_id = ['januari', 'februari', 'febuari', 'maret', 'april', 'mei', 'juni', 
                     'juli', 'agustus', 'september', 'oktober', 'november', 'desember']
        
        # Heuristic: If it contains organizational keywords, it's likely NOT a date
        org_keywords = ['/Bangda', '/Set', '/PUU', '/Biro', '/Dit', '/SJ', '/Bangda']
        has_org_keyword = any(kw.lower() in nomor.lower() for kw in org_keywords)

        nomor_is_tgl = any(m in nomor.lower() for m in months_id) or bool(date_in_nomor_pattern.search(nomor))
        
        # If it has many separators or org keywords, it's likely a valid number even if it has date-like substrings
        if has_org_keyword or nomor.count('/') > 2:
            nomor_is_tgl = False

        if tgl_is_nomor:
            anomalies.append("Tanggal field looks like a Document Number.")
        if nomor_is_tgl:
            anomalies.append("Nomor field looks like a Date.")
            
        if tgl_is_nomor and nomor_is_tgl:
            is_swapped = True
            anomalies.append("CRITICAL: Metadata Fields appear to be SWAPPED.")

        return {
            "has_anomaly": len(anomalies) > 0,
            "anomalies": anomalies,
            "is_swapped": is_swapped,
            "severity": "high" if is_swapped else "medium"
        }
