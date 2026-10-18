"""
daerah_pgvector_ingester.py
---------------------------
Pipeline Ingesti dan Vektorisasi Berkas Masukan Daerah ke PostgreSQL pgvector.
Menerapkan protokol Clean Refresh dan 3-Tier Structure-Aware Chunking.
"""

import os
import re
import sys
import json
import time
import glob
import argparse
import urllib.request
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    import yaml
except ImportError:
    yaml = None

try:
    import psycopg2
except ImportError:
    psycopg2 = None


class DaerahPgvectorIngester:
    """Mesin ingesti berkas masukan daerah ke PostgreSQL pgvector dengan isolasi namespace."""

    TARGET_NAMESPACE = "puu:regulasi:pencari"
    EMBEDDING_MODEL = "nomic-embed-text"

    def __init__(self, db_url: Optional[str] = None, ollama_url: str = "http://127.0.0.1:11434"):
        self.db_url = db_url or self._resolve_default_db_url()
        self.ollama_url = ollama_url

    @staticmethod
    def _resolve_default_db_url() -> str:
        """Membaca konfigurasi DB dari env atau file konfigurasi kanonik .env.core."""
        if os.getenv("DATABASE_URL"):
            return os.getenv("DATABASE_URL")

        env_core_path = "/home/aseps/MCP/config/env/.env.core"
        if os.path.exists(env_core_path):
            env_vars = {}
            with open(env_core_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_vars[k.strip()] = v.strip().strip("'\"")

            user = env_vars.get("POSTGRES_USER", "mcp_user")
            pwd = env_vars.get("POSTGRES_PASSWORD", "mcp_password")
            host = env_vars.get("POSTGRES_HOST", "localhost")
            port = env_vars.get("POSTGRES_PORT", "5433")
            db = env_vars.get("POSTGRES_DB", "mcp_knowledge")
            return f"postgresql://{user}:{pwd}@{host}:{port}/{db}"

        return "postgresql://mcp_user:mcp_password@localhost:5433/mcp_knowledge"

    def get_embedding(self, text: str, retries: int = 3) -> List[float]:
        """Menghasilkan vector embedding 768-dimensi via Ollama nomic-embed-text."""
        sanitized = " ".join(text.split())[:2000]
        payload = json.dumps({"model": self.EMBEDDING_MODEL, "prompt": sanitized}).encode("utf-8")

        for attempt in range(retries):
            try:
                req = urllib.request.Request(
                    f"{self.ollama_url}/api/embeddings",
                    data=payload,
                    headers={"Content-Type": "application/json"}
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    return data.get("embedding", [])
            except Exception:
                if attempt < retries - 1:
                    time.sleep(1)
                else:
                    return []
        return []

    @classmethod
    def parse_markdown_to_chunks(cls, fpath: str) -> List[Dict[str, Any]]:
        """
        Membedah berkas Markdown kanonik daerah ke dalam 3 hierarki chunk:
        - Tier 1: Overview Chunk (Kop surat, nomor, perihal, penandatangan)
        - Tier 2: Matriks Kewenangan Chunk (1 sub-urusan per chunk)
        - Tier 3: Usulan Substansi / Kajian Yuridis Chunk (Paragraf pertimbangan hukum)
        """
        with open(fpath, "r", encoding="utf-8") as f:
            text = f.read()

        fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
        if not fm_match:
            return []

        fm_raw, body = fm_match.group(1), fm_match.group(2)
        meta = {}
        if yaml is not None:
            try:
                meta = yaml.safe_load(fm_raw) or {}
            except Exception:
                meta = {}

        try:
            doc_index = int(meta.get("nomor_dokumen") or meta.get("index") or os.path.basename(fpath)[:2])
        except (ValueError, TypeError):
            doc_index = 0

        daerah = meta.get("asal_daerah", "Pemerintah Daerah")
        tingkat = meta.get("tingkat_daerah", "Daerah")
        jenis = meta.get("jenis_dokumen") or meta.get("jenis_naskah", "Usulan Daerah")
        no_surat = meta.get("nomor_surat", "-")
        tgl_surat = meta.get("tanggal_surat", "-")
        perihal = meta.get("perihal", "-")
        penandatangan = meta.get("penandatangan", "-")
        fname = os.path.basename(fpath)

        chunks: List[Dict[str, Any]] = []

        # 1. Tier 1: Overview Chunk
        overview_text = f"DOKUMEN SARAN MASUKAN PEMERINTAH DAERAH (REVISI UU 23/2014) - BERKAS {doc_index:02d}\n"
        overview_text += f"Pemerintah Daerah: {daerah}\n"
        overview_text += f"Tingkat: {tingkat}\n"
        overview_text += f"Jenis Dokumen: {jenis}\n"
        overview_text += f"Nomor Surat: {no_surat}\n"
        overview_text += f"Tanggal: {tgl_surat}\n"
        overview_text += f"Perihal: {perihal}\n"
        overview_text += f"Penandatangan: {penandatangan}\n"

        chunks.append({
            "id": f"daerah_sarmak_{doc_index:02d}_overview",
            "content": overview_text,
            "metadata": {
                "kategori": "saran_masukan_daerah",
                "doc_type": "overview",
                "index": doc_index,
                "daerah": daerah,
                "tingkat_daerah": tingkat,
                "jenis_dokumen": jenis,
                "nomor_surat": no_surat,
                "source_file": fname
            }
        })

        # 2. Tier 2: Matriks Kewenangan Chunks
        # Pola baris tabel deterministik (anti-catastrophic-backtracking)
        table_pattern = re.compile(r'(\|.+?\|\n\|(?:\s*:?-+:?\s*\|)+\n(?:\|.+?\|\n?)+)', re.DOTALL)
        for t_idx, t_match in enumerate(table_pattern.finditer(body)):
            t_block = t_match.group(1)
            t_lines = [ln.strip() for ln in t_block.splitlines() if ln.strip()]
            if len(t_lines) < 3:
                continue

            header_cells = [c.strip() for c in t_lines[0].split("|")[1:-1]]

            for r_idx, row_line in enumerate(t_lines[2:]):
                row_cells = [c.strip() for c in row_line.split("|")[1:-1]]
                if len(row_cells) < 2:
                    continue

                sub_urusan_name = row_cells[1] if len(row_cells) > 1 else row_cells[0]
                sub_urusan_clean = re.sub(r'[*_#]', '', sub_urusan_name).strip()

                row_str = f"MATRIKS USULAN REVISI UU 23/2014 - PEMDA\n"
                row_str += f"Pemerintah Daerah: {daerah} ({tingkat}) | Berkas {doc_index:02d}\n"

                for h_cell, r_cell in zip(header_cells, row_cells):
                    clean_r = r_cell.replace("<br>", "\n  - ").replace("**", "")
                    row_str += f"{h_cell}: {clean_r}\n"

                chunk_id = f"daerah_sarmak_{doc_index:02d}_tab_{t_idx+1}_row_{r_idx+1}"
                chunks.append({
                    "id": chunk_id,
                    "content": row_str,
                    "metadata": {
                        "kategori": "saran_masukan_daerah",
                        "doc_type": "matriks_kewenangan",
                        "index": doc_index,
                        "daerah": daerah,
                        "tingkat_daerah": tingkat,
                        "sub_urusan": sub_urusan_clean[:100],
                        "source_file": fname
                    }
                })

        # 3. Tier 3: Kajian Yuridis / Sub-Bab Chunks
        body_no_tables = table_pattern.sub("\n[TABEL_MATRIKS_DIEKSTRAK]\n", body)
        sections = re.split(r'\n(?=#{1,4}\s+)', body_no_tables)
        for s_idx, sec in enumerate(sections):
            sec_clean = sec.strip()
            if len(sec_clean) < 100 or sec_clean.startswith("---"):
                continue
            lines_sec = sec_clean.splitlines()
            first_line = lines_sec[0] if lines_sec else f"Bagian {s_idx+1}"
            heading_title = re.sub(r'^[#\s]+', '', first_line).strip()

            chunk_content = f"POKOK ASPIRASI & USULAN SUBSTANSI HUKUM DAERAH (REVISI UU 23/2014)\n"
            chunk_content += f"Pemerintah Daerah: {daerah} ({tingkat}) | Berkas {doc_index:02d}\n"
            chunk_content += f"Topik/Sub-Bab: {heading_title}\n\n"
            chunk_content += sec_clean[:1800]

            chunk_id = f"daerah_sarmak_{doc_index:02d}_sec_{s_idx+1}"
            chunks.append({
                "id": chunk_id,
                "content": chunk_content,
                "metadata": {
                    "kategori": "saran_masukan_daerah",
                    "doc_type": "usulan_substansi",
                    "index": doc_index,
                    "daerah": daerah,
                    "tingkat_daerah": tingkat,
                    "topik": heading_title[:100],
                    "source_file": fname
                }
            })

        return chunks

    def ingest_folder(
        self,
        target_dir: str,
        clean_refresh: bool = True,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Mengeksekusi ingesti seluruh berkas masukan daerah dalam folder ke PostgreSQL.
        Jika clean_refresh=True, bersihkan seluruh chunk daerah_sarmak_% lama terlebih dahulu.
        """
        md_files = sorted(glob.glob(os.path.join(target_dir, "*.md")))
        md_files = [f for f in md_files if not os.path.basename(f).startswith(("INDEX", "AUDIT", "manifest"))]

        all_chunks: List[Dict[str, Any]] = []
        for fpath in md_files:
            chunks = self.parse_markdown_to_chunks(fpath)
            all_chunks.extend(chunks)

        if dry_run:
            type_counts = {}
            for c in all_chunks:
                dt = c["metadata"].get("doc_type", "unknown")
                type_counts[dt] = type_counts.get(dt, 0) + 1
            return {
                "dry_run": True,
                "total_files": len(md_files),
                "total_chunks": len(all_chunks),
                "type_breakdown": type_counts,
                "namespace": self.TARGET_NAMESPACE
            }

        if psycopg2 is None:
            raise ImportError("psycopg2 belum terinstall di environment!")

        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()

        deleted_count = 0
        if clean_refresh:
            cur.execute("DELETE FROM knowledge_documents WHERE id LIKE 'daerah_sarmak_%';")
            deleted_count = cur.rowcount
            conn.commit()

        success = 0
        start_time = time.time()

        for idx, c in enumerate(all_chunks, 1):
            emb = self.get_embedding(c["content"])
            if not emb:
                continue

            emb_str = "[" + ",".join(str(x) for x in emb) + "]"
            cur.execute("""
                INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace, created_at)
                VALUES (%s, %s, %s::vector, %s::jsonb, %s, NOW())
                ON CONFLICT (id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    namespace = EXCLUDED.namespace,
                    created_at = NOW();
            """, (
                c["id"],
                c["content"],
                emb_str,
                json.dumps(c["metadata"]),
                self.TARGET_NAMESPACE
            ))
            success += 1

            if idx % 25 == 0 or idx == len(all_chunks):
                conn.commit()

        conn.commit()
        cur.close()
        conn.close()

        elapsed = time.time() - start_time
        return {
            "total_files": len(md_files),
            "total_chunks": len(all_chunks),
            "success": success,
            "deleted_stale": deleted_count,
            "elapsed_seconds": round(elapsed, 2),
            "namespace": self.TARGET_NAMESPACE
        }


def main():
    parser = argparse.ArgumentParser(
        description="Daerah Pgvector Ingester CLI: Ingesti & Vektorisasi Berkas Daerah ke PGVector"
    )
    parser.add_argument("--dir", "-d", default="storage/reports/saran_masukan_daerah_extracted", help="Direktori berisi berkas markdown kanonik daerah")
    parser.add_argument("--file", "-f", default=None, help="Path ke satu berkas markdown spesifik")
    parser.add_argument("--clean-refresh", action="store_true", help="Hapus chunk daerah_sarmak_% lama sebelum ingesti")
    parser.add_argument("--dry-run", action="store_true", help="Uji parsing chunk tanpa menulis ke database")
    parser.add_argument("--db-url", default=None, help="Database URL (default: auto dari config/env/.env.core)")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434", help="URL API Embedding Ollama")

    args = parser.parse_args()

    ingester = DaerahPgvectorIngester(db_url=args.db_url, ollama_url=args.ollama_url)

    if args.file:
        print(f"📄 Membedah berkas tunggal: {args.file}")
        chunks = ingester.parse_markdown_to_chunks(args.file)
        print(f"✅ Dihasilkan {len(chunks)} chunks.")
        for idx, c in enumerate(chunks[:3], 1):
            print(f"  [{idx}] ID: {c['id']} | Tipe: {c['metadata'].get('doc_type')}")
        sys.exit(0)

    print("=" * 60)
    print("🚀 DAERAH PGVECTOR INGESTER")
    print("=" * 60)
    print(f"📂 Direktori Target : {args.dir}")
    print(f"🧹 Clean Refresh   : {args.clean_refresh}")
    print(f"🧪 Dry Run Mode    : {args.dry_run}")
    print(f"🏷️ Namespace Target: {ingester.TARGET_NAMESPACE}")
    print("-" * 60)

    summary = ingester.ingest_folder(
        target_dir=args.dir,
        clean_refresh=args.clean_refresh,
        dry_run=args.dry_run
    )

    if summary.get("dry_run"):
        print(f"Total Berkas : {summary['total_files']}")
        print(f"Total Chunks : {summary['total_chunks']}")
        print("Distribusi Tipe:")
        for t, cnt in summary.get("type_breakdown", {}).items():
            print(f"  - {t}: {cnt} chunks")
        print("\n✨ DRY RUN SELESAI DENGAN SUKSES! ✅")
    else:
        print(f"Total Berkas Diproses : {summary['total_files']}")
        print(f"Total Chunks Terurai   : {summary['total_chunks']}")
        print(f"Chunk Lama Dihapus     : {summary['deleted_stale']}")
        print(f"Sukses Di-vektorisasi  : {summary['success']}")
        print(f"Durasi Eksekusi        : {summary['elapsed_seconds']} detik")
        print("\n✨ INGESTI PGVECTOR SELESAI DENGAN SUKSES! ✅")


if __name__ == "__main__":
    main()
