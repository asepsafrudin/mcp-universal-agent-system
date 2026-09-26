#!/usr/bin/env python3
"""
RAG Processing Pipeline: Rakor Pertumbuhan Ekonomi
Mengekstrak teks halaman PDF & slide PPTX ke tabel knowledge_rakor_documents & knowledge_rakor_nodes.
Dijadwalkan otomatis pukul 23:00 (11:00 PM).
"""
import os
import sys
import fitz # PyMuPDF
import pptx
import time
import json

sys.path.insert(0, '/home/aseps/MCP')
from scripts.etl.db_helper import get_connection

def process_pdf(conn, filepath, kategori, pulau=None):
    cur = conn.cursor()
    filename = os.path.basename(filepath)
    file_size = os.path.getsize(filepath)

    doc = fitz.open(filepath)
    total_pages = len(doc)

    print(f"📖 [PDF] Memproses {filename} ({total_pages} halaman)...")

    # Registrasi dokumen
    cur.execute("""
        INSERT INTO knowledge_rakor_documents (
            nama_file, file_type, file_path, kategori, pulau, total_pages_or_slides, file_size_bytes
        ) VALUES (%s, 'pdf', %s, %s, %s, %s, %s)
        ON CONFLICT (nama_file) DO UPDATE SET
            total_pages_or_slides = EXCLUDED.total_pages_or_slides,
            kategori = EXCLUDED.kategori,
            pulau = EXCLUDED.pulau
        RETURNING id;
    """, (filename, filepath, kategori, pulau, total_pages, file_size))
    doc_id = cur.fetchone()[0]

    # Hapus node lama jika ada
    cur.execute("DELETE FROM knowledge_rakor_nodes WHERE doc_id = %s;", (doc_id,))

    # Ekstraksi per halaman
    for page_idx in range(total_pages):
        page = doc[page_idx]
        text = page.get_text("text").strip()
        if not text:
            continue

        token_est = len(text.split())
        metadata = {
            "source_type": "pdf",
            "page_no": page_idx + 1,
            "filename": filename,
            "kategori": kategori,
            "pulau": pulau
        }

        cur.execute("""
            INSERT INTO knowledge_rakor_nodes (
                doc_id, node_index, section_title, content_text, token_count, metadata
            ) VALUES (%s, %s, %s, %s, %s, %s);
        """, (doc_id, page_idx + 1, f"Halaman {page_idx + 1}", text, token_est, json.dumps(metadata)))

    doc.close()
    conn.commit()
    cur.close()

def process_pptx(conn, filepath, kategori, pulau=None):
    cur = conn.cursor()
    filename = os.path.basename(filepath)
    file_size = os.path.getsize(filepath)

    prs = pptx.Presentation(filepath)
    total_slides = len(prs.slides)

    print(f"📊 [PPTX] Memproses {filename} ({total_slides} slide)...")

    cur.execute("""
        INSERT INTO knowledge_rakor_documents (
            nama_file, file_type, file_path, kategori, pulau, total_pages_or_slides, file_size_bytes
        ) VALUES (%s, 'pptx', %s, %s, %s, %s, %s)
        ON CONFLICT (nama_file) DO UPDATE SET
            total_pages_or_slides = EXCLUDED.total_pages_or_slides,
            kategori = EXCLUDED.kategori,
            pulau = EXCLUDED.pulau
        RETURNING id;
    """, (filename, filepath, kategori, pulau, total_slides, file_size))
    doc_id = cur.fetchone()[0]

    cur.execute("DELETE FROM knowledge_rakor_nodes WHERE doc_id = %s;", (doc_id,))

    for slide_idx, slide in enumerate(prs.slides):
        slide_texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    line = paragraph.text.strip()
                    if line:
                        slide_texts.append(line)

        combined_text = "\n".join(slide_texts).strip()
        if not combined_text:
            continue

        token_est = len(combined_text.split())
        title_text = slide_texts[0] if slide_texts else f"Slide {slide_idx + 1}"
        metadata = {
            "source_type": "pptx",
            "slide_no": slide_idx + 1,
            "filename": filename,
            "kategori": kategori,
            "pulau": pulau
        }

        cur.execute("""
            INSERT INTO knowledge_rakor_nodes (
                doc_id, node_index, section_title, content_text, token_count, metadata
            ) VALUES (%s, %s, %s, %s, %s, %s);
        """, (doc_id, slide_idx + 1, title_text[:200], combined_text, token_est, json.dumps(metadata)))

    conn.commit()
    cur.close()

def main():
    print("=================================================================")
    print("🌙 MEMULAI PROSES RAG PIPELINE DOKUMEN RAKOR PERTUMBUHAN EKONOMI")
    print("=================================================================")
    start_time = time.time()
    conn = get_connection()
    base_dir = '/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Rakor Pertumbuhan Ekonomi'

    # 1. Dokumen Root PDF & PPTX
    for f in os.listdir(base_dir):
        fp = os.path.join(base_dir, f)
        if os.path.isfile(fp):
            if f.endswith('.pdf'):
                kat = 'Panduan_Website' if 'WEBSITE' in f.upper() else 'Panduan_Verifikator' if 'VERIFIKATOR' in f.upper() else 'Dokumen_Acara'
                process_pdf(conn, fp, kat)
            elif f.endswith('.pptx'):
                process_pptx(conn, fp, 'Paparan_Kebijakan')

    # 2. Paparan Koordinator Pulau
    pulau_dir = os.path.join(base_dir, 'Paparan Koordinator Pulau')
    if os.path.exists(pulau_dir):
        for f in os.listdir(pulau_dir):
            fp = os.path.join(pulau_dir, f)
            pulau_name = f.replace('.pptx', '').replace('Paparan', '').strip()
            if f.endswith('.pptx'):
                process_pptx(conn, fp, 'Paparan_Pulau', pulau_name)
            elif f.endswith('.pdf'):
                process_pdf(conn, fp, 'Paparan_Pulau', pulau_name)

    # 3. Bahan Fasilitator & Narasumber
    for sub in ['Bahan Fasilitator', 'Bahan Narasumber']:
        sub_p = os.path.join(base_dir, sub)
        if os.path.exists(sub_p):
            for root, dirs, files in os.walk(sub_p):
                for f in files:
                    fp = os.path.join(root, f)
                    kat_name = sub.replace(' ', '_')
                    if f.endswith('.pdf'):
                        process_pdf(conn, fp, kat_name)
                    elif f.endswith('.pptx'):
                        process_pptx(conn, fp, kat_name)

    # Summary
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM knowledge_rakor_documents;")
    d_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM knowledge_rakor_nodes;")
    n_cnt = cur.fetchone()[0]
    cur.close()
    conn.close()

    elapsed = time.time() - start_time
    print(f"\n✨ Selesai dalam {elapsed:.2f} detik.")
    print(f"📊 Total Terindeks: {d_cnt} Dokumen | {n_cnt} Chunks/Slide Halaman.")

if __name__ == '__main__':
    main()
