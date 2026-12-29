#!/usr/bin/env python3
"""Remediasi PII namespace organisasi_bangda — Opsi A (redaksi + re-embed).
Default: PREVIEW (tidak menulis DB). Apply hanya dengan --confirm dan env PII_HASH_PEPPER.
"""
import argparse, hashlib, json, os, re, sys, urllib.request
from pathlib import Path

BASE = Path('/home/aseps/MCP/storage/reports/telaah-sikerja-baru-20261229')
BACKUP = Path('/home/aseps/MCP/storage/backups/remediasi-organisasi_bangda-20261229.jsonl')
BACKUP_META = BACKUP.with_suffix('.meta.json')
NS = 'organisasi_bangda'
OLLAMA_URL = 'http://127.0.0.1:11434/api/embed'
MODEL = 'nomic-embed-text'

sys.path.insert(0, '/home/aseps/MCP/scripts')
from load_env import load_env
load_env()
import psycopg2

PII_PAT = re.compile(r'(?<![0-9])[0-9]{18}(?![0-9])|(?:[+]62|62|0)8[0-9]{7,12}(?![0-9])|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}')

def conn():
    c = psycopg2.connect(host=os.getenv('PG_HOST','localhost'), port=os.getenv('PG_PORT','5433'),
                         user=os.getenv('PG_USER','mcp_user'), password=os.getenv('POSTGRES_PASSWORD',''),
                         dbname='mcp_knowledge')
    return c

def embed(text):
    data = json.dumps({'model': MODEL, 'input': text}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode())
    e = d.get('embeddings') or ([d['embedding']] if 'embedding' in d else None)
    if not e: raise RuntimeError('embedding kosong')
    return e[0]

def redact(rid, content, md, pepper):
    if isinstance(md, str): md = json.loads(md) if md else {}
    md = dict(md or {})
    nama = md.get('nama_pegawai'); nip = md.get('nip')
    c = content or ''
    if nama not in (None, ''): c = c.replace(str(nama), '[NAMA]')
    if nip not in (None, ''): c = c.replace(str(nip), '[NIP]')
    c = re.sub(r'(?<![0-9])[0-9]{18}(?![0-9])', '[NIP]', c)
    c = re.sub(r'(?:[+]62|62|0)8[0-9]{7,12}(?![0-9])', '[TELEPON]', c)
    c = re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}', '[EMAIL]', c)
    nmd = {k:v for k,v in md.items() if k not in ('nama_pegawai','nip')}
    seed = str(nip) if nip not in (None, '') else str(rid)
    new_id = 'tjar_2026_' + hashlib.sha256((seed + '|' + pepper).encode()).hexdigest()[:16]
    return new_id, c, nmd

def fetch(c):
    cur = c.cursor()
    cur.execute("select id, content, metadata from knowledge_documents where namespace=%s order by id", (NS,))
    return cur.fetchall()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--confirm', action='store_true', help='jalankan UPDATE (butuh backup & PII_HASH_PEPPER)')
    args = ap.parse_args()
    pepper = os.getenv('PII_HASH_PEPPER', '')
    preview_mode = not args.confirm

    c = conn()
    if preview_mode:
        c.set_session(readonly=True)
    rows = fetch(c)

    if args.confirm:
        if not pepper:
            print('GAGAL: PII_HASH_PEPPER belum diset di env'); sys.exit(2)
        if not BACKUP.exists():
            print('GAGAL: backup tidak ditemukan:', BACKUP); sys.exit(3)
        bmeta = json.loads(BACKUP_META.read_text(encoding='utf-8')) if BACKUP_META.exists() else {}
        if bmeta.get('rows') != len(rows):
            print('GAGAL: jumlah baris backup != DB:', bmeta.get('rows'), len(rows)); sys.exit(4)
    else:
        pepper = pepper or 'PREVIEW_NOT_FINAL'

    plan = []
    new_ids = set(); dup = []
    for rid, content, md in rows:
        nid, nc, nmd = redact(rid, content, md, pepper)
        if nid in new_ids: dup.append(nid)
        new_ids.add(nid)
        plan.append((rid, nid, nc, nmd))
    if dup:
        print('GAGAL: id baru duplikat:', len(dup)); sys.exit(5)

    residual = sum(1 for _,_,nc,nmd in plan if PII_PAT.search(nc) or PII_PAT.search(json.dumps(nmd, ensure_ascii=False)))
    summary = {
        'mode': 'PREVIEW' if preview_mode else 'APPLY',
        'rows': len(plan), 'new_ids_unik': len(new_ids),
        'residual_pii_hits': residual,
        'pepper_sumber': 'env' if os.getenv('PII_HASH_PEPPER') else ('dummy-preview' if preview_mode else 'tidak-ada'),
        'backup': str(BACKUP) if BACKUP.exists() else None,
    }

    if preview_mode:
        rid, nid, nc, nmd = plan[0]
        summary['contoh'] = {'id_lama_pola':'tim_kerja_2026_<NIP>', 'id_baru': nid,
                             'content_redacted': nc, 'metadata_keys': sorted(nmd.keys())}
        summary['sample_new_id_not_final'] = nid
        (BASE/'remediasi_organisasi_bangda_preview.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        if residual: print('PERINGATAN: ada residual PII'); sys.exit(6)
        c.close(); return

    # APPLY (butuh --confirm)
    cur = c.cursor()
    try:
        cur.execute("select count(*) from knowledge_documents where namespace=%s", (NS,))
        if cur.fetchone()[0] != len(plan): raise RuntimeError('jumlah baris berubah sebelum apply')
        done = 0
        for rid, nid, nc, nmd in plan:
            emb = embed(nc)
            cur.execute("update knowledge_documents set id=%s, content=%s, metadata=%s, embedding=%s::vector where id=%s and namespace=%s",
                        (nid, nc, json.dumps(nmd, ensure_ascii=False), '[' + ','.join(str(x) for x in emb) + ']', rid, NS))
            if cur.rowcount != 1: raise RuntimeError(f'update gagal rowcount {cur.rowcount}')
            done += 1
            if done % 50 == 0: print('progress:', done, '/', len(plan))
        # verifikasi dalam transaksi
        cur.execute("select count(*) from knowledge_documents where namespace=%s", (NS,))
        cnt = cur.fetchone()[0]
        cur.execute("select count(*) from knowledge_documents where namespace=%s and (content ~ %s or content ~ %s or content ~ %s)",
                    (NS, r'(?<![0-9])[0-9]{18}(?![0-9])', r'(?:[+]62|62|0)8[0-9]{7,12}(?![0-9])', r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}'))
        res = cur.fetchone()[0]
        cur.execute("select count(*) from knowledge_documents where namespace=%s and (metadata ? 'nip' or metadata ? 'nama_pegawai')", (NS,))
        meta_pii = cur.fetchone()[0]
        if cnt != len(plan) or res != 0 or meta_pii != 0:
            raise RuntimeError(f'verifikasi gagal: count={cnt} residual={res} meta_pii={meta_pii}')
        c.commit()
        out = {'mode':'APPLY','status':'COMMITTED','rows_updated':done,'verifikasi':{'count':cnt,'residual_pii':res,'metadata_pii':meta_pii},'backup':str(BACKUP)}
        (BASE/'remediasi_organisasi_bangda_apply_log.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except Exception as e:
        c.rollback(); print('GAGAL, ROLLBACK:', e); sys.exit(7)
    finally:
        c.close()

if __name__ == '__main__':
    main()
