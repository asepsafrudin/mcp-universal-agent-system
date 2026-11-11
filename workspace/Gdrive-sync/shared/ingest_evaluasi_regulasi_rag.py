"""
Unified RAG Ingestion Service - Evaluasi & Saran Masukan Regulasi
Namespace Baku: 'evaluasi_regulasi'

Taksonomi Metadata 3-Tingkat (Future-Proof):
1. regulasi: {kode, nomor_tahun, tentang, tahap}
2. entitas_pengusul: {kategori, nama_instansi, subfolder_sumber}
3. dokumen_surat: {nomor_surat, tanggal_surat, perihal, penandatangan, tujuan_surat, sifat_surat, link_gdrive}

Isolasi Data:
- HANYA disimpan ke tabel `knowledge_documents` (PostgreSQL mcp_knowledge)
- 0 record dimasukkan ke korespondensi_raw_pool (data internal Ditjen Bangda steril)
"""
import os
import sys
import json
import requests
import psycopg
from dotenv import load_dotenv

# Load env
load_dotenv('/home/aseps/MCP/config/env/.env.workspace')
load_dotenv('/home/aseps/MCP/workspace/korespondensi-server/.env')

DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://mcp_user@localhost:5433/mcp_knowledge')
# Enforce local Ollama daemon for embeddings
OLLAMA_URL = 'http://localhost:11434'
EMBEDDING_MODEL = 'nomic-embed-text'
NAMESPACE = 'evaluasi_regulasi'

KL_JSON_PATH = '/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-kementerian/output/kompilasi_kementerian.json'
DAERAH_JSON_PATH = '/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/kompilasi.json'


def get_embedding(text: str):
    """Generate 768-dim vector embedding via local Ollama."""
    try:
        clean_text = text.strip()[:2500]
        resp = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBEDDING_MODEL, "prompt": clean_text},
            timeout=30
        )
        if resp.status_code == 200:
            return resp.json().get('embedding')
        else:
            print(f"      ⚠️ Ollama HTTP {resp.status_code}: {resp.text[:100]}")
    except Exception as e:
        print(f"      ⚠️ Embedding exception: {e}")
    return None


def process_entries(cur, entries, kategori_pengusul, regulasi_info):
    count = 0
    for idx, entry in enumerate(entries, 1):
        file_name = entry.get('file_name', '')
        fid = entry.get('file_id', '') or str(abs(hash(file_name)) % (10**9))
        file_url = entry.get('file_url', '')
        
        # Metadata parsing
        meta = entry.get('metadata_surat', entry.get('metadata', {}))
        subfolder = file_name.split('/')[0] if '/' in file_name else 'Umum'
        
        if kategori_pengusul == 'kementerian_lembaga':
            nama_instansi = meta.get('asal_lembaga') or subfolder
        else:
            nama_instansi = meta.get('asal_daerah') or subfolder

        no_surat = meta.get('nomor_surat') or meta.get('nomor', '-')
        tgl_surat = meta.get('tanggal_surat') or meta.get('tanggal', '-')
        perihal = meta.get('perihal', '-')
        penandatangan = meta.get('penandatangan', '-')
        tujuan = meta.get('tujuan_surat', 'Menteri Dalam Negeri / Dirjen Otonomi Daerah')
        sifat = meta.get('sifat_surat', 'Biasa')
        ringkasan = meta.get('ringkasan_surat', f"Dokumen saran/masukan dari {nama_instansi} terkait revisi UU Pemda.")

        print(f"  [{idx}/{len(entries)}] [{kategori_pengusul.upper()}] {nama_instansi} - {file_name}")

        # 1. Chunk Eksekutif / Surat & Pokok Masukan
        sarans = entry.get('isi_saran_summary', [])
        masukans = entry.get('isi_masukan_summary', [])
        saran_txt = "\n- ".join(sarans[:10]) if sarans else "Tidak ada catatan eksplisit."
        masukan_txt = "\n- ".join(masukans[:10]) if masukans else "Tidak ada catatan eksplisit."

        doc_summary_text = (
            f"DOKUMEN SARAN MASUKAN & EVALUASI REGULASI: {regulasi_info['nomor_tahun']}\n"
            f"Tentang: {regulasi_info['tentang']}\n"
            f"Kategori Pengusul: {kategori_pengusul.replace('_', ' ').title()}\n"
            f"Instansi / Daerah Pengusul: {nama_instansi}\n"
            f"Nomor Surat Dinas: {no_surat}\n"
            f"Tanggal Surat: {tgl_surat}\n"
            f"Perihal: {perihal}\n"
            f"Penandatangan: {penandatangan}\n"
            f"Tujuan Surat: {tujuan}\n"
            f"Sifat Surat: {sifat}\n"
            f"Ringkasan Pokok: {ringkasan}\n\n"
            f"POKOK REKOMENDASI / SARAN:\n- {saran_txt}\n\n"
            f"POKOK PERMASALAHAN / MASUKAN:\n- {masukan_txt}"
        )

        emb = get_embedding(doc_summary_text)
        if emb:
            doc_id = f"{regulasi_info['kode'].lower()}_{kategori_pengusul}_{fid}_summary"
            doc_meta = {
                "regulasi": regulasi_info,
                "entitas_pengusul": {
                    "kategori": kategori_pengusul,
                    "nama_instansi": nama_instansi,
                    "subfolder_sumber": subfolder
                },
                "dokumen_surat": {
                    "nomor_surat": no_surat,
                    "tanggal_surat": tgl_surat,
                    "perihal": perihal,
                    "penandatangan": penandatangan,
                    "tujuan_surat": tujuan,
                    "sifat_surat": sifat,
                    "link_gdrive": file_url
                },
                "materi_muatan": {
                    "tipe_chunk": "executive_summary",
                    "ringkasan_pokok": ringkasan
                },
                "source_file": file_name
            }
            emb_str = "[" + ",".join(str(f) for f in emb) + "]"
            cur.execute("""
                INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                VALUES (%s, %s, %s::vector, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    namespace = EXCLUDED.namespace;
            """, (doc_id, doc_summary_text, emb_str, json.dumps(doc_meta), NAMESPACE))
            count += 1

        # 2. Chunk Detail Per-Bidang / Urusan & Komparasi Norma
        sections = entry.get('sections', [])
        for s_idx, sec in enumerate(sections, 1):
            bidang_name = sec.get('bidang', 'Umum')
            points = sec.get('points', [])
            if not points:
                continue

            points_lines = []
            for p in points:
                p_parts = []
                if p.get('substansi'): p_parts.append(f"Substansi/Pasal: {p['substansi']}")
                if p.get('permasalahan'): p_parts.append(f"Permasalahan: {p['permasalahan']}")
                if p.get('rekomendasi'): p_parts.append(f"Rekomendasi Norma: {p['rekomendasi']}")
                if p.get('keterangan'): p_parts.append(f"Keterangan: {p['keterangan']}")
                points_lines.append(" | ".join(p_parts))

            sec_text = (
                f"DETAIL BUTIR USULAN NORMA & MASALAH - {regulasi_info['nomor_tahun']}\n"
                f"Instansi / Daerah: {nama_instansi} ({kategori_pengusul.replace('_', ' ').title()})\n"
                f"Surat: {no_surat} ({tgl_surat}) - {perihal}\n"
                f"Bidang / Urusan: {bidang_name}\n"
                f"Daftar Poin Usulan:\n" + "\n".join(f"- {l}" for l in points_lines)
            )

            sec_emb = get_embedding(sec_text)
            if sec_emb:
                sec_id = f"{regulasi_info['kode'].lower()}_{kategori_pengusul}_{fid}_sec_{s_idx}"
                sec_meta = {
                    "regulasi": regulasi_info,
                    "entitas_pengusul": {
                        "kategori": kategori_pengusul,
                        "nama_instansi": nama_instansi,
                        "subfolder_sumber": subfolder
                    },
                    "dokumen_surat": {
                        "nomor_surat": no_surat,
                        "tanggal_surat": tgl_surat,
                        "perihal": perihal,
                        "penandatangan": penandatangan,
                        "tujuan_surat": tujuan,
                        "sifat_surat": sifat,
                        "link_gdrive": file_url
                    },
                    "materi_muatan": {
                        "tipe_chunk": "section_detail",
                        "bidang_urusan": bidang_name,
                        "jumlah_poin": len(points)
                    },
                    "source_file": file_name
                }
                sec_emb_str = "[" + ",".join(str(f) for f in sec_emb) + "]"
                cur.execute("""
                    INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                    VALUES (%s, %s, %s::vector, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        namespace = EXCLUDED.namespace;
                """, (sec_id, sec_text, sec_emb_str, json.dumps(sec_meta), NAMESPACE))
                count += 1

    return count


def main():
    print("=" * 75)
    print(f"UNIFIED RAG INGESTION — EVALUASI REGULASI (Namespace: '{NAMESPACE}')")
    print(f"PostgreSQL Database: {DATABASE_URL}")
    print(f"Embedding Engine   : {EMBEDDING_MODEL} @ {OLLAMA_URL}")
    print("=" * 75)

    regulasi_uu23 = {
        "kode": "UU_23_2014",
        "nomor_tahun": "UU No. 23 Tahun 2014",
        "tentang": "Pemerintahan Daerah",
        "tahap": "evaluasi_perubahan"
    }

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # Idempotent cleanup for this specific regulation within namespace
            cur.execute("""
                DELETE FROM knowledge_documents 
                WHERE namespace = %s AND metadata->'regulasi'->>'kode' = %s;
            """, (NAMESPACE, regulasi_uu23['kode']))
            print(f"🧹 Membersihkan dokumen lama di namespace '{NAMESPACE}' untuk {regulasi_uu23['kode']}...")

            # 1. Ingest Data K/L
            kl_count = 0
            if os.path.exists(KL_JSON_PATH):
                print(f"\n📂 [FASE 1] Memproses 36 Dokumen KEMENTERIAN / LEMBAGA...")
                with open(KL_JSON_PATH, 'r', encoding='utf-8') as fh:
                    kl_data = json.load(fh)
                kl_count = process_entries(cur, kl_data, 'kementerian_lembaga', regulasi_uu23)
            else:
                print(f"⚠️ File K/L tidak ditemukan di {KL_JSON_PATH}")

            # 2. Ingest Data Daerah
            daerah_count = 0
            if os.path.exists(DAERAH_JSON_PATH):
                print(f"\n📂 [FASE 2] Memproses 18 Dokumen PEMERINTAH DAERAH...")
                with open(DAERAH_JSON_PATH, 'r', encoding='utf-8') as fh:
                    daerah_data = json.load(fh)
                daerah_count = process_entries(cur, daerah_data, 'pemda', regulasi_uu23)
            else:
                print(f"⚠️ File Daerah tidak ditemukan di {DAERAH_JSON_PATH}")

            conn.commit()

    total = kl_count + daerah_count
    print("\n" + "=" * 75)
    print(f"✅ INGEST SELESAI!")
    print(f"   - Total Vektor Terdaftar: {total} chunks")
    print(f"   - Masukan K/L            : {kl_count} chunks")
    print(f"   - Masukan Pemda          : {daerah_count} chunks")
    print(f"   - Namespace Target       : '{NAMESPACE}'")
    print(f"   - Safeguard Terpenuhi    : 0 baris ke korespondensi_raw_pool (data Bangda bersih).")
    print("=" * 75)


if __name__ == '__main__':
    main()
