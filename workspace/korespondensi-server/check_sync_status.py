import json
from src.database import execute_query


def main() -> None:
    configs = execute_query("SELECT * FROM korespondensi_source_config ORDER BY id;")
    print("=== SOURCE CONFIGS ===")
    for c in configs:
        print(json.dumps(c, default=str, indent=2))

    runs = execute_query("SELECT * FROM correspondence_sync_runs ORDER BY started_at DESC LIMIT 5;")
    print("\n=== LAST SYNC RUNS ===")
    for r in runs:
        print(json.dumps(r, default=str, indent=2))

    print("\n=== ROW COUNTS ===")
    for tbl in [
        "korespondensi_raw_pool",
        "surat_masuk_puu_internal",
        "surat_masuk_puu_eksternal",
        "surat_keluar_puu",
    ]:
        cnt = execute_query(f"SELECT COUNT(*) as count FROM {tbl};")[0]["count"]
        print(f"{tbl}: {cnt}")

    samples_keluar = execute_query(
        """
        SELECT s.id, s.nomor_nd, s.tanggal_surat, s.hal, s.tujuan, s.status_pengiriman, r.posisi, s.updated_at
        FROM surat_keluar_puu s
        LEFT JOIN korespondensi_raw_pool r ON s.raw_pool_id = r.id
        WHERE s.nomor_nd ~* '/PUU\\s*$'
        ORDER BY s.tanggal_surat DESC NULLS LAST, s.id DESC
        LIMIT 2;
        """
    )
    print("\n=== 2 SAMPLE TERBARU SURAT KELUAR PUU ===")
    for idx, s in enumerate(samples_keluar, 1):
        print(f"Sample {idx}:", json.dumps(s, default=str, indent=2))

    samples_raw = execute_query(
        """
        SELECT id, source_sheet_name, nomor_nd, tanggal, hal, dari, posisi, disposisi, updated_at
        FROM korespondensi_raw_pool
        ORDER BY id DESC
        LIMIT 2;
        """
    )
    print("\n=== 2 SAMPLE TERBARU RAW POOL ===")
    for idx, s in enumerate(samples_raw, 1):
        print(f"Raw Sample {idx}:", json.dumps(s, default=str, indent=2))


if __name__ == "__main__":
    main()
