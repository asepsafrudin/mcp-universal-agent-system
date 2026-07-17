import os
import re
import time
import threading
import requests
import psycopg
import subprocess
from typing import List, Optional
from langchain_core.tools import tool
from rbac import reload_rbac_data

# Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://mcp_user:REMOVED_SECRET@localhost:5433/mcp_knowledge")

# =============================================================================
# TASK-065: KB PUU observability helpers
# =============================================================================
# Context thread-local untuk menyimpan metadata request (user_id, platform,
# raw_user_message, keyword_detected) agar search_mcp_knowledge bisa log tanpa
# mengubah signature tool.
# =============================================================================
_kb_query_context = threading.local()


def set_kb_query_context(
    user_id: str = "",
    platform: str = "",
    raw_user_message: str = "",
    keyword_detected: bool = False,
):
***REMOVED***Dipanggil dari graph.py sebelum agent.invoke() untuk menyediakan konteks log."""
    _kb_query_context.user_id = user_id
    _kb_query_context.platform = platform
    _kb_query_context.raw_user_message = raw_user_message
    _kb_query_context.keyword_detected = keyword_detected


def _log_kb_query(
    query: str,
    namespace: str,
    tool_called: bool,
    result_count: int,
    top_pasal: str,
    top_similarity: Optional[float],
    response_time_ms: int,
    fallback_reason: str = "",
):
***REMOVED***Menyimpan log query KB PUU ke PostgreSQL (best-effort, tidak mengganggu flow)."""
    try:
        ctx = _kb_query_context
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO kb_puu_query_logs
                        (user_id, platform, query, namespace, keyword_detected,
                         tool_called, result_count, top_pasal, top_similarity,
                         fallback_reason, response_time_ms, raw_user_message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ***REMOVED***, (
                    getattr(ctx, "user_id", None),
                    getattr(ctx, "platform", None),
                    query,
                    namespace,
                    getattr(ctx, "keyword_detected", False),
                    tool_called,
                    result_count,
                    top_pasal,
                    top_similarity,
                    fallback_reason,
                    response_time_ms,
                    getattr(ctx, "raw_user_message", None),
                ))
                conn.commit()
    except Exception as e:
        print(f"[KB Observability] Gagal log query: {e}")


# =============================================================================
# TASK-066: Pasal-aware retrieval helpers
# =============================================================================
_PASAL_PATTERN = re.compile(r"\b[Pp]asal\s+(\d+(?:\s*[A-Za-z])?)\b")


def _extract_pasal_numbers(text: str) -> List[str]:
***REMOVED***Ekstrak nomor pasal dari query user, mis. 'Pasal 343' -> ['343']."""
    if not text:
        return []
    return [m.group(1).strip().replace(" ", "").upper() for m in _PASAL_PATTERN.finditer(text)]


def _format_pasal_for_metadata(pasal: str) -> str:
***REMOVED***Metadata pasal disimpan sebagai string angka, kadang dengan huruf (343A)."""
    return pasal.strip().upper().replace(" ", "")


def _boost_pasal_matches(rows: List[tuple], pasal_numbers: List[str], boost_top_n: int = 5) -> List[tuple]:
***REMOVED***
    Jika query user menyebut nomor pasal spesifik, naikkan dokumen dengan pasal
    yang cocok ke posisi teratas (re-ranking deterministik), selama masih di
    dalam hasil similarity threshold. Ini mengatasi query drift seperti
    'UU 23 Pasal 343 tentang BUMD' yang sebelumnya tidak mengembalikan Pasal 343.
***REMOVED***
    if not pasal_numbers:
        return rows

    boosted = []
    rest = []
    for row in rows:
        metadata = row[1] or {}
        row_pasal = _format_pasal_for_metadata(str(metadata.get("pasal", "")))
        if row_pasal and row_pasal in pasal_numbers:
            boosted.append(row)
        else:
            rest.append(row)

    # Batasi boost agar tidak menghasilkan hasil yang tidak relevan secara semantik
    return boosted[:boost_top_n] + rest

def generate_embedding(text: str) -> List[float]:
***REMOVED***Menggunakan Ollama untuk mengubah teks menjadi vector (embedding)."""
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBEDDING_MODEL, "prompt": text},
            timeout=10
        )
        response.raise_for_status()
        return response.json().get("embedding", [])
    except Exception as e:
        print(f"Error generating embedding: {e}")
        return []

@tool
def search_mcp_knowledge(query: str, namespace: str = "") -> str:
***REMOVED***
    Mencari dokumen, aturan (PUU), arsip, dan SOP dari dalam database MCP Knowledge Base.

    Gunakan alat ini setiap kali pengguna bertanya tentang:
    - Kebijakan, aturan, regulasi, atau perundang-undangan (UU, Peraturan Pemerintah, Perda, dll)
    - Dokumen hukum tertentu (mis. "UU 23 Tahun 2014", "Pasal 1 ayat 2")
    - Prosedur administrasi desa/pemda
    - Surat masuk / arsip / disposisi PUU
    - SOP internal
    - Aturan/pedoman dari Kementerian/Lembaga

***REMOVED***
        query: Pertanyaan atau kata kunci pencarian (mis. "kewenangan desa", "UU 23 2014 Pasal 1")
        namespace: Opsional. Filter ke namespace spesifik. Pilih salah satu:
            - "legal_regulations" → UU 23/2014 (Pemerintahan Daerah), pasal-demi-pasal
            - "arsip_knowledge" → Arsip surat masuk PUU 2025 (kode surat, no surat, tanggal)
            - "docs_rag" → Dokumentasi internal MCP/operasional
            - "" (kosong) → Cari di SELURUH knowledge_documents (default, semua 9 namespace)

    Returns:
        String berisi daftar dokumen relevan dengan sitasi lengkap (judul, tahun, pasal, sumber file).
        Limit 5 dokumen, similarity threshold 0.6.
***REMOVED***
    start_time = time.time()
    print(f"[RAG Tool] Mencari di database untuk query: '{query}' (namespace='{namespace or 'ALL'}')")

    # TASK-066: Deteksi pasal spesifik di query untuk re-ranking deterministik
    pasal_numbers = _extract_pasal_numbers(query)
    if pasal_numbers:
        print(f"[RAG Tool] Pasal spesifik terdeteksi: {pasal_numbers}")

    # 1. Ubah query menjadi vektor (768-dim via Ollama nomic-embed-text)
    embedding = generate_embedding(query)
    if not embedding:
        _log_kb_query(
            query=query, namespace=namespace, tool_called=True, result_count=0,
            top_pasal="", top_similarity=None,
            response_time_ms=int((time.time() - start_time) * 1000),
            fallback_reason="embedding_failed"
        )
        return "Gagal menghubungi mesin embedding (Ollama). Pencarian dibatalkan."

    # 2. Format embedding menjadi string pgvector
    embedding_str = "[" + ",".join(str(f) for f in embedding) + "]"

    # 3. Cari di PostgreSQL
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # Bangun SQL dengan/s tanpa filter namespace
                # Limit dinaikkan dari 3 → 5 untuk pertanyaan regulasi (Fase 4 / TASK-058)
                if namespace and namespace.strip():
                    cur.execute("""
                        SELECT
                            content,
                            metadata,
                            namespace,
                            1 - (embedding <=> %s::vector) AS similarity
                        FROM knowledge_documents
                        WHERE 1 - (embedding <=> %s::vector) >= 0.6
                          AND namespace = %s
                        ORDER BY embedding <=> %s::vector
                        LIMIT 50
                ***REMOVED***, (embedding_str, embedding_str, namespace, embedding_str))
                else:
                    cur.execute("""
                        SELECT
                            content,
                            metadata,
                            namespace,
                            1 - (embedding <=> %s::vector) AS similarity
                        FROM knowledge_documents
                        WHERE 1 - (embedding <=> %s::vector) >= 0.6
                        ORDER BY embedding <=> %s::vector
                        LIMIT 50
                ***REMOVED***, (embedding_str, embedding_str, embedding_str))

                rows = cur.fetchall()

                # TASK-066: Boost dokumen dengan pasal yang cocok ke posisi teratas
                rows = _boost_pasal_matches(rows, pasal_numbers, boost_top_n=5)
                # Ambil top 5 setelah re-ranking
                rows = rows[:5]

                response_time_ms = int((time.time() - start_time) * 1000)

                if not rows:
                    _log_kb_query(
                        query=query, namespace=namespace, tool_called=True, result_count=0,
                        top_pasal="", top_similarity=None,
                        response_time_ms=response_time_ms, fallback_reason="no_results_above_threshold"
                    )
                    ns_label = f"namespace '{namespace}'" if namespace else "knowledge base"
                    return f"Tidak ditemukan dokumen yang relevan di {ns_label} untuk query '{query}'."

                result_text = f"Ditemukan {len(rows)} referensi di Knowledge Base"
                if namespace:
                    result_text += f" (namespace: {namespace})"
                result_text += ":\n\n"

                top_pasal = ""
                top_similarity = None

                for i, row in enumerate(rows, 1):
                    content = row[0]
                    metadata = row[1] or {}
                    ns = row[2]
                    similarity = row[3]

                    # ============ SITASI LENGKAP (Fase 4 / TASK-058) ============
                    title = metadata.get("title", "")
                    year = metadata.get("year", "")
                    pasal = metadata.get("pasal", "")
                    regulation_type = metadata.get("regulation_type", "")
                    source_file = metadata.get("source_file", "Unknown")

                    if i == 1:
                        top_pasal = str(pasal)
                        top_similarity = float(similarity) if similarity is not None else None

                    citation_parts = []
                    if title:
                        citation_parts.append(f"Judul: {title}")
                    if pasal:
                        citation_parts.append(f"Pasal: {pasal}")
                    if regulation_type:
                        citation_parts.append(f"Jenis: {regulation_type}")
                    if year:
                        citation_parts.append(f"Tahun: {year}")
                    if ns and ns != "default":
                        citation_parts.append(f"Namespace: {ns}")
                    citation_parts.append(f"File: {source_file}")
                    citation = " | ".join(citation_parts) if citation_parts else f"Namespace: {ns}"

                    # Dinaikkan dari 500 → 800 char (Fase 4)
                    if len(content) > 800:
                        content = content[:800] + "..."

                    result_text += f"--- Dokumen {i} ---\n"
                    result_text += f"Sitasi: {citation}\n"
                    result_text += f"Isi: {content}\n\n"

                # TASK-065: Log observability
                _log_kb_query(
                    query=query, namespace=namespace, tool_called=True, result_count=len(rows),
                    top_pasal=top_pasal, top_similarity=top_similarity,
                    response_time_ms=response_time_ms, fallback_reason=""
                )

                return result_text
    except Exception as e:
        print(f"Error querying postgres: {e}")
        _log_kb_query(
            query=query, namespace=namespace, tool_called=True, result_count=0,
            top_pasal="", top_similarity=None,
            response_time_ms=int((time.time() - start_time) * 1000),
            fallback_reason=f"db_error: {e}"
        )
        return f"Terjadi kesalahan saat membaca database: {e}"

@tool
def search_ghs_rules(query: str) -> str:
***REMOVED***
    Mencari aturan perumahan, tata tertib, sanksi, denda, jadwal ronda, hak, dan kewajiban warga 
    dari dokumen AD/ART Perumahan Griya Hasanah Sukaasih (GHS).

    Gunakan alat ini setiap kali warga GHS bertanya tentang:
    - Aturan, tata tertib, denda, iuran bulanan, ronda, atau sanksi di perumahan GHS.
    - Hak dan kewajiban warga perumahan.
    - Struktur organisasi paguyuban GHS.
    - Prosedur atau kesepakatan warga lainnya yang tertuang di AD/ART GHS.

***REMOVED***
        query: Pertanyaan atau kata kunci pencarian (mis. "berapa denda terlambat ronda", "aturan iuran bulanan")

    Returns:
        String berisi pasal-pasal AD/ART GHS yang paling relevan dengan pertanyaan beserta sitasinya.
***REMOVED***
    start_time = time.time()
    print(f"[GHS Rules Tool] Mencari aturan GHS untuk query: '{query}'")

    # 1. Ubah query menjadi vektor (768-dim via Ollama nomic-embed-text)
    embedding = generate_embedding(query)
    if not embedding:
        return "Gagal menghubungi mesin embedding (Ollama). Pencarian dibatalkan."

    # 2. Format embedding menjadi string pgvector
    embedding_str = "[" + ",".join(str(f) for f in embedding) + "]"

    # 3. Cari di PostgreSQL dengan namespace = 'ghs_rbac'
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        content,
                        metadata,
                        1 - (embedding <=> %s::vector) AS similarity
                    FROM knowledge_documents
                    WHERE 1 - (embedding <=> %s::vector) >= 0.55
                      AND namespace = 'ghs_rbac'
                    ORDER BY embedding <=> %s::vector
                    LIMIT 3
            ***REMOVED***, (embedding_str, embedding_str, embedding_str))

                rows = cur.fetchall()

                # Fallback 1: Lower similarity threshold to 0.40
                if not rows:
                    print(f"[GHS Rules Tool] No results for threshold 0.55. Lowering threshold to 0.40...")
                    cur.execute("""
                        SELECT
                            content,
                            metadata,
                            1 - (embedding <=> %s::vector) AS similarity
                        FROM knowledge_documents
                        WHERE 1 - (embedding <=> %s::vector) >= 0.40
                          AND namespace = 'ghs_rbac'
                        ORDER BY embedding <=> %s::vector
                        LIMIT 3
                ***REMOVED***, (embedding_str, embedding_str, embedding_str))
                    rows = cur.fetchall()

                # Fallback 2: Keyword search (ILIKE)
                if not rows:
                    print(f"[GHS Rules Tool] No results for threshold 0.40. Trying keyword ILIKE search...")
                    ignore_words = {'apakah', 'kamu', 'memiliki', 'data', 'aturan', 'ghs', 'ad', 'art', 'ad/art', 'ad-art', 'dan', 'atau', 'yang', 'ada', 'di', 'dalam'}
                    keywords = [k.strip() for k in query.lower().split() if len(k.strip()) > 2 and k.strip() not in ignore_words]
                    if not keywords:
                        keywords = [k.strip() for k in query.lower().split() if len(k.strip()) > 1]
                    
                    if keywords:
                        like_clauses = " AND ".join("content ILIKE %s" for _ in keywords)
                        like_params = [f"%{k}%" for k in keywords]
                        cur.execute(f"""
                            SELECT
                                content,
                                metadata,
                                0.50 AS similarity
                            FROM knowledge_documents
                            WHERE namespace = 'ghs_rbac'
                              AND {like_clauses}
                            LIMIT 3
                    ***REMOVED***, like_params)
                        rows = cur.fetchall()

                if not rows:
                    return f"Tidak ditemukan aturan atau pasal AD/ART GHS yang relevan untuk query '{query}'."

                result_text = f"Ditemukan {len(rows)} pasal AD/ART GHS yang relevan:\n\n"

                for i, row in enumerate(rows, 1):
                    content = row[0]
                    metadata = row[1] or {}
                    similarity = row[2]

                    category = metadata.get("category", "")
                    bab_num = metadata.get("bab_num", "")
                    bab_title = metadata.get("bab_title", "")
                    pasal = metadata.get("pasal", "")
                    title = metadata.get("title", "")

                    doc_type = "Anggaran Dasar (AD)" if category == "AD" else "Anggaran Rumah Tangga (ART)"
                    
                    result_text += f"[{i}] {doc_type} - {pasal}"
                    if title and title != pasal:
                        result_text += f" ({title})"
                    if bab_num and bab_num != "MUKADIMAH" and bab_num is not None:
                        result_text += f" | {bab_num} - {bab_title}"
                    result_text += f"\nIsi:\n{content}\n"
                    result_text += f"(Relevansi: {similarity:.2f})\n\n"

                return result_text
    except Exception as e:
        print(f"Error querying GHS rules: {e}")
        return f"Terjadi kesalahan saat mencari aturan GHS: {e}"

@tool
def sync_google_contacts() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Alat ini digunakan untuk mensinkronisasi Google Contacts ke dalam sistem RBAC secara otomatis dan memuat ulang memori (hot-reload).
    Jalankan ini ketika pengguna meminta "Tolong sync kontak google" atau sejenisnya.
***REMOVED***
    print("[RAG Tool] Mengeksekusi sinkronisasi Google Contacts...")
    try:
        # Jalankan skrip sinkronisasi sebagai proses latar belakang
        result = subprocess.run(
            ["/home/aseps/MCP/.venv/bin/python", "/home/aseps/MCP/services/ai-orchestrator/sync_contacts.py"],
            capture_output=True,
            text=True,
            check=True
        )
        
        # Ekstrak pesan sukses (misal: "27 nomor WhatsApp telah disinkronisasi")
        output = result.stdout
        
        # Panggil fungsi hot-reload agar memory diupdate saat ini juga
        reload_success = reload_rbac_data()
        
        if reload_success:
            return f"Sinkronisasi Berhasil!\n\nLog:\n{output}\nStatus: Memori RBAC telah di-reload (Hot-Reload Sukses)."
        else:
            return f"Sinkronisasi Berhasil, tetapi terjadi kesalahan saat melakukan Hot-Reload memori.\n\nLog:\n{output}"
            
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr or e.stdout
        print(f"Gagal mensinkronisasi kontak: {error_msg}")
        return f"Terjadi kesalahan saat mengeksekusi skrip sinkronisasi: {error_msg}"
    except Exception as e:
        print(f"Error eksekusi subprocess: {e}")
        return f"Error sistem saat mencoba sync: {e}"

@tool
def list_synced_contacts() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Membaca dan menampilkan daftar lengkap kontak WhatsApp yang telah disinkronisasi (RBAC).
    Gunakan alat ini jika pengguna bertanya "tampilkan kontak", "siapa saja yang ada di kontak", atau semacamnya.
***REMOVED***
    try:
        import json
        with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
            data = json.load(f)
            
        if not data:
            return "Daftar kontak kosong."
            
        result = "Daftar Kontak Tersinkronisasi (Asli dari Database):\n"
        for i, (wa_id, data_obj) in enumerate(data.items(), 1):
            if isinstance(data_obj, dict):
                result += f"{i}. Nama: {data_obj.get('name')} | ID: {wa_id} | Segmen: {data_obj.get('segment').upper()}\n"
            else:
                result += f"{i}. ID: {wa_id} | Segmen: {str(data_obj).upper()}\n"
            
        return result
    except Exception as e:
        return f"Gagal membaca file kontak: {e}"

# --- LTM (Long Term Memory) Tools ---
LTM_EMBEDDING_MODEL = "all-minilm"

def generate_ltm_embedding(text: str) -> List[float]:
***REMOVED***Menggunakan Ollama (all-minilm) untuk mengubah teks menjadi vector (embedding) khusus untuk LTM (384 dimensi)."""
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": LTM_EMBEDDING_MODEL, "prompt": text},
            timeout=10
        )
        response.raise_for_status()
        return response.json().get("embedding", [])
    except Exception as e:
        print(f"Error generating LTM embedding: {e}")
        return []

@tool
def save_ltm_memory(key: str, dense_content: str, entities: str, facts: str, outcome: str) -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Menyimpan memori jangka panjang (LTM) ke dalam database secara permanen.
    
    Argumen:
    - key: Kata kunci singkat (misal: "proyek_saat_ini").
    - dense_content: Ringkasan padat tentang apa yang terjadi atau dipelajari.
    - entities: Daftar entitas utama yang terlibat, pisahkan dengan koma.
    - facts: Fakta-fakta utama yang ditemukan, pisahkan dengan titik koma.
    - outcome: Hasil dari percakapan/memori (contoh: "success", "in_progress", atau "fail").
***REMOVED***
    print(f"[LTM Tool] Menyimpan memori baru: {key}")
    import json
    
    namespace = "whatsapp_agent"
    
    # 1. Buat JSON metadata padat
    metadata_json = {
        "dense_content": dense_content,
        "entities": [e.strip() for e in entities.split(",") if e.strip()],
        "facts": [f.strip() for f in facts.split(";") if f.strip()],
        "outcome": outcome
    }
    
    # Gabungkan semua untuk di-embed
    full_text = f"Key: {key}. Content: {dense_content}. Facts: {facts}"
    
    # 2. Ubah query menjadi vektor
    embedding = generate_ltm_embedding(full_text)
    if not embedding:
        return "Gagal menghubungi mesin embedding (all-minilm). Penyimpanan dibatalkan."
        
    embedding_str = "[" + ",".join(str(f) for f in embedding) + "]"
    
    # 3. Simpan ke PostgreSQL
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # Menggunakan UPSERT (ON CONFLICT) jika namespace + key sudah ada
                cur.execute("""
                    INSERT INTO memories (namespace, key, content, metadata, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    ON CONFLICT (namespace, key) 
                    DO UPDATE SET 
                        content = EXCLUDED.content,
                        metadata = EXCLUDED.metadata,
                        embedding = EXCLUDED.embedding
            ***REMOVED***, (namespace, key, dense_content, json.dumps(metadata_json), embedding_str))
                conn.commit()
                return f"Memori LTM berhasil disimpan secara permanen di namespace '{namespace}' dengan key '{key}'."
    except Exception as e:
        return f"Terjadi kesalahan saat menyimpan ke database LTM: {e}"

@tool
def search_ltm_memory(query: str, namespace: str = "whatsapp_agent") -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Mencari memori historis yang pernah disimpan di Long Term Memory (LTM).
    Sebagai Superadmin, Anda dapat menspesifikasikan namespace lain (seperti "shared_general" atau "korespondensi") jika ingin mencari memori lintas agen.
***REMOVED***
    print(f"[LTM Tool] Mencari memori LTM untuk query: '{query}' di namespace: '{namespace}'")
    
    embedding = generate_ltm_embedding(query)
    if not embedding:
        return "Gagal menghubungi mesin embedding (all-minilm). Pencarian dibatalkan."
        
    embedding_str = "[" + ",".join(str(f) for f in embedding) + "]"
    
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # Cari memori yang paling relevan (top 3)
                cur.execute("""
                    SELECT key, content, metadata
                    FROM memories
                    WHERE namespace = %s AND 1 - (embedding <=> %s::vector) >= 0.5
                    ORDER BY embedding <=> %s::vector
                    LIMIT 3
            ***REMOVED***, (namespace, embedding_str, embedding_str))
                
                rows = cur.fetchall()
                if not rows:
                    return f"Tidak ditemukan memori historis yang relevan dengan '{query}' di namespace '{namespace}'."
                
                result_text = f"Ditemukan memori relevan di LTM (Namespace: {namespace}):\n\n"
                for i, row in enumerate(rows, 1):
                    key = row[0]
                    content = row[1]
                    metadata = row[2] or {}
                    facts = metadata.get("facts", [])
                    result_text += f"--- Memori {i}: {key} ---\n"
                    result_text += f"Ringkasan: {content}\n"
                    result_text += f"Fakta: {', '.join(facts)}\n\n"
                    
                return result_text
    except Exception as e:
        return f"Terjadi kesalahan saat membaca database LTM: {e}"

@tool
def search_whatsapp_memory(query: str) -> str:
***REMOVED***
    Mencari jejak percakapan historis pengguna dari Long Term Memory (LTM).
    Alat ini KHUSUS digunakan untuk pencarian pada namespace 'whatsapp_agent'.
***REMOVED***
    return search_ltm_memory.invoke({"query": query, "namespace": "whatsapp_agent"})

@tool
def get_group_members(group_id: str) -> str:
***REMOVED***
    Mendapatkan daftar lengkap anggota dari sebuah grup WhatsApp.
    Gunakan alat ini HANYA jika pengguna di dalam grup menanyakan "siapa saja anggota grup ini" atau semacamnya.
    Argumen:
    - group_id: ID grup (berakhiran @g.us) yang bisa kamu dapatkan dari sistem prompt.
***REMOVED***
    print(f"[Group Tool] Fetching members for group: {group_id}")
    try:
        webhook_port = os.getenv("WEBHOOK_PORT", "3001")
        response = requests.get(f"http://localhost:{webhook_port}/api/group/{group_id}/members", timeout=10)
        response.raise_for_status()
        data = response.json()
        
        subject = data.get("subject", "Unknown Group")
        participants = data.get("participants", [])
        
        if not participants:
            return f"Grup '{subject}' tidak memiliki anggota atau gagal diakses."
            
        # Coba cocokkan dengan rbac_contacts
***REMOVED***
            import json
            with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
                rbac_data = json.load(f)
        except Exception:
            rbac_data = {}
            
        result = f"Daftar Anggota Grup '{subject}' (Total: {len(participants)} orang):\n"
        for i, p_info in enumerate(participants, 1):
            # p_info is now an object, we want 'jid' for actual number, fallback to 'id'
            p_id = p_info.get("id") if isinstance(p_info, dict) else p_info
            p_jid = p_info.get("jid") if isinstance(p_info, dict) else p_id
            
            # Kita gunakan p_jid (s.whatsapp.net) untuk mencari di buku telepon rbac_data
            lookup_id = p_jid if p_jid else p_id
            
            contact_info = rbac_data.get(lookup_id)
            
            # Label admin
            admin_status = ""
            if isinstance(p_info, dict) and p_info.get("admin"):
                admin_status = f" [{p_info.get('admin').upper()}]"
                
            if contact_info and isinstance(contact_info, dict) and contact_info.get("name"):
                name = contact_info.get("name")
                segmen = contact_info.get("segment", "").upper()
                result += f"{i}. {name}{admin_status} (Segmen: {segmen}) - {lookup_id}\n"
            else:
                result += f"{i}. {lookup_id}{admin_status}\n"
            
        return result
    except Exception as e:
        return f"Gagal mengambil daftar anggota grup. Pastikan bot terhubung. Error: {e} - Coba gunakan sync_whatsapp_contacts terlebih dahulu."

@tool
def sync_whatsapp_contacts() -> str:
***REMOVED***
    Menarik seluruh daftar kontak langsung dari memori WhatsApp (via bot Node.js) dan menyatukannya dengan database rbac_contacts.
    Gunakan alat ini HANYA jika diminta mensinkronisasi atau memperbarui daftar kontak dari WhatsApp secara langsung (superadmin only).
***REMOVED***
    print("[Sync Tool] Menyinkronkan buku telepon langsung dari WhatsApp...")
    try:
        webhook_port = os.getenv("WEBHOOK_PORT", "3001")
        response = requests.get(f"http://localhost:{webhook_port}/api/contacts", timeout=15)
        response.raise_for_status()
        wa_contacts = response.json()
        
        if not wa_contacts:
            return "Sinkronisasi selesai. Tapi tidak ada kontak yang ditarik dari memori WhatsApp. Pastikan bot sudah menyala cukup lama agar bisa membaca buku telepon."
            
        import json
        rbac_file = "/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json"
        
        # Baca yang lama
        if os.path.exists(rbac_file):
            with open(rbac_file, "r") as f:
                rbac_data = json.load(f)
        else:
            rbac_data = {}
            
        added = 0
        updated = 0
        for w_id, c in wa_contacts.items():
            name = c.get("name") or c.get("notify") or c.get("short")
            if not name:
                continue
                
            if w_id in rbac_data:
                # Update nama jika kosong
                if not rbac_data[w_id].get("name"):
                    rbac_data[w_id]["name"] = name
                    updated += 1
            else:
                # Tambah baru
                rbac_data[w_id] = {
                    "name": name,
                    "segment": "WA_SYNC",
                    "permissions": []
                }
                added += 1
                
        # Simpan kembali
        with open(rbac_file, "w") as f:
            json.dump(rbac_data, f, indent=4)
            
        return f"Sinkronisasi WhatsApp selesai! {added} kontak baru ditambahkan, {updated} kontak diperbarui. Total kontak di database sekarang: {len(rbac_data)}."
        
    except Exception as e:
        return f"Gagal menyinkronkan kontak dari WhatsApp. Error: {e}"

@tool
def find_contact_by_name(name_query: str) -> str:
***REMOVED***
    Mencari ID WhatsApp (nomor telepon) dari sebuah kontak berdasarkan namanya.
    Gunakan alat ini jika kamu perlu menyebut/mention seseorang atau mencari nomornya tapi kamu hanya tahu nama panggilannya.
***REMOVED***
    print(f"[Contact Tool] Mencari kontak dengan nama: {name_query}")
    try:
        import json
        with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
            rbac_data = json.load(f)
            
        results = []
        query_lower = name_query.lower()
        
        for jid, info in rbac_data.items():
            name = info.get("name", "")
            if name and query_lower in name.lower():
                segmen = info.get("segment", "")
                results.append(f"- Nama: {name} | ID: {jid} | Segmen: {segmen}")
                
        if not results:
            return f"Tidak ditemukan kontak yang cocok dengan nama '{name_query}' di buku telepon."
            
        return f"Ditemukan {len(results)} kontak yang cocok:\n" + "\n".join(results)
    except Exception as e:
        return f"Gagal mencari kontak: {e}"

@tool
def search_web(query: str) -> str:
***REMOVED***
    Mencari informasi real-time di internet (via DuckDuckGo).
    Gunakan alat ini jika pengguna menanyakan berita terbaru, cuaca, atau fakta yang memerlukan koneksi internet live.
***REMOVED***
    print(f"[Web Tool] Mencari di internet: {query}")
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            
        if not results:
            return "Tidak ada hasil pencarian yang ditemukan."
            
        res_text = f"Hasil pencarian web untuk '{query}':\n\n"
        for r in results:
            res_text += f"Judul: {r['title']}\nRingkasan: {r['body']}\nURL: {r['href']}\n\n"
        return res_text
    except Exception as e:
        return f"Pencarian web gagal: {e}"

@tool
def summarize_url(url: str) -> str:
***REMOVED***
    Mengambil dan merangkum teks dari sebuah tautan/URL (artikel, berita, dll).
    Gunakan alat ini jika pengguna memberikan link dan memintamu untuk membacanya.
***REMOVED***
    print(f"[URL Tool] Membaca URL: {url}")
    try:
        import requests
        from bs4 import BeautifulSoup
        
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Hapus script dan style
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.extract()
            
        text = soup.get_text(separator=' ', strip=True)
        # Ambil 3000 karakter pertama agar tidak kepanjangan
        text = text[:3000] + " ...[TERPOTONG]" if len(text) > 3000 else text
        
        return f"Teks mentah dari {url} (Rangkum teks ini untuk pengguna):\n\n{text}"
    except Exception as e:
        return f"Gagal membaca URL: {e}"

@tool
def get_recent_messages(group_id: str, limit: int = 20) -> str:
***REMOVED***
    Mengambil riwayat percakapan terbaru dari sebuah grup.
    Gunakan alat ini jika pengguna menanyakan "tadi bahas apa" atau "ada yang tertinggal gak".
***REMOVED***
    print(f"[Chat Tool] Fetching recent messages for {group_id} (limit: {limit})")
    try:
        import requests
        webhook_port = os.getenv("WEBHOOK_PORT", "3001")
        response = requests.get(f"http://localhost:{webhook_port}/api/group/{group_id}/messages?limit={limit}", timeout=10)
        response.raise_for_status()
        
        data = response.json()
        messages = data.get("messages", [])
        
        if not messages:
            return "Belum ada riwayat pesan yang terekam sejak bot terakhir kali direstart."
            
        import json
***REMOVED***
            with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
                rbac_data = json.load(f)
        except:
            rbac_data = {}
            
        result = f"Riwayat {len(messages)} pesan terakhir:\n"
        for m in messages:
            sender_id = m.get("sender")
            text = m.get("text")
            
            # Map sender name
            contact = rbac_data.get(sender_id, {})
            sender_name = contact.get("name") if isinstance(contact, dict) else None
            display_name = sender_name if sender_name else sender_id
            
            result += f"[{display_name}]: {text}\n"
            
        return result
    except Exception as e:
        return f"Gagal mengambil riwayat pesan: {e}"

@tool
def set_reminder(message: str, time_str: str, target_id: str) -> str:
***REMOVED***
    Menyetel pengingat (reminder) otomatis. 
    WAKTU saat ini ada di <current_time> pada sistem prompt.
    Tugas Anda adalah membalas pengguna dengan konfirmasi bahwa pengingat telah disetel.
    (Catatan: Untuk saat ini, fungsi backend scheduling sedang dalam pengembangan, jadi alat ini hanya mencatat di memori).
***REMOVED***
    print(f"[Reminder Tool] Setting reminder for {target_id} at {time_str}: {message}")
    # TODO: Implement actual celery/cron/apscheduler task
    # For now, just pretend it's scheduled successfully
    return f"Pengingat berhasil disetel untuk {target_id} pada pukul {time_str} dengan pesan: '{message}'"

@tool
def sync_all_contacts() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Alat Utama/Master untuk melakukan Sinkronisasi Kontak secara utuh.
    Ini akan menjalankan sinkronisasi WhatsApp memori terlebih dahulu,
    lalu menimpanya dengan sinkronisasi Google Contacts.
    Gunakan alat ini jika user meminta "update contacts", "sinkronisasi kontak", atau "perbarui buku telepon".
***REMOVED***
    print("[Sync Master] Menjalankan sinkronisasi WhatsApp...")
    wa_result = sync_whatsapp_contacts.invoke({})
    
    print("[Sync Master] Menjalankan sinkronisasi Google Contacts...")
    google_result = sync_google_contacts.invoke({})
    
    return f"🚀 SINKRONISASI HYBRID SELESAI!\n\n-- Laporan WA Sync --\n{wa_result}\n\n-- Laporan Google Sync --\n{google_result}"

@tool
def get_backend_status() -> str:
***REMOVED***
    Mendapatkan laporan lengkap status backend AI WhatsApp Bot secara real-time.
    Meliputi: model AI yang aktif, port service, koneksi database, koneksi Ollama, dan status proses.
    Gunakan alat ini jika pengguna bertanya "cek status backend", "model apa yang aktif", 
    "apakah server berjalan", atau "laporan status sistem".
***REMOVED***
    import subprocess
    import socket
    import datetime
    
    result_parts = []
    result_parts.append("🔍 LAPORAN STATUS BACKEND WHATSAPP AI BOT")
    result_parts.append(f"Waktu: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    result_parts.append("")
    
    # 1. Cek Proses FastAPI (port 8001)
    fastapi_check = subprocess.run(
        ["ss", "-tlnp"], capture_output=True, text=True, timeout=5
    )
    fastapi_running = "8001" in fastapi_check.stdout
    result_parts.append(f"📡 FastAPI Backend (port 8001): {'✅ AKTIF' if fastapi_running else '❌ TIDAK AKTIF'}")
    
    # 2. Cek Proses Node.js WhatsApp Bot (port 3001)
    webhook_port = os.getenv("WEBHOOK_PORT", "3001")
    wa_running = webhook_port in fastapi_check.stdout
    result_parts.append(f"📱 WhatsApp Bot Webhook (port {webhook_port}): {'✅ AKTIF' if wa_running else '❌ TIDAK AKTIF'}")
    
    # 3. Model AI yang digunakan
    result_parts.append("")
    result_parts.append("🧠 MODEL AI YANG AKTIF:")
    result_parts.append("   Provider: Groq (via GROQ_API_KEY)")
    result_parts.append("   ┌─ Router (Klasifikasi Intent): llama-3.1-8b-instant (temp=0)")
    result_parts.append("   ├─ General Chat (Obrolan Biasa): llama-3.3-70b-versatile (temp=0.7)")
    result_parts.append("   └─ Complex Task (Tugas Kompleks): llama-3.3-70b-versatile (temp=0)")
    result_parts.append("   Framework: LangGraph (LangChain) + SqliteSaver Checkpointer")
    
    # 4. Cek koneksi Ollama (Embedding)
    result_parts.append("")
    try:
        import requests
        ollama_resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if ollama_resp.status_code == 200:
            models = ollama_resp.json().get("models", [])
            model_names = [m["name"] for m in models]
            result_parts.append(f"🔗 Ollama ({OLLAMA_URL}): ✅ TERHUBUNG")
            result_parts.append(f"   Model tersedia: {', '.join(model_names)}")
            result_parts.append(f"   Embedding: {EMBEDDING_MODEL} (RAG), all-minilm (LTM)")
        else:
            result_parts.append(f"🔗 Ollama ({OLLAMA_URL}): ⚠️ RESPON ANOMAL (status {ollama_resp.status_code})")
    except Exception as e:
        result_parts.append(f"🔗 Ollama ({OLLAMA_URL}): ❌ TIDAK TERHUBUNG ({e})")
    
    # 5. Cek koneksi PostgreSQL
    result_parts.append("")
    try:
        import psycopg
        with psycopg.connect(DATABASE_URL, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version();")
                pg_version = cur.fetchone()[0].split(",")[0]
                result_parts.append(f"🗄️  PostgreSQL ({DATABASE_URL.split('@')[1] if '@' in DATABASE_URL else 'local'}): ✅ TERHUBUNG")
                result_parts.append(f"   Versi: {pg_version}")
    except Exception as e:
        result_parts.append(f"🗄️  PostgreSQL: ❌ TIDAK TERHUBUNG ({e})")
    
    # 6. Cek RBAC & Kontak
    import json
    rbac_file = "/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json"
    try:
        if os.path.exists(rbac_file):
            with open(rbac_file, "r") as f:
                rbac_data = json.load(f)
            result_parts.append(f"")
            result_parts.append(f"👥 RBAC: {len(rbac_data)} kontak tersinkronisasi")
            # Hitung per segmen
            segments = {}
            for v in rbac_data.values():
                seg = v.get("segment", "unknown") if isinstance(v, dict) else "unknown"
                segments[seg] = segments.get(seg, 0) + 1
            for seg, count in segments.items():
                result_parts.append(f"   - {seg}: {count} kontak")
        else:
            result_parts.append(f"👥 RBAC: File kontak belum ada")
    except Exception as e:
        result_parts.append(f"👥 RBAC: Error membaca kontak ({e})")
    
    # 7. Cek environment variables penting
    result_parts.append("")
    result_parts.append("⚙️ KONFIGURASI ENV:")
    env_checks = {
        "GROQ_API_KEY": "ADA" if os.getenv("GROQ_API_KEY") else "❌ TIDAK ADA",
        "WEBHOOK_SECRET": "ADA" if os.getenv("WEBHOOK_SECRET") else "❌ TIDAK ADA",
        "WEBHOOK_PORT": os.getenv("WEBHOOK_PORT", "3001 (default)"),
        "FASTAPI_URL": os.getenv("FASTAPI_URL", "http://localhost:8001/api/v1/chat (default)"),
        "DATABASE_URL": "TERKONFIGURASI" if os.getenv("DATABASE_URL") else "❌ TIDAK ADA",
    }
    for key, val in env_checks.items():
        result_parts.append(f"   {key}: {val}")
    
    return "\n".join(result_parts)


# =============================================================================
# TASK-053: sync_contacts Tool — on-demand trigger dari agent
# =============================================================================
@tool
def sync_contacts(use_existing_json: bool = False) -> str:
***REMOVED***TASK-053: Sinkronisasi data kontak dari Google + WhatsApp ke PostgreSQL public.member_profiles.

    Bisa dipanggil kapan saja oleh agent (superadmin only). Berbeda dengan systemd timer
    yang jalan mingguan, tool ini untuk sinkronisasi on-demand.

***REMOVED***
        use_existing_json: Jika True, skip Google API dan pakai rbac_contacts.json existing.

    Returns:
        String summary JSON dengan success, returncode, log_path, dll.
***REMOVED***
    import json as _json
    import os as _os
    from datetime import datetime as _dt
    SCRIPT = "/home/aseps/MCP/services/ai-orchestrator/contacts_sync_v2.py"
    if not _os.path.exists(SCRIPT):
        return _json.dumps({"error": f"contacts_sync_v2.py tidak ditemukan di {SCRIPT}"})
    cmd = ["python3", SCRIPT]
    if use_existing_json:
        cmd.append("--no-google")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd="/home/aseps/MCP/services/ai-orchestrator")
        log_dir = "/home/aseps/MCP/storage/logs/contacts_sync"
        _os.makedirs(log_dir, exist_ok=True)
        log_path = f"{log_dir}/manual_{_dt.now().strftime('%Y%m%d_%H%M%S')}.log"
        with open(log_path, "w") as f:
            f.write("STDOUT:\n" + result.stdout + "\n\nSTDERR:\n" + result.stderr)
        return _json.dumps({
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout_tail": result.stdout[-500:] if result.stdout else "",
            "stderr_tail": result.stderr[-500:] if result.stderr else "",
            "log_path": log_path,
            "used_existing_json": use_existing_json,
        })
    except subprocess.TimeoutExpired:
        return _json.dumps({"error": "Sync timeout (>120s)"})
    except Exception as e:
        return _json.dumps({"error": str(e)})

# =============================================================================
# TASK-088: sync_contacts_two_way Tool — on-demand trigger dari agent (Two-way)
# =============================================================================
@tool
def sync_contacts_two_way() -> str:
***REMOVED***TASK-088: Sinkronisasi data kontak DUA ARAH dari PostgreSQL (WhatsApp) ke Google Contacts.

    Berbeda dengan sync_contacts biasa yang hanya menarik data, tool ini juga
    mendorong (push/create) kontak baru yang ada di database lokal kembali ke akun Google Contacts Anda.

    Returns:
        String summary JSON dengan jumlah kontak yang berhasil dibuat/diupdate di Google.
***REMOVED***
    import json as _json
    import os as _os
    import subprocess
    
    SCRIPT = "/home/aseps/.gemini/antigravity-ide/brain/65e6d448-eeb4-45cb-a6ea-0634379b536f/scratch/two_way_contacts_sync.py"
    if not _os.path.exists(SCRIPT):
        return _json.dumps({"error": f"Skrip two_way_contacts_sync tidak ditemukan di {SCRIPT}"})
    
    cmd = ["python3", SCRIPT]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        # Ekstrak JSON terakhir dari output stdout jika memungkinkan
        output_lines = result.stdout.strip().split('\n')
        json_result = {}
        for line in reversed(output_lines):
            if line.startswith("{") and line.endswith("}"):
        ***REMOVED***
                    json_result = _json.loads(line)
                    break
                except:
                    pass
                    
        return _json.dumps({
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout_tail": result.stdout[-500:] if result.stdout else "",
            "stderr_tail": result.stderr[-500:] if result.stderr else "",
            "parsed_result": json_result
        })
    except subprocess.TimeoutExpired:
        return _json.dumps({"error": "Sync timeout (>120s)"})
    except Exception as e:
        return _json.dumps({"error": str(e)})


# =============================================================================
# TASK-055 (Fase 2): Durable Memory Tools
# =============================================================================
# Tool untuk superadmin agar bisa trigger Memory Extract + lihat durable memory
# via chat assistant.
# =============================================================================

@tool
def extract_durable_memory(scope_type: str = "personal", user_id: str = "", history: list = None) -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Ekstrak durable facts dari chat history user menggunakan LLM (Groq).
    Facts yang ter-ekstrak akan disimpan ke PostgreSQL dengan memory_type='durable'
    + embedding vector untuk semantic search.

***REMOVED***
        scope_type: 'personal' atau 'group'
        user_id: JID user (contoh: '628123456789@s.whatsapp.net')
        history: list of {role, content} (max 20 turns)

    Returns:
        String summary hasil extract + jumlah facts yang disimpan.
***REMOVED***
    if not user_id:
        return "Error: user_id wajib diisi."
    if not history or not isinstance(history, list) or len(history) == 0:
        return "Error: history kosong. Butuh minimal 1 turn."

    try:
        # Panggil endpoint /api/v1/memory/extract di orchestrator (self-call)
        import httpx as _httpx
        ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:8001")
        # Build absolute URL — endpoint FastAPI pakai prefix /api/v1
        target = f"{ORCHESTRATOR_URL}/api/v1/memory/extract"

        webhook_secret = os.getenv("MCP_WEBHOOK_SECRET") or os.getenv("WEBHOOK_SECRET") or ""
        resp = _httpx.post(
            target,
            json={
                "scope_type": scope_type,
                "scope_id": user_id,
                "history": history[-20:],  # max 20 turns terakhir
                "min_confidence": 0.6,
                "dry_run": False,
            },
            headers={"X-Webhook-Secret": webhook_secret},
            timeout=60.0,
        )
        if resp.status_code != 200:
            return f"Gagal extract memory: HTTP {resp.status_code} — {resp.text[:300]}"
        data = resp.json()
        return (
            f"✅ Memory Extract selesai!\n"
            f"- Extracted: {data.get('extracted_count', 0)} fakta\n"
            f"- Saved: {data.get('saved_count', 0)} fakta durable\n"
            f"- Status: {data.get('status', 'unknown')}\n\n"
            f"Facts:\n" + "\n".join(
                [f"  {i+1}. {f.get('content', '?')[:200]} (conf={f.get('confidence', 0):.2f}, cat={f.get('category', '?')})"
                 for i, f in enumerate(data.get("facts", [])[:10])]
            )
        )
    except Exception as e:
        return f"Error saat extract memory: {e}"


@tool
def list_durable_memory(scope_type: str = "personal", user_id: str = "", limit: int = 20) -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Tampilkan durable memory yang tersimpan untuk user tertentu.

***REMOVED***
        scope_type: 'personal' atau 'group'
        user_id: JID user
        limit: max jumlah item (default 20)

    Returns:
        String list durable memory user.
***REMOVED***
    if not user_id:
        return "Error: user_id wajib diisi."

    try:
        import psycopg as _psycopg
        db_url = os.getenv("DATABASE_URL", "postgresql://mcp_user:REMOVED_SECRET@localhost:5433/mcp_knowledge")
        with _psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, content, confidence_score, version, consolidated_at, created_at
                    FROM whatsapp_bot.memories
                    WHERE scope_type = %s AND scope_id = %s AND memory_type = 'durable'
                      AND (expires_at IS NULL OR expires_at > NOW())
                    ORDER BY created_at DESC LIMIT %s
            ***REMOVED***, (scope_type, user_id, limit))
                rows = cur.fetchall()
                if not rows:
                    return f"Tidak ada durable memory untuk {scope_type}:{user_id}."
                result = f"💎 Durable Memory ({scope_type}:{user_id}, total {len(rows)}):\n\n"
                for r in rows:
                    cid, content, conf, ver, cons, created = r
                    cons_str = f" | consolidated: {cons.strftime('%Y-%m-%d %H:%M')}" if cons else ""
                    result += f"[id={cid}] (v{ver}, conf={conf:.2f}{cons_str})\n  {content[:300]}{'...' if len(content) > 300 else ''}\n\n"
                return result
    except Exception as e:
        return f"Error query durable memory: {e}"


# =============================================================================
# TASK-067: Chat-triggered Knowledge Ingestion (superadmin only)
# =============================================================================
# Memungkinkan superadmin men-trigger ingest dokumen ke knowledge_documents
# via chat (WhatsApp/Telegram), tanpa perlu SSH/CLI manual.
# Embedding: nomic-embed-text 768-dim via Ollama (konsisten dengan search).
# =============================================================================

_ALLOWED_INGEST_NAMESPACES = frozenset({
    "legal_regulations",
    "arsip_knowledge",
    "docs_rag",
    "archive_2025",
    "mcp-format-standard",
    "surat_masuk",
    "default",
})


@tool
def ingest_knowledge(
    content: str,
    namespace: str = "legal_regulations",
    doc_id: str = "",
    title: str = "",
    pasal: str = "",
    regulation_type: str = "",
    year: str = "",
    source_file: str = "",
) -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Ingest (upsert) satu dokumen ke Knowledge Base MCP (public.knowledge_documents)
    dengan embedding nomic-embed-text 768-dim via Ollama.

    Gunakan tool ini jika superadmin meminta:
    - "ingest pasal ini ke KB"
    - "tambahkan dokumen ke knowledge base"
    - "update pasal X di legal_regulations"
    - "simpan teks ini ke arsip_knowledge"

***REMOVED***
        content: Isi dokumen yang akan di-embed (wajib, min 20 karakter).
        namespace: Target namespace. Pilihan aman:
            - "legal_regulations" (default) → UU/Perda/pasal
            - "arsip_knowledge" → arsip surat
            - "docs_rag" → dokumentasi internal
            - "archive_2025" → arsip 2025
            - "default" → umum
        doc_id: ID unik dokumen. Jika kosong, di-generate otomatis dari namespace+hash.
        title: Judul dokumen (disimpan di metadata).
        pasal: Nomor pasal (mis. "343") — penting untuk re-ranking retrieval.
        regulation_type: Jenis regulasi (uu, perpres, permen, perda, dll).
        year: Tahun regulasi (mis. "2014").
        source_file: Nama/path file sumber (opsional).

    Returns:
        String status sukses/gagal + doc_id + namespace + dimensi embedding.
***REMOVED***
    import hashlib
    import json as _json
    from datetime import datetime as _dt

    print(f"[Ingest Tool] namespace={namespace} doc_id={doc_id or '(auto)'} content_len={len(content or '')}")

    if not content or not isinstance(content, str) or len(content.strip()) < 20:
        return "Error: content wajib diisi minimal 20 karakter."

    ns = (namespace or "legal_regulations").strip()
    if ns not in _ALLOWED_INGEST_NAMESPACES:
        return (
            f"Error: namespace '{ns}' tidak diizinkan. "
            f"Pilih salah satu: {', '.join(sorted(_ALLOWED_INGEST_NAMESPACES))}"
        )

    # Generate doc_id jika kosong
    if not doc_id or not doc_id.strip():
        content_hash = hashlib.md5(content.strip().encode("utf-8")).hexdigest()[:12]
        if pasal:
            doc_id = f"{ns}_pasal_{pasal.strip()}_{content_hash}"
        else:
            doc_id = f"{ns}_{content_hash}"
    doc_id = doc_id.strip()

    # Generate embedding (nomic-embed-text 768-dim — sama dengan search_mcp_knowledge)
    embedding = generate_embedding(content.strip())
    if not embedding:
        return "Error: gagal generate embedding via Ollama (nomic-embed-text). Pastikan Ollama running."
    if len(embedding) != 768:
        return f"Error: dimensi embedding tidak valid ({len(embedding)}), diharapkan 768."

    embedding_str = "[" + ",".join(str(f) for f in embedding) + "]"

    metadata = {
        "type": "regulation" if ns == "legal_regulations" else "document",
        "ingested_via": "chat_tool_task067",
        "ingested_at": _dt.now().isoformat(),
    }
    if title:
        metadata["title"] = title
    if pasal:
        metadata["pasal"] = str(pasal).strip()
    if regulation_type:
        metadata["regulation_type"] = regulation_type
    if year:
***REMOVED***
            metadata["year"] = int(year)
        except (TypeError, ValueError):
            metadata["year"] = year
    if source_file:
        metadata["source_file"] = source_file

    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                    VALUES (%s, %s, %s::vector, %s::jsonb, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        namespace = EXCLUDED.namespace
            ***REMOVED***, (doc_id, content.strip(), embedding_str, _json.dumps(metadata), ns))
                conn.commit()

                # Verifikasi
                cur.execute(
                    "SELECT id, namespace, metadata->>'pasal' AS pasal, vector_dims(embedding) AS dims "
                    "FROM knowledge_documents WHERE id = %s",
                    (doc_id,),
                )
                row = cur.fetchone()

        return (
            f"✅ Ingest berhasil!\n"
            f"- doc_id: {row[0]}\n"
            f"- namespace: {row[1]}\n"
            f"- pasal: {row[2] or '-'}\n"
            f"- embedding_dims: {row[3]}\n"
            f"- content_chars: {len(content.strip())}\n"
            f"- mode: UPSERT (insert or update)\n"
            f"Dokumen siap dicari via search_mcp_knowledge."
        )
    except Exception as e:
        print(f"[Ingest Tool] Error: {e}")
        return f"Error saat ingest ke database: {e}"


@tool
def list_knowledge_namespaces() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Tampilkan daftar namespace di knowledge_documents beserta jumlah dokumen.
    Berguna sebelum ingest untuk memastikan target namespace benar.
***REMOVED***
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT namespace, COUNT(*) AS cnt
                    FROM knowledge_documents
                    GROUP BY namespace
                    ORDER BY cnt DESC
            ***REMOVED***)
                rows = cur.fetchall()
        if not rows:
            return "Knowledge base kosong (tidak ada namespace)."
        result = "📚 Namespace Knowledge Base:\n"
        total = 0
        for ns, cnt in rows:
            result += f"- {ns}: {cnt} dokumen\n"
            total += cnt
        result += f"\nTotal: {total} dokumen"
        return result
    except Exception as e:
        return f"Error query namespaces: {e}"


# =============================================================================
# ROLE-BASED TOOLS (GHS, KELUARGA, KANTOR)
# =============================================================================

@tool
def sync_ghs_document() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Sinkronisasi berkas mentah ghs_doc.txt (Google Doc export) ke ghs_info.json menggunakan AI Parser.
***REMOVED***
    import subprocess
    import sys
    try:
        script_path = "/home/aseps/MCP/services/ai-orchestrator/sync_ghs_doc.py"
        res = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        if res.returncode == 0:
            return f"✅ Sync GHS Document sukses:\n{res.stdout}"
        else:
            return f"❌ Sync GHS Document gagal (exit code {res.returncode}):\n{res.stderr}"
    except Exception as e:
        return f"❌ Error executing sync script: {e}"


@tool
def get_ghs_dues(user_id: str = "", month: str = "") -> str:
***REMOVED***
    [Khusus Peran GHS/Superadmin] Mendapatkan status iuran warga GHS.
    Jika user_id diberikan, tampilkan status iuran khusus warga tersebut.
    Jika month diberikan (contoh: "juli_2026", "juni_2026"), tampilkan status untuk bulan tersebut.
    Jika kosong, tampilkan ringkasan bulan berjalan.
***REMOVED***
    import json
    import os
    import urllib.request
    import urllib.parse
    from pathlib import Path
    from datetime import datetime
    
    # 1. Load data lokal
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "⚠️ Data iuran GHS belum tersedia. Hubungi Superadmin untuk sinkronisasi awal."
        
    try:
        with open(path, "r") as f:
            data = json.load(f)
        dues = data.get("dues", {})
    except Exception as e:
        return f"❌ Error membaca data iuran lokal: {e}"
        
    # Bersihkan input month
    month_clean = month.lower().strip() if month else ""
    
    # Jika meminta bulan yang tidak ada di data lokal 2026-2027 (seperti juni_2026 atau periode 2025), kita query Supabase langsung!
    if month_clean:
        # Cek apakah bulan ada di sejarah bulanan salah satu warga lokal
        has_local_month = False
        if dues:
            first_warga = next(iter(dues.values()))
            if month_clean in first_warga.get("monthly_history", {}):
                has_local_month = True
                
        if not has_local_month:
            # Cari tahu tabel Supabase mana yang harus diquery
            parts = month_clean.split("_")
            if len(parts) == 2 and parts[1].isdigit():
                year = int(parts[1])
                # Tentukan tabel
                # Periode 2025-2026: Juli 2025 - Juni 2026
                # Periode 2026-2027: Juli 2026 - Juni 2027
                if (parts[0] in ("juli", "agustus", "september", "oktober", "november", "desember") and year == 2025) or \
                   (parts[0] in ("januari", "februari", "maret", "april", "mei", "juni") and year == 2026):
                    table_name = "Arsip Kas 2025-2026"
                else:
                    table_name = f"Arsip Kas {year}-{year+1}" if parts[0] in ("juli", "agustus", "september", "oktober", "november", "desember") else f"Arsip Kas {year-1}-{year}"
                
                print(f"[get_ghs_dues] Querying Supabase table '{table_name}' for month '{month_clean}'...")
                
                # Tarik data dari Supabase
                SUPABASE_URL = os.getenv("SUPABASE_URL")
                SUPABASE_KEY = os.getenv("SUPABASE_SECRET_KEY")
                if SUPABASE_URL and SUPABASE_KEY:
            ***REMOVED***
                        url = f"{SUPABASE_URL.rstrip('/')}/rest/v1/{urllib.parse.quote(table_name)}?select=warga,{month_clean}"
                        req = urllib.request.Request(url, headers={'apikey': SUPABASE_KEY, 'Authorization': f'Bearer {SUPABASE_KEY}'})
                        with urllib.request.urlopen(req) as response:
                            sb_rows = json.loads(response.read().decode('utf-8'))
                            
                        # Format hasil
                        lunas = []
                        belum = []
                        for r in sb_rows:
                            w_name = r.get("warga", "")
                            pay_val = r.get(month_clean, "")
                            if pay_val and pay_val.strip():
                                lunas.append(f"- {w_name}")
                            else:
                                belum.append(f"- {w_name}")
                                
                        MAX_LIST = 20
                        res = f"💵 *Laporan Iuran GHS Periode {month_clean.upper()} (Sumber: Supabase):*\n"
                        lunas_str = "\n".join(lunas[:MAX_LIST]) if lunas else "-"
                        if len(lunas) > MAX_LIST:
                            lunas_str += f"\n... (dan {len(lunas) - MAX_LIST} warga lainnya)"
                        res += f"\n✅ *LUNAS ({len(lunas)} Warga):*\n" + lunas_str
                        
                        belum_str = "\n".join(belum[:MAX_LIST]) if belum else "-"
                        if len(belum) > MAX_LIST:
                            belum_str += f"\n... (dan {len(belum) - MAX_LIST} warga lainnya)"
                        res += f"\n\n⚠️ *BELUM BAYAR ({len(belum)} Warga):*\n" + belum_str
                        return res
                    except Exception as e:
                        return f"❌ Gagal memuat data histori dari Supabase untuk {month_clean}: {e}"
            return f"⚠️ Periode '{month}' tidak valid atau tidak ditemukan di database."

    # Pemrosesan Lokal (jika bulan ada secara lokal atau kosong)
    clean_user = user_id.split("@")[0] if user_id else ""
    
    # Target month untuk summary (default bulan berjalan)
    target_month = month_clean
    if not target_month:
        month_translation = {
            "january": "januari", "february": "februari", "march": "maret", "april": "april",
            "may": "mei", "june": "juni", "july": "juli", "august": "agustus", "september": "september",
            "october": "oktober", "november": "november", "december": "desember"
        }
        eng_month = datetime.now().strftime("%B").lower()
        year = datetime.now().strftime("%Y")
        target_month = f"{month_translation.get(eng_month, eng_month)}_{year}"

    if clean_user:
        warga = dues.get(clean_user)
        if not warga:
            for k, v in dues.items():
                if clean_user.lower() in v["name"].lower() or clean_user in k:
                    warga = v
                    break
        if warga:
            status = warga["monthly_history"].get(target_month, "")
            status_str = "LUNAS" if status and status.strip() else "BELUM BAYAR"
            amount = int(status.strip()) if status and status.strip().isdigit() else warga["amount"]
            return f"💵 Status Iuran Perumahan GHS untuk {warga['name']} (Blok {warga['block']}) periode {target_month.upper()}:\n" \
                   f"- Status: *{status_str}*\n" \
                   f"- Jumlah: Rp {amount:,}"
        return f"⚠️ Data iuran untuk '{user_id}' tidak ditemukan."
        
    res = f"💵 Ringkasan Status Iuran Perumahan GHS periode {target_month.upper()}:\n"
    lunas = []
    belum = []
    for k, v in dues.items():
        hist = v.get("monthly_history", {})
        status = hist.get(target_month, "")
        if status and status.strip():
            lunas.append(f"- {v['name']} (Blok {v['block']})")
        else:
            belum.append(f"- {v['name']} (Blok {v['block']}) - Rp {v['amount']:,}")
            
    MAX_LIST = 20
    lunas_str = "\n".join(lunas[:MAX_LIST]) if lunas else "-"
    if len(lunas) > MAX_LIST:
        lunas_str += f"\n... (dan {len(lunas) - MAX_LIST} warga lainnya)"
    res += f"\n✅ *LUNAS ({len(lunas)} Warga):*\n" + lunas_str

    belum_str = "\n".join(belum[:MAX_LIST]) if belum else "-"
    if len(belum) > MAX_LIST:
        belum_str += f"\n... (dan {len(belum) - MAX_LIST} warga lainnya)"
    res += f"\n\n⚠️ *BELUM BAYAR ({len(belum)} Warga):*\n" + belum_str
    return res


@tool
def update_ghs_dues(phone_or_block: str, status: str, amount: int = None) -> str:
***REMOVED***
    [Khusus Admin GHS/Superadmin] Memperbarui status pembayaran iuran warga GHS berdasarkan nomor WA, nama, atau blok.
    Contoh status: LUNAS, BELUM BAYAR.
***REMOVED***
    import json
    from pathlib import Path
    from datetime import datetime
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "❌ Error: Data GHS belum terinisialisasi. Jalankan sync terlebih dahulu."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        dues = data.get("dues", {})
        
        target_key = None
        phone_clean = phone_or_block.split("@")[0]
        
        # 1. Match by phone key
        if phone_clean in dues:
            target_key = phone_clean
        else:
            # 2. Match by block or name
            for k, v in dues.items():
                if phone_or_block.lower() == v["block"].lower() or phone_or_block.lower() in v["name"].lower():
                    target_key = k
                    break
        
        if not target_key:
            return f"❌ Warga dengan identitas '{phone_or_block}' tidak ditemukan."
            
        # Update
        status_upper = status.upper()
        dues[target_key]["status"] = status_upper
        if status_upper == "LUNAS":
            dues[target_key]["last_paid"] = datetime.now().strftime("%Y-%m-%d")
        else:
            dues[target_key]["last_paid"] = None
            
        if amount is not None:
            dues[target_key]["amount"] = amount
            
        data["dues"] = dues
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            
        warga = dues[target_key]
        return f"✅ Berhasil memperbarui iuran GHS:\n" \
               f"- Nama: {warga['name']} (Blok {warga['block']})\n" \
               f"- Status Baru: *{warga['status']}*\n" \
               f"- Tanggal Bayar: {warga['last_paid'] or '-'}\n" \
               f"- Jumlah: Rp {warga['amount']:,}"
    except Exception as e:
        return f"❌ Error memperbarui iuran: {e}"


@tool
def get_ronda_schedule() -> str:
***REMOVED***
    [Khusus Peran GHS/Superadmin] Mendapatkan jadwal ronda malam komplek GHS terbaru.
***REMOVED***
    import json
    from pathlib import Path
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "⚠️ Data ronda GHS belum tersedia."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        schedule = data.get("ronda_schedule", {})
        
        res = "🌙 Jadwal Ronda Malam Perumahan GHS:\n"
        for day, members in schedule.items():
            members_str = ", ".join(members) if members else "(Tidak ada jadwal)"
            res += f"- *{day}:* {members_str}\n"
        return res
    except Exception as e:
        return f"❌ Error membaca jadwal ronda: {e}"


@tool
def update_ghs_ronda(day: str, name_to_add: str = None, name_to_remove: str = None) -> str:
***REMOVED***
    [Khusus Admin GHS/Superadmin] Memperbarui petugas ronda pada hari tertentu (Senin - Minggu).
    Bisa menambahkan atau menghapus nama petugas.
***REMOVED***
    import json
    from pathlib import Path
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "❌ Error: Data GHS belum terinisialisasi."
        
    day_capitalized = day.capitalize()
    valid_days = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    if day_capitalized not in valid_days:
        return f"❌ Error: Hari '{day}' tidak valid. Gunakan salah satu dari {valid_days}."
        
    try:
        with open(path, "r") as f:
            data = json.load(f)
        ronda = data.get("ronda_schedule", {})
        if day_capitalized not in ronda:
            ronda[day_capitalized] = []
            
        current = ronda[day_capitalized]
        actions = []
        
        if name_to_add:
            if name_to_add not in current:
                current.append(name_to_add)
                actions.append(f"menambahkan {name_to_add}")
            else:
                actions.append(f"{name_to_add} sudah ada di jadwal")
                
        if name_to_remove:
            if name_to_remove in current:
                current.remove(name_to_remove)
                actions.append(f"menghapus {name_to_remove}")
            else:
                actions.append(f"{name_to_remove} tidak ditemukan di jadwal")
                
        if not name_to_add and not name_to_remove:
            return "⚠️ Tidak ada tindakan penambahan/penghapusan nama yang diberikan."
            
        ronda[day_capitalized] = current
        data["ronda_schedule"] = ronda
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            
        return f"✅ Berhasil memperbarui jadwal ronda hari {day_capitalized}:\n" \
               f"- Tindakan: {', '.join(actions)}\n" \
               f"- Anggota Ronda Sekarang: {', '.join(current) if current else '(Kosong)'}"
    except Exception as e:
        return f"❌ Error memperbarui ronda: {e}"


@tool
def get_ghs_announcements() -> str:
***REMOVED***
    [Khusus Peran GHS/Superadmin] Mendapatkan daftar pengumuman perumahan dan kontak darurat komplek GHS.
***REMOVED***
    import json
    from pathlib import Path
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "⚠️ Informasi GHS belum tersedia."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        anns = data.get("announcements", [])
        contacts = data.get("emergency_contacts", {})
        
        res = "📢 *PENGUMUMAN PERUMAHAN GHS:*\n"
        if anns:
            for idx, a in enumerate(anns[:5], 1):
                res += f"{idx}. *[{a.get('date', '-')}] {a.get('title', 'Tanpa Judul')}*\n   {a.get('content', '')}\n"
        else:
            res += "- Belum ada pengumuman baru.\n"
            
        res += "\n🚨 *KONTAK DARURAT GHS:*\n"
        if contacts:
            for k, v in contacts.items():
                res += f"- {k}: {v}\n"
        else:
            res += "- Belum ada kontak darurat terdaftar.\n"
            
        return res
    except Exception as e:
        return f"❌ Error membaca pengumuman GHS: {e}"


@tool
def add_ghs_announcement(title: str, content: str) -> str:
***REMOVED***
    [Khusus Admin GHS/Superadmin] Menambahkan pengumuman komplek GHS baru yang dapat dibaca oleh warga.
***REMOVED***
    import json
    from pathlib import Path
    from datetime import datetime
    path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    if not path.exists():
        return "❌ Error: Data GHS belum terinisialisasi."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        anns = data.get("announcements", [])
        
        new_ann = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "title": title,
            "content": content
        }
        anns.insert(0, new_ann) # Taruh paling atas
        data["announcements"] = anns
        
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            
        return f"✅ Pengumuman GHS berhasil ditambahkan:\n" \
               f"- Tanggal: {new_ann['date']}\n" \
               f"- Judul: *{new_ann['title']}*\n" \
               f"- Isi: {new_ann['content']}"
    except Exception as e:
        return f"❌ Error menambahkan pengumuman: {e}"


@tool
def get_meeting_agenda() -> str:
***REMOVED***
    [Khusus Peran Kantor/Superadmin] Mendapatkan daftar rapat dan agenda kedinasan Ditjen Bangda terdekat.
***REMOVED***
    import json
    from pathlib import Path
    path = Path("/home/aseps/MCP/storage/admin_data/office_info.json")
    if not path.exists():
        return "⚠️ Agenda kedinasan belum di-setup."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        agendas = data.get("agendas", [])
        
        res = "📅 *AGENDA RAPAT KEDINASAN DITJEN BANGDA:*\n"
        if agendas:
            for idx, a in enumerate(agendas, 1):
                res += f"{idx}. *{a['title']}*\n" \
                       f"   - Tanggal: {a['date']}\n" \
                       f"   - Waktu: {a['time']} WIB\n" \
                       f"   - Lokasi: {a['room']}\n"
        else:
            res += "- Tidak ada rapat terjadwal terdekat."
        return res
    except Exception as e:
        return f"❌ Error membaca agenda rapat: {e}"


@tool
def get_disposisi_status(nomor_surat: str) -> str:
***REMOVED***
    [Khusus Peran Kantor/Superadmin] Melacak disposisi atau status surat dinas di Ditjen Bangda berdasarkan Nomor Surat atau Nomor ND.
***REMOVED***
    import os
    import psycopg
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        return "❌ Error: DATABASE_URL tidak terkonfigurasi."
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # Cari di surat_dari_luar_bangda atau surat_masuk
                cur.execute("""
                    SELECT agenda_ula, nomor_surat, surat_dari, perihal, arahan, status_mailmerge
                    FROM surat_dari_luar_bangda
                    WHERE nomor_surat ILIKE %s OR agenda_ula ILIKE %s
                    LIMIT 1
            ***REMOVED***, (f"%{nomor_surat}%", f"%{nomor_surat}%"))
                row = cur.fetchone()
                
        if not row:
            return f"🔍 Surat dengan nomor/agenda '{nomor_surat}' tidak ditemukan di database korespondensi."
            
        agenda, no_surat, dari, perihal, arahan, status = row
        return f"📄 *STATUS DISPOSISI SURAT DITJEN BANGDA:*\n" \
               f"- Agenda ULA: {agenda or '-'}\n" \
               f"- Nomor Surat: {no_surat or '-'}\n" \
               f"- Dari: {dari or '-'}\n" \
               f"- Perihal: {perihal or '-'}\n" \
               f"- Arahan/Disposisi: {arahan or '-'}\n" \
               f"- Status Mailmerge: {status or '-'}"
    except Exception as e:
        return f"❌ Error melacak status disposisi: {e}"


@tool
def manage_family_reminders(action: str, item: str = None) -> str:
***REMOVED***
    [Khusus Peran Keluarga/Superadmin] Mengelola pengingat tagihan bulanan atau catatan belanja rumah tangga keluarga Pak Asep.
    Action: 'list' (tampilkan semua belanja & tagihan), 'add_shopping' (tambah catatan belanja), 'remove_shopping' (hapus catatan belanja).
***REMOVED***
    import json
    from pathlib import Path
    from datetime import datetime
    path = Path("/home/aseps/MCP/storage/admin_data/family_info.json")
    if not path.exists():
        return "⚠️ Data keluarga belum terinisialisasi."
        
    try:
        with open(path, "r") as f:
            data = json.load(f)
            
        shopping = data.get("shopping_list", [])
        bills = data.get("bills", [])
        
        action_lower = action.lower()
        
        if action_lower == "list":
            res = "🏠 *INFORMASI DOMESTIK KELUARGA:*\n\n🛒 *Catatan Belanja:* \n"
            if shopping:
                for idx, s in enumerate(shopping, 1):
                    res += f"{idx}. {s['item']} (oleh {s['added_by']} @ {s['date']})\n"
            else:
                res += "- Keranjang belanja kosong.\n"
                
            res += "\n💳 *Status Tagihan Bulanan:* \n"
            if bills:
                for b in bills:
                    res += f"- {b['name']}: Rp {b['amount']:,} (Jatuh Tempo: {b['due_date']}) -> *{b['status']}*\n"
            else:
                res += "- Tidak ada data tagihan.\n"
            return res
            
        elif action_lower == "add_shopping":
            if not item:
                return "❌ Error: Sebutkan barang belanjaan yang ingin ditambahkan."
            new_item = {
                "item": item,
                "added_by": "Anggota Keluarga",
                "date": datetime.now().strftime("%Y-%m-%d")
            }
            shopping.append(new_item)
            data["shopping_list"] = shopping
            with open(path, "w") as f:
                json.dump(data, f, indent=2)
            return f"✅ Berhasil menambahkan '{item}' ke catatan belanja keluarga."
            
        elif action_lower == "remove_shopping":
            if not item:
                return "❌ Error: Sebutkan nama barang belanjaan yang ingin dihapus."
            original_len = len(shopping)
            shopping = [s for s in shopping if item.lower() not in s["item"].lower()]
            if len(shopping) == original_len:
                return f"⚠️ Barang '{item}' tidak ditemukan di catatan belanja."
            data["shopping_list"] = shopping
            with open(path, "w") as f:
                json.dump(data, f, indent=2)
            return f"✅ Berhasil menghapus '{item}' dari catatan belanja keluarga."
            
        else:
            return f"❌ Action '{action}' tidak dikenal. Gunakan 'list', 'add_shopping', atau 'remove_shopping'."
    except Exception as e:
        return f"❌ Error mengelola data keluarga: {e}"


@tool
def get_family_location(member_name: str = "") -> str:
***REMOVED***
    [Khusus Peran Keluarga/Superadmin] Mendapatkan lokasi terkini anggota keluarga Pak Asep (Ibu, Anak, Bapak).
***REMOVED***
    import json
    from pathlib import Path
    path = Path("/home/aseps/MCP/storage/admin_data/family_info.json")
    if not path.exists():
        return "⚠️ Data lokasi keluarga belum tersedia."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        locations = data.get("locations", {})
        
        if member_name:
            for k, v in locations.items():
                if member_name.lower() in k.lower():
                    return f"📍 Lokasi terkini *{k}*: {v}"
            return f"⚠️ Anggota keluarga bernama '{member_name}' tidak ditemukan."
            
        res = "📍 *LOKASI TERKINI ANGGOTA KELUARGA Pak Asep:*\n"
        for k, v in locations.items():
            res += f"- {k}: {v}\n"
        return res
    except Exception as e:
        return f"❌ Error membaca lokasi keluarga: {e}"


@tool
def sync_supabase_to_ghs() -> str:
***REMOVED***
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN ATAU ADMIN GHS.
    Sinkronisasi seluruh data warga dan iuran bulanan dari Supabase Cloud DB ke lokal (ghs_info.json & PostgreSQL member_profiles).
***REMOVED***
    import subprocess
    import sys
    try:
        script_path = "/home/aseps/MCP/services/ai-orchestrator/sync_supabase_to_ghs.py"
        res = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        if res.returncode == 0:
            return f"✅ Sinkronisasi Supabase sukses:\n{res.stdout}"
        else:
            return f"❌ Sinkronisasi Supabase gagal (exit code {res.returncode}):\n{res.stderr}"
    except Exception as e:
        return f"❌ Error executing Supabase sync script: {e}"
