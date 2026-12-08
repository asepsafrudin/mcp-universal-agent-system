"""Gerbang pertumbuhan PII (TASK-350): uji murni `scripts/ops/scan_pii.py`."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("scan_pii", ROOT / "scripts" / "ops" / "scan_pii.py")
assert _spec and _spec.loader
pii = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pii)


def test_pola_kompatibel_git_grep_ere():
    """`git grep -E` adalah ERE POSIX: `\\b` dan `\\+` tidak sah di sana."""
    for nama, pola in pii.POLA.items():
        assert "\\b" not in pola, f"pola {nama} memakai \\b yang tidak didukung ERE"
        assert "\\+" not in pola, f"pola {nama} memakai \\+ yang tidak portabel"


def test_bandingkan_bersih_saat_sama():
    baseline = {"a.py": {"phone": 1, "email": 2}}
    assert pii.bandingkan(baseline, {"a.py": {"phone": 1, "email": 2}}) == ([], [])


def test_bandingkan_gagal_saat_jumlah_naik():
    pelanggaran, peringatan = pii.bandingkan({"a.py": {"phone": 1}}, {"a.py": {"phone": 3}})

    assert peringatan == []
    assert len(pelanggaran) == 1
    assert "phone naik 1 → 3" in pelanggaran[0]


def test_bandingkan_gagal_saat_berkas_baru_mengandung_pii():
    pelanggaran, _ = pii.bandingkan({}, {"baru.md": {"email": 1}})

    assert len(pelanggaran) == 1
    assert "tidak ada di baseline" in pelanggaran[0]


def test_berkas_baseline_hilang_hanya_peringatan():
    pelanggaran, peringatan = pii.bandingkan({"lama.md": {"phone": 2}}, {})

    assert pelanggaran == []
    assert len(peringatan) == 1


def test_total_menjumlahkan_semua_pola():
    jumlah = pii.total({"a": {"phone": 2, "nip": 1}, "b": {"phone": 3, "jid": 4}})

    assert jumlah["phone"] == 5
    assert jumlah["nip"] == 1
    assert jumlah["jid"] == 4
    assert jumlah["email"] == 0


def test_bangun_dan_muat_baseline_roundtrip(tmp_path: Path):
    per_berkas = {"z.py": {"phone": 1}, "a.py": {"email": 2}}
    dokumen = pii.bangun_baseline(per_berkas)

    assert dokumen["schema_version"] == 1
    assert list(dokumen["files"]) == ["a.py", "z.py"]
    assert dokumen["totals"]["email"] == 2
    assert "jangan memperbarui baseline" in dokumen["catatan"].lower()

    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(dokumen), encoding="utf-8")
    assert pii.muat_baseline(path) == per_berkas


def test_baseline_riil_menutup_seluruh_temuan_sekarang():
    """Baseline yang di-commit harus benar-benar membuat gerbang BERSIH."""
    baseline = pii.muat_baseline()
    pelanggaran, _ = pii.bandingkan(baseline, pii.pindai())

    assert pelanggaran == [], f"baseline kedaluwarsa: {pelanggaran[:3]}"
