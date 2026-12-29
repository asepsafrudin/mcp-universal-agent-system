#!/usr/bin/env python3
"""DRY-RUN perencana ingest paket telaah-sikerja-baru. Default: NO DB WRITE.
Opsional --check-db: hanya SELECT (read-only) untuk cek bentrok ID & hitung baris.
"""
import argparse, json, os, re, sys
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent
PII_PAT = re.compile(r'(?:\+62|62|0)8\d{7,12}|\b\d{18}\b|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
ALLOWED_NS = {'puu:regulasi:pencari','puu:legal:analyst','puu:dokumen:verifikator','shared_legal'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check-db', action='store_true', help='cek bentrok ID di DB (read-only, tanpa menulis)')
    args = ap.parse_args()

    manifest = json.loads((BASE/'manifest_ingest.json').read_text(encoding='utf-8'))
    chunks = [json.loads(l) for l in (BASE/'chunks.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    errors = []
    ids = [c['chunk_id'] for c in chunks]
    if len(ids) != len(set(ids)): errors.append('duplikasi chunk_id')
    if any(len(c['text']) > manifest['max_chars_per_chunk'] for c in chunks): errors.append('ada chunk > max_chars')
    if any(c['namespace'] not in ALLOWED_NS for c in chunks): errors.append('namespace tidak diizinkan')
    hits = []
    for c in chunks:
        blob = c['text'] + json.dumps({k:v for k,v in c.items() if k != 'text'}, ensure_ascii=False)
        if PII_PAT.search(blob): hits.append(c['chunk_id'])
    if hits: errors.append(f'PII terdeteksi pada {len(hits)} chunk: {hits[:5]}')

    plan = {
        'mode': 'DRY-RUN (tidak ada perubahan DB)',
        'jumlah_chunk_rencana': len(chunks),
        'total_karakter': sum(c['char_len'] for c in chunks),
        'per_namespace': dict(Counter(c['namespace'] for c in chunks)),
        'per_doc': dict(Counter(c['doc_id'] for c in chunks)),
        'embedding_model': manifest['embedding_rencana'],
        'langkah_sql_rencana': [
            'BEGIN;',
            "DELETE FROM knowledge_documents WHERE id LIKE 'tbs_20261229_%';  -- clean refresh scoped",
            f'INSERT INTO knowledge_documents (id, namespace, content, metadata, embedding) VALUES (...);  -- {len(chunks)} chunk, embedding 768-dim nomic-embed-text',
            'COMMIT;',
            '-- verifikasi: SELECT count(*) FROM knowledge_documents WHERE id LIKE tbs_20261229_%  -> harus = ' + str(len(chunks)),
        ],
        'safeguards': {'duplikasi': 'tidak ada' if not any('duplikasi' in e for e in errors) else 'ADA',
                        'max_chars': manifest['max_chars_per_chunk'], 'pii_check': 'PASSED' if not hits else 'FAILED'},
        'errors': errors,
    }
    if args.check_db and not errors:
        sys.path.insert(0, '/home/aseps/MCP/scripts')
        from load_env import load_env
        load_env()
        import psycopg2
        conn = psycopg2.connect(host=os.getenv('PG_HOST','localhost'), port=os.getenv('PG_PORT','5433'),
                                user=os.getenv('PG_USER','mcp_user'), password=os.getenv('POSTGRES_PASSWORD',''),
                                dbname='mcp_knowledge')
        conn.set_session(readonly=True)
        cur = conn.cursor()
        cur.execute("select count(*) from knowledge_documents where id like 'tbs_20261229_%'")
        existing = cur.fetchone()[0]
        cur.execute("select count(*) from information_schema.tables where table_name='knowledge_documents'")
        tbl = cur.fetchone()[0]
        cur.execute("select vector_dims(embedding) from knowledge_documents limit 1")
        dims = cur.fetchone()
        plan['cek_db'] = {'tabel_ada': bool(tbl), 'existing_chunk_prefix_tbs': existing,
                          'embedding_dims_database': dims[0] if dims else None,
                          'embeddable_ok': bool(dims and dims[0] == 768)}
        conn.close()

    out = BASE/'plan_ingest_dryrun.json'
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if errors: sys.exit(1)

if __name__ == '__main__':
    main()
