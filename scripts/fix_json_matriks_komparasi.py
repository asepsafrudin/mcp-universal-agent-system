"""DEPRECATED (audit §4b, 2026-10-12) — hand-patch JSON, BUKAN tahap pipeline.

Script ini menimpa `kewenangan_eksisting` Bidang D Sub-Urusan "Kawasan Permukiman"
secara manual — inilah salah satu penyebab drift butir eksisting (JSON 568 vs
DB/MD 565, lihat audit §4b). Generator (`build_matriks_komparasi_uu23.py`) sudah
membaca eksisting verbatim dari DB `static.uu23_lampiran_*`, sehingga patch ini
tidak lagi diperlukan. DILARANG dipakai dalam pipeline.
Paksa jalan hanya bila terpaksa: set MCP_ALLOW_LEGACY=1.
"""
import json
import os

if os.environ.get("MCP_ALLOW_LEGACY") != "1":
    raise SystemExit(
        "[DEPRECATED] fix_json_matriks_komparasi.py ditinggalkan pasca audit §4b. "
        "Gunakan scripts/matriks_pipeline/run_pipeline.py. Set MCP_ALLOW_LEGACY=1 untuk memaksa."
    )

file_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"
with open(file_path, "r", encoding="utf-8") as f:
    data = json.load(f)

for bidang in data.get("data_komparasi", []):
    if bidang.get("kode") == "D":  # Bidang Perumahan dan Kawasan Permukiman
        for p in bidang.get("sub_urusan_list", []):
            if p.get("nama_sub_urusan") == "Kawasan Permukiman":
                p["kewenangan_eksisting"] = {
                    "pusat": {
                        "teks_umum": "",
                        "butir": [
                            {"huruf": "a", "teks": "Penetapan sistem kawasan permukiman."},
                            {"huruf": "b", "teks": "Penataan dan peningkatan kualitas kawasan permukiman kumuh dengan luas 15 (lima belas) ha atau lebih."}
                        ]
                    },
                    "provinsi": {
                        "teks_umum": "Penataan dan peningkatan kualitas kawasan permukiman kumuh dengan luas 10 (sepuluh) ha sampai dengan di bawah 15 (lima belas) ha.",
                        "butir": []
                    },
                    "kab_kota": {
                        "teks_umum": "",
                        "butir": [
                            {"huruf": "a", "teks": "Penerbitan izin pembangunan dan pengembangan kawasan permukiman."},
                            {"huruf": "b", "teks": "Penataan dan peningkatan kualitas kawasan permukiman kumuh dengan luas di bawah 10 (sepuluh) ha."}
                        ]
                    }
                }
            elif p.get("nama_sub_urusan") == "Perumahan dan Kawasan Permukiman Kumuh":
                p["kewenangan_eksisting"] = {
                    "pusat": {"teks_umum": "---", "butir": []},
                    "provinsi": {"teks_umum": "---", "butir": []},
                    "kab_kota": {"teks_umum": "Pencegahan perumahan dan kawasan permukiman kumuh pada Daerah kabupaten/kota.", "butir": []}
                }
            elif p.get("nama_sub_urusan") == "Prasarana, Sarana, dan Utilitas Umum (PSU)":
                p["kewenangan_eksisting"] = {
                    "pusat": {"teks_umum": "Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.", "butir": []},
                    "provinsi": {"teks_umum": "Penyelenggaraan PSU permukiman.", "butir": []},
                    "kab_kota": {"teks_umum": "Penyelenggaraan PSU perumahan.", "butir": []}
                }

with open(file_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print("JSON successfully patched.")
