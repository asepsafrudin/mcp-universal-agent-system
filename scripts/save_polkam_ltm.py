import os
import json
import psycopg2
from datetime import datetime

# LTM Snapshot
snapshot_data = {
    "dense_content": "Kementerian Koordinator Bidang Politik dan Keamanan (Kemenko Polkam) menyampaikan 12 rekomendasi arah kebijakan makro evaluasi implementasi UU 23/2014 (Surat No. B-129/DN.00.01/11/2025 tertanggal 25 November 2025 ditandatangani Jenderal TNI (Purn) Djamari Chaniago). Mencakup penataan ulang kewenangan (Pasal 18 UUD 1945), harmonisasi regulasi sektoral, peninjauan moratorium DOB di perbatasan/geopolitik pertahanan, perlindungan inovasi daerah, stabilitas tata kelola Pilkada/Forkopimda, akuntabilitas partisipasi publik digital, penguatan command-and-control GWPP, insentif Kerja Sama Antar Daerah (KAD), arsitektur satu data SPBE/SIPD & ekonomi hijau, penataan relasi kepala daerah-DPRD (e-Pokir & Perkada otomatis), sinkronisasi UU 1/2022 HKPD, serta independensi APIP/Inspektorat Daerah.",
    "entities": [
        "Kemenko Polkam RI",
        "Jenderal TNI (Purn) Djamari Chaniago",
        "Mendagri RI",
        "UU No. 23 Tahun 2014",
        "UU No. 1 Tahun 2022 HKPD",
        "GWPP",
        "Forkopimda",
        "APIP",
        "SIPD / SPBE",
        "KAD"
    ],
    "facts": [
        "Surat Kemenko Polkam Nomor B-129/DN.00.01/11/2025 tanggal 25 November 2025.",
        "Merangkum hasil Rakor Evaluasi di 3 provinsi: Sulawesi Selatan, Kepulauan Riau, dan Bali.",
        "12 pilar rekomendasi reformasi menyeluruh UU Pemda telah dipetakan ke dalam format Taksonomi DIM 7 Pilar."
    ],
    "outcome": "success"
}

os.makedirs("/home/aseps/MCP/storage/admin_data/ltm_snapshots", exist_ok=True)
ltm_path = "/home/aseps/MCP/storage/admin_data/ltm_snapshots/polkam_2026_09_17.json"
with open(ltm_path, "w", encoding="utf-8") as f:
    json.dump(snapshot_data, f, indent=2, ensure_ascii=False)

print("LTM Snapshot saved to:", ltm_path)
