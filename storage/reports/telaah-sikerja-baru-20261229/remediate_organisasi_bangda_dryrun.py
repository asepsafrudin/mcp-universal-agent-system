#!/usr/bin/env python3
"""DRY-RUN analisis & rencana remediasi PII namespace organisasi_bangda (READ-ONLY).
Tidak ada UPDATE/DELETE/INSERT. Hanya SELECT + penulisan rencana JSON.
"""
import json, os, re, sys, hashlib, urllib.request
from pathlib import Path
sys.path.insert(0, '/home/aseps/MCP/scripts')
from load_env import load_env
load_env()
import psycopg2

OUT = Path('/home/aseps/MCP/storage/reports/telaah-sikerja-baru-20261229/remediasi_organisasi_bangda_plan.json')
NS = 'organisasi_bangda'

conn = psycopg2.connect(host=os.getenv('PG_HOST','localhost'), port=os.getenv('PG_PORT','5433'),
                        user=os.getenv('PG_USER','mcp_user'), password=os.getenv('POSTGRES_PASSWORD',''),
                        dbname='mcp_knowledge')
conn.set_session(readonly=True)
cur = conn.cursor()

cur.execute("select count(*) from knowledge_documents where namespace=%s", (NS,))
total = cur.fetchone()[0]
cur.execute("select count(*) from knowledge_documents where namespace=%s and id like 'tim_kerja_%%'", (NS,))
id_tim = cur.fetchone()[0]
cur.execute("select count(*) from knowledge_documents where namespace=%s and content ~ '[0-9]{18}'", (NS,))
content_nip = cur.fetchone()[0]
cur.execute("select count(*) from knowledge_documents where namespace=%s and metadata ? 'nip'", (NS,))
meta_nip = cur.fetchone()[0]
cur.execute("select count(*) from knowledge_documents where namespace=%s and metadata ? 'nama_pegawai'", (NS,))
meta_nama = cur.fetchone()[0]
cur.execute("select count(distinct metadata->>'nip') from knowledge_documents where namespace=%s", (NS,))
uniq_nip = cur.fetchone()[0]
pat_phone = r'(?<![0-9])(?:\+62|62|0)8[0-9]{7,12}(?![0-9])'
pat_email = r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
cur.execute("select count(*) from knowledge_documents where namespace=%s and (content ~ %s or content ~ %s)", (NS, pat_phone, pat_email))
phone_email = cur.fetchone()[0]
cur.execute("select vector_dims(embedding) from knowledge_documents where namespace=%s limit 1", (NS,))
dims = cur.fetchone()
cur.execute("select count(*) from knowledge_documents where namespace=%s and content is null", (NS,))
null_content = cur.fetchone()[0]
conn.close()

# cek Ollama
ollama_ok = False; models = []
try:
    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=3) as r:
        data = json.loads(r.read().decode())
        models = [m.get('name') for m in data.get('models', [])]
        ollama_ok = any('nomic-embed-text' in (m or '') for m in models)
except Exception as e:
    err = str(e)

pepper_set = bool(os.getenv('PII_HASH_PEPPER'))

plan = {
  'mode': 'DRY-RUN READ-ONLY — tidak ada perubahan data',
  'target_namespace': NS,
  'snapshot': {
    'total_rows': total,
    'rows_id_prefix_tim_kerja_2026_': id_tim,
    'rows_content_mengandung_NIP_18_digit': content_nip,
    'rows_metadata_punya_nip': meta_nip,
    'rows_metadata_punya_nama_pegawai': meta_nama,
    'distinct_nip': uniq_nip,
    'rows_content_mengandung_telepon_atau_email': phone_email,
    'embedding_dims': dims[0] if dims else None,
    'content_null': null_content,
  },
  'opsi_remediasi': [
    {'opsi':'A — Redaksi + re-embed (disarankan)',
     'ringkas':'Ganti id berbasis NIP menjadi hash, buang nama/NIP dari content & metadata, re-embed 768-dim nomic-embed-text',
     'kelebihan':'PII hilang; kegunaan RAG (unit/tim/peran/jabatan/SK) tetap','kekurangan':'perlu 368 re-embed; perlu pepper & backup',
     'rows_terdampak': total},
    {'opsi':'B — Hapus namespace organisasi_bangda',
     'ringkas':'DELETE seluruh 368 chunk bila data master sudah ada di tabel relasional master_tim_kerja_bangda_2026',
     'kelebihan':'paling bersih, cepat','kekurangan':'RAG kehilangan konteks tim kerja; tidak reversibel tanpa backup',
     'rows_terdampak': total},
    {'opsi':'C — ACL/namespace terbatas saja',
     'ringkas':'Pindahkan ke namespace ber-ACL/RLS tanpa redaksi',
     'kelebihan':'cepat','kekurangan':'PII tetap ada di DB — tidak memenuhi tujuan minimisasi data; TIDAK disarankan',
     'rows_terdampak': total},
  ],
  'rencana_opsi_A': {
    'prasyarat': ['backup scoped tabel (JSONL/CSV + pg_dump) ke storage/backups/', 'PII_HASH_PEPPER diset di env (tidak hardcode)', 'Ollama + model nomic-embed-text aktif', 'persetujuan eksplisit pengguna'],
    'langkah': [
      '1. SELECT 368 baris -> tulis backup: storage/backups/remediasi-organisasi_bangda-<ts>.jsonl (perm -600)',
      '2. BEGIN; hitung checksum content/metadata sebelum',
      '3. UPDATE per baris: id baru = tjar_2026_<sha256(nip||pepper)[:16]>, content = teks personel tanpa nama/NIP (placeholder), metadata = metadata tanpa kunci nama_pegawai & nip',
      '4. Re-embed 368 content dengan nomic-embed-text 768-dim (Ollama)',
      '5. Verifikasi: count=368; tidak ada regex NIP/telepon/email; metadata keys tidak memuat nama_pegawai/nip',
      '6. RAG sanity test knowledge_search namespace organisasi_bangda',
      '7. COMMIT; rollback tersedia dari backup bila gagal',
    ],
    'id_scheme': 'tjar_2026_<sha256(nip + PII_HASH_PEPPER)[:16]>',
    'metadata_dipertahankan': ['unit_kerja','sub_unit','tim_kerja','peran','pangkat_golongan','jabatan','status_asn','sk_nomor','sk_tanggal','source_file'],
    'metadata_dihapus': ['nama_pegawai','nip'],
    'estimasi_reembed': total,
  },
  'prasyarat_lingkungan': {
    'PII_HASH_PEPPER_set': pepper_set,
    'ollama_ok': ollama_ok,
    'models_tersedia_sample': models[:10],
  },
  'gate': 'Eksekusi hanya setelah backup + persetujuan eksplisit pengguna (invariant DB destruktif dua langkah).'
}
OUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(plan, ensure_ascii=False, indent=2))
