import os, json, psycopg
from psycopg.rows import dict_row

conn = psycopg.connect('postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge', row_factory=dict_row)
with conn.cursor() as cur:
    # 1. Source config
    cur.execute('SELECT * FROM korespondensi_source_config LIMIT 10;')
    configs = cur.fetchall()
    print('=== SOURCE CONFIGS ===')
    for c in configs:
        print(json.dumps(c, default=str, indent=2))
        
    # 2. Sync runs
    cur.execute('SELECT * FROM korespondensi_sync_runs ORDER BY started_at DESC LIMIT 5;')
    runs = cur.fetchall()
    print('\n=== LAST SYNC RUNS ===')
    for r in runs:
        print(json.dumps(r, default=str, indent=2))
        
    # 3. Table counts
    print('\n=== ROW COUNTS ===')
    for tbl in ['korespondensi_raw_pool', 'surat_masuk_puu_internal', 'surat_masuk_puu_eksternal', 'surat_keluar_puu']:
        cur.execute(f'SELECT COUNT(*) as count FROM {tbl};')
        cnt = cur.fetchone()['count']
        print(f'{tbl}: {cnt}')

    # 4. Two latest samples from surat_keluar_puu
    cur.execute('''
        SELECT s.id, s.nomor_nd, s.tanggal_surat, s.hal, s.tujuan, s.status_pengiriman, r.posisi, s.created_at, s.updated_at
        FROM surat_keluar_puu s
        LEFT JOIN korespondensi_raw_pool r ON s.raw_pool_id = r.id
        WHERE s.nomor_nd ~* '/PUU\\s*$'
        ORDER BY s.tanggal_surat DESC NULLS LAST, s.id DESC
        LIMIT 2;
    ''')
    samples_keluar = cur.fetchall()
    print('\n=== 2 SAMPLE TERBARU SURAT KELUAR PUU ===')
    for idx, s in enumerate(samples_keluar, 1):
        print(f'Sample {idx}:', json.dumps(s, default=str, indent=2))

    # 5. Two latest samples from raw_pool (latest synchronized overall)
    cur.execute('''
        SELECT id, source_sheet, nomor_nd, tanggal_surat, hal, dari, posisi, disposisi, created_at, updated_at
        FROM korespondensi_raw_pool
        ORDER BY id DESC
        LIMIT 2;
    ''')
    samples_raw = cur.fetchall()
    print('\n=== 2 SAMPLE TERBARU RAW POOL ===')
    for idx, s in enumerate(samples_raw, 1):
        print(f'Raw Sample {idx}:', json.dumps(s, default=str, indent=2))
