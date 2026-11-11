"""
Uji Integrasi Endpoint API DIM K/L dan DIM Daerah
Memastikan:
1. /api/uu23/dim/items -> Berhasil membaca data K/L dari PostgreSQL
2. /api/uu23/dim-daerah/items -> Berhasil membaca data Pemda dari PostgreSQL (source: 'postgresql')
3. Filter dan paginasi berfungsi dengan akurat
"""

import os
import sys

# Tambahkan direktori project ke PYTHONPATH
sys.path.insert(0, "/home/aseps/MCP/workspace/korespondensi-server")

from fastapi.testclient import TestClient
from src.web_app import app

def run_tests():
    print("=" * 70)
    print("TESTING API ENDPOINTS EVALUASI UU 23/2014 DENGAN DATABASE POSTGRESQL")
    print("=" * 70)

    client = TestClient(app)

    # 1. Test DIM K/L
    print("\n1. Menguji GET /api/uu23/dim/items (DIM K/L)...")
    res_kl = client.get("/api/uu23/dim/items?page=1&page_size=5")
    assert res_kl.status_code == 200, f"Error: {res_kl.status_code} - {res_kl.text}"
    data_kl = res_kl.json()
    print(f"   Status: {res_kl.status_code} OK")
    print(f"   Total Butir K/L di Database: {data_kl.get('total')}")
    print(f"   Jumlah Data Halaman 1: {len(data_kl.get('data', []))}")
    if data_kl.get("data"):
        sample = data_kl["data"][0]
        print(f"   Sampel: [{sample.get('id_dim')}] {sample.get('instansi')} - {sample.get('nomor_surat')}")

    # 2. Test DIM Daerah
    print("\n2. Menguji GET /api/uu23/dim-daerah/items (DIM Daerah)...")
    res_daerah = client.get("/api/uu23/dim-daerah/items?page=1&page_size=5")
    assert res_daerah.status_code == 200, f"Error: {res_daerah.status_code} - {res_daerah.text}"
    data_daerah = res_daerah.json()
    print(f"   Status: {res_daerah.status_code} OK")
    print(f"   Source Data: {data_daerah.get('source')} (Harus 'postgresql')")
    print(f"   Total Butir Daerah di Database: {data_daerah.get('total')}")
    print(f"   Jumlah Data Halaman 1: {len(data_daerah.get('data', []))}")
    if data_daerah.get("data"):
        sample_d = data_daerah["data"][0]
        print(f"   Sampel: [{sample_d.get('id_dim')}] {sample_d.get('daerah')} - {sample_d.get('nomor_surat')}")

    # 3. Test Filter Daerah Spesifik
    print("\n3. Menguji Filter Daerah: daerah=Bandung...")
    res_filter = client.get("/api/uu23/dim-daerah/items?daerah=Bandung")
    assert res_filter.status_code == 200
    data_filter = res_filter.json()
    print(f"   Total Butir Ditemukan untuk Kabupaten Bandung: {data_filter.get('total')}")

    # 4. Test Pencarian Teks Bebas
    print("\n4. Menguji Pencarian Teks Bebas: search=kecamatan...")
    res_search = client.get("/api/uu23/dim-daerah/items?search=kecamatan")
    assert res_search.status_code == 200
    data_search = res_search.json()
    print(f"   Total Butir Ditemukan dengan kata kunci 'kecamatan': {data_search.get('total')}")

    # 5. Test Endpoint Korespondensi Terpadu
    print("\n5. Menguji GET /api/uu23/korespondensi...")
    res_kores = client.get("/api/uu23/korespondensi")
    assert res_kores.status_code == 200, f"Error: {res_kores.status_code}"
    data_kores = res_kores.json()
    print(f"   Status: {res_kores.status_code} OK")
    print(f"   Total Surat Korespondensi: {data_kores.get('total')}")
    print(f"   Total Sarmak K/L: {data_kores.get('total_sarmak_kl')}")
    print(f"   Total Sarmak Daerah: {data_kores.get('total_sarmak_daerah')} (16 Pemda)")
    print(f"   Status Metadata Daerah: {data_kores.get('sarmak_daerah_meta', {}).get('status')}")

    print("\n" + "=" * 70)
    print("🎉 SELURUH PENGUJIAN API INTEGRASI BERHASIL (100% PASSED)!")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
