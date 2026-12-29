#!/usr/bin/env python3
"""APPLY ingest paket ingest_ready (telaah-sikerja-baru-20261229) ke mcp_knowledge.
Butuh --confirm. Clean refresh scoped prefix tbs_20261229_, embedding 768-dim nomic-embed-text.
"""
import argparse, datetime, hashlib, json, os, re, sys, urllib.request
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent
PREFIX = 'tbs_20261229_'
OLLAMA_URL = 'http://127.0.0.1:11434/api/embed'
MODEL = 'nomic-embed-text'
ALLOWED_NS = {'puu:regulasi:pencari','puu:legal:analyst','puu:dokumen:verifikator','shared_legal'}
PII_PAT = re.compile(r'(?<![0-9])[0-9]{18}(?![0-9])|(?<![0-9])(?:[+]62|62|0)8[0-9]{7,12}(?![0-9])|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}')

sys.path.insert(0, '/home/aseps/MCP/scripts')
from load_env import load_env
load_env()
import psycopg2

def embed(text):
    data = json.dumps({'model': MODEL, 'input': text}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode())
    e = d.get('embeddings') or ([d['embedding']] if 'embedding' in d else None)
    if not e: raise RuntimeError('embedding kosong')
    return e[0]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--confirm', action='store_true')
    args = ap.parse_args()
    if not args.confirm:
        print('Gunakan --confirm untuk apply'); sys.exit(1)

    manifest = json.loads((BASE/'manifest_ingest.json').read_text(encoding='utf-8'))
    chunks = [json.loads(l) for l in (BASE/'chunks.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    ids = [c['chunk_id'] for c in chunks]
    assert len(ids) == len(set(ids)), 'duplikasi chunk_id'
    assert all(c['namespace'] in ALLOWED_NS for c in chunks), 'namespace tidak sah'
    assert all(len(c['text']) <= manifest['max_chars_per_chunk'] for c in chunks), 'chunk > max_chars'
    for c in chunks:
        blob = c['text'] + json.dumps({k:v for k,v in c.items() if k != 'text'}, ensure_ascii=False)
        assert not PII_PAT.search(blob), f"PII pada {c['chunk_id']}"

    conn = psycopg2.connect(host=os.getenv('PG_HOST','localhost'), port=os.getenv('PG_PORT','5433'),
                            user=os.getenv('PG_USER','mcp_user'), password=os.getenv('POSTGRES_PASSWORD',''),
                            dbname='mcp_knowledge')
    cur = conn.cursor()
    try:
        # uji embedding pertama sebelum mulai
        dims = len(embed('uji'))
        if dims != 768: raise RuntimeError(f'dimensi embedding {dims} != 768')
        cur.execute("delete from knowledge_documents where id like %s", (PREFIX + '%',))
        deleted = cur.rowcount
        now = datetime.datetime.utcnow().isoformat() + 'Z'
        done = 0
        for c in chunks:
            emb = embed(c['text'])
            meta = {k:v for k,v in c.items() if k not in ('text',)}
            meta.update({'ingested_at': now, 'ingest_package': 'telaah-sikerja-baru-20261229'})
            cur.execute(
                "insert into knowledge_documents (id, namespace, content, metadata, embedding) values (%s,%s,%s,%s,%s::vector)",
                (c['chunk_id'], c['namespace'], c['text'], json.dumps(meta, ensure_ascii=False), '[' + ','.join(str(x) for x in emb) + ']')
            )
            done += 1
            if done % 25 == 0: print('progress:', done, '/', len(chunks))
        # verifikasi dalam transaksi
        cur.execute("select count(*) from knowledge_documents where id like %s", (PREFIX + '%',))
        cnt = cur.fetchone()[0]
        cur.execute("select namespace, count(*) from knowledge_documents where id like %s group by 1 order by 1", (PREFIX + '%',))
        ns_counts = dict(cur.fetchall())
        cur.execute("select count(*) from knowledge_documents where id like %s and (content ~ %s or content ~ %s or content ~ %s)",
                    (PREFIX + '%', r'(?<![0-9])[0-9]{18}(?![0-9])', r'(?<![0-9])(?:[+]62|62|0)8[0-9]{7,12}(?![0-9])', r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}'))
        res = cur.fetchone()[0]
        cur.execute("select count(distinct id) from knowledge_documents where id like %s", (PREFIX + '%',))
        distinct = cur.fetchone()[0]
        if cnt != len(chunks) or res != 0 or distinct != len(chunks):
            raise RuntimeError(f'verifikasi gagal: count={cnt} distinct={distinct} residual={res}')
        conn.commit()
        out = {'mode':'APPLY','status':'COMMITTED','ingested':done,'deleted_existing':deleted,
               'verifikasi':{'count_prefix':cnt,'distinct_id':distinct,'residual_pii':res,'namespace_counts':ns_counts},
               'embedding_dims_tested':dims,'model':MODEL,'package':'telaah-sikerja-baru-20261229'}
        (BASE/'apply_ingest_log.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except Exception as e:
        conn.rollback(); print('GAGAL, ROLLBACK:', e); sys.exit(2)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
