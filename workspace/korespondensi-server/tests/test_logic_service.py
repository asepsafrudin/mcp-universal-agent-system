import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from src.services.logic_service import CorrespondenceLogicService

class TestIndonesianDateParser:
    """Test suite for CorrespondenceLogicService.parse_indonesian_date."""

    @pytest.mark.parametrize("input_date, expected_iso", [
        # ISO & standard formats
        ("2026-01-14", "2026-01-14"),
        ("14/01/2026", "2026-01-14"),
        ("14-01-2026", "2026-01-14"),
        ("14.01.2026", "2026-01-14"),
        
        # Standard Indonesian text
        ("14 Januari 2026", "2026-01-14"),
        ("6 Maret 2026", "2026-03-06"),
        ("23 Februari 2026", "2026-02-23"),
        ("17 Agustus 1945", "1945-08-17"),
        ("31 Desember 2026", "2026-12-31"),
        
        # Dot / dash / abbreviation formats
        ("14. April 2026", "2026-04-14"),
        ("15-Agustus-2026", "2026-08-15"),
        ("2 Sep 2026", "2026-09-02"),
        ("10 Okt 2026", "2026-10-10"),
        ("1 Pebruari 2026", "2026-02-01"),
        ("5 marei 2026", "2026-03-05"),
    ])
    def test_valid_indonesian_dates(self, input_date, expected_iso):
        result = CorrespondenceLogicService.parse_indonesian_date(input_date)
        assert result == expected_iso, f"Failed parsing: {input_date} -> {result}, expected: {expected_iso}"

    def test_invalid_dates(self):
        assert CorrespondenceLogicService.parse_indonesian_date(None) is None
        assert CorrespondenceLogicService.parse_indonesian_date("") is None
        assert CorrespondenceLogicService.parse_indonesian_date("Bukan sebuah tanggal") is None


class TestNomorNDParser:
    """Test suite for CorrespondenceLogicService.parse_nomor_nd."""

    def test_standar_kemendagri(self):
        res = CorrespondenceLogicService.parse_nomor_nd("100.4.2.3/008/PUU")
        assert res["is_valid"] is True
        assert res["kode_klasifikasi"] == "100.4.2.3"
        assert res["nomor_urut"] == "008"
        assert res["unit_pengolah"] == "PUU"
        assert res["format_tipe"] == "standar_kemendagri"

    def test_kemendagri_bangda(self):
        res = CorrespondenceLogicService.parse_nomor_nd("100.4.3/6818/Bangda")
        assert res["is_valid"] is True
        assert res["kode_klasifikasi"] == "100.4.3"
        assert res["nomor_urut"] == "6818"
        assert res["unit_pengolah"] == "Bangda"

    def test_srikandi_daerah(self):
        res = CorrespondenceLogicService.parse_nomor_nd("900.1.14.1/2214/Srikandi/I.01/2026")
        assert res["is_valid"] is True
        assert res["kode_klasifikasi"] == "900.1.14.1"
        assert res["nomor_urut"] == "2214"
        assert res["unit_pengolah"] == "Srikandi/I.01"
        assert res["tahun"] == "2026"
        assert res["format_tipe"] == "srikandi"

    def test_eksternal_kampus(self):
        res = CorrespondenceLogicService.parse_nomor_nd("082/Prodi FN-UBK/VII/2026")
        assert res["is_valid"] is True
        assert res["nomor_urut"] == "082"
        assert res["tahun"] == "2026"

    def test_empty_nomor(self):
        res = CorrespondenceLogicService.parse_nomor_nd(None)
        assert res["is_valid"] is False


class TestAnomalyDetection:
    """Test suite for metadata anomaly detection."""

    def test_normal_metadata(self):
        res = CorrespondenceLogicService.detect_metadata_anomalies("14 Januari 2026", "100.4.2.3/008/PUU")
        assert res["has_anomaly"] is False
        assert res["is_swapped"] is False

    def test_swapped_metadata(self):
        res = CorrespondenceLogicService.detect_metadata_anomalies("100.4.2.3/008/PUU", "14 Januari 2026")
        assert res["has_anomaly"] is True
        assert res["is_swapped"] is True
        assert res["severity"] == "high"
