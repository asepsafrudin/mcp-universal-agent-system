"""
scripts/satria_quick_audit.py — Skrip audit ringkas file laporan SATRIA
"""
import os
import json
from pathlib import Path

REPORTS_DIR = Path("/home/aseps/MCP/storage/reports")

def audit_reports():
    results = {}
    for filename in ["laporan_indeks_permendagri_2020_2026.html", "laporan_indeks_surat_menteri_formal.html"]:
        p = REPORTS_DIR / filename
        if p.exists():
            results[filename] = {"status": "EXISTS", "size_kb": round(p.stat().st_size / 1024, 2)}
        else:
            results[filename] = {"status": "MISSING"}
    return results

if __name__ == "__main__":
    res = audit_reports()
    print("AUDIT_RESULT:" + json.dumps(res))
