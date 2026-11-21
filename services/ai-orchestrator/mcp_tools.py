import os
import re
import time
import threading
import requests
import psycopg
import subprocess
from typing import List, Optional
from shared.tool_adapter import hybrid_tool as tool
from rbac import reload_rbac_data

# Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DATABASE_URL = os.getenv("DATABASE_URL")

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
    """Dipanggil dari graph.py sebelum agent.invoke() untuk menyediakan konteks log."""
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
    """Menyimpan log query KB PUU ke PostgreSQL (best-effort, tidak mengganggu flow)."""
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
            """, (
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
    """Ekstrak nomor pasal dari query user, mis. 'Pasal 343' -> ['343']."""
    if not text:
        return []
    return [m.group(1).strip().replace(" ", "").upper() for m in _PASAL_PATTERN.finditer(text)]


def _format_pasal_for_metadata(pasal: str) -> str:
    """Metadata pasal disimpan sebagai string angka, kadang dengan huruf (343A)."""
    return pasal.strip().upper().replace(" ", "")


def _boost_pasal_matches(rows: List[tuple], pasal_numbers: List[str], boost_top_n: int = 5) -> List[tuple]:
    """
    Jika query user menyebut nomor pasal spesifik, naikkan dokumen dengan pasal
    yang cocok ke posisi teratas (re-ranking deterministik), selama masih di
    dalam hasil similarity threshold. Ini mengatasi query drift seperti
    'UU 23 Pasal 343 tentang BUMD' yang sebelumnya tidak mengembalikan Pasal 343.
    """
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


def _boost_entity_matches(rows: List[tuple], query: str, boost_top_n: int = 5) -> List[tuple]:
    """
    Jika query menyebut nama instansi pengusul (Kemhan, Pertahanan, BSSN, Bappenas, Jatim, Bali, dll.),
    naikkan dokumen dari instansi tersebut ke posisi teratas (re-ranking deterministik).
    """
    if not query or not rows:
        return rows

    stop_words = {
        "terkait", "revisi", "saran", "masukan", "sarmak", "evaluasi", "pemda", "tentang",
        "dokumen", "surat", "file", "tampilkan", "minta", "berkas", "undang", "undang-undang",
        "pemerintah", "pemerintahan", "daerah", "indonesia", "republik", "kementerian", "lembaga",
        "provinsi", "kabupaten", "kota", "untuk", "dari", "dan", "yang", "pada", "oleh", "ke", 
        "di", "ini", "itu", "atau", "adalah", "sebagai", "dalam", "dengan", "atas", "mohon", "bisa", "tolong"
    }
    q_words = [w.strip().lower() for w in re.split(r'\W+', query) if len(w.strip()) >= 3 and w.strip().lower() not in stop_words]
    if not q_words:
        return rows

    boosted = []
    rest = []
    for row in rows:
        content = (row[0] or "").lower()
        metadata = row[1] or {}
        if isinstance(metadata, str):
            try:
                import json
                metadata = json.loads(metadata)
            except:
                metadata = {}
        pengusul = metadata.get("entitas_pengusul", {}) if isinstance(metadata.get("entitas_pengusul"), dict) else {}
        instansi = (pengusul.get("nama_instansi") or "").lower()
        subfolder = (pengusul.get("subfolder_sumber") or "").lower()

        matched = False
        for kw in q_words:
            # Cocokkan spesifik ke nama instansi, subfolder (akronim seperti BSSN, ANRI, BPOM), atau header instansi
            if (kw in instansi) or (kw in subfolder) or (f"instansi: {kw}" in content) or (f"pengusul: {kw}" in content) or (f"instansi / daerah: {kw}" in content):
                matched = True
                break

        if matched:
            boosted.append(row)
        else:
            rest.append(row)

    return boosted[:boost_top_n] + rest if boosted else rest

_ORCH_EMBEDDING_CACHE: dict[str, List[float]] = {}

def generate_embedding(text: str) -> List[float]:
    """Menggunakan Ollama untuk mengubah teks menjadi vector (embedding) dengan in-memory cache."""
    cache_key = (text or "")[:1000].strip().lower()
    if cache_key and cache_key in _ORCH_EMBEDDING_CACHE:
        return _ORCH_EMBEDDING_CACHE[cache_key]
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBEDDING_MODEL, "prompt": text},
            timeout=10
        )
        response.raise_for_status()
        emb = response.json().get("embedding", [])
        if emb and cache_key:
            if len(_ORCH_EMBEDDING_CACHE) > 500:
                _ORCH_EMBEDDING_CACHE.clear()
            _ORCH_EMBEDDING_CACHE[cache_key] = emb
        return emb
    except Exception as e:
        print(f"Error generating embedding: {e}")
        return []

@tool
def search_mcp_knowledge(query: str, namespace: str = "") -> str:
    """Mencari dokumen, aturan (PUU), arsip, dan SOP di MCP Knowledge Base berdasarkan query. Gunakan namespace opsional untuk filter."""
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
            with conn.transaction():
                with conn.cursor() as cur:
                    ef_search = int(os.getenv("PGVECTOR_EF_SEARCH", "200"))
                    cur.execute(f"SET LOCAL hnsw.ef_search = {ef_search};")

                    # Ekstrak kata kunci entitas untuk hybrid search
                    stop_words = {
                        "terkait", "revisi", "saran", "masukan", "sarmak", "evaluasi", "pemda", "tentang",
                        "dokumen", "surat", "file", "tampilkan", "minta", "berkas", "undang", "undang-undang",
                        "pemerintah", "pemerintahan", "daerah", "indonesia", "republik", "kementerian", "lembaga",
                        "provinsi", "kabupaten", "kota", "untuk", "dari", "dan", "yang", "pada", "oleh", "ke",
                        "di", "ini", "itu", "atau", "adalah", "sebagai", "dalam", "dengan", "atas", "mohon", "bisa", "tolong"
                    }
                    entity_keywords = [w.strip() for w in re.split(r'\W+', query) if len(w.strip()) >= 3 and w.strip().lower() not in stop_words]

                    # Bangun filter ILIKE dan ORDER BY boost untuk entitas jika ada
                    entity_filter = ""
                    order_boost = ""
                    extra_params = []
                    order_params = []
                    if entity_keywords:
                        kw_patterns = [f"%{kw}%" for kw in entity_keywords[:3]]
                        or_clauses = " OR ".join(["metadata::text ILIKE %s" for _ in kw_patterns] + ["content ILIKE %s" for _ in kw_patterns])
                        entity_filter = f" OR ({or_clauses})"
                        extra_params = kw_patterns * 2
                        order_boost = f"CASE WHEN ({or_clauses}) THEN 0 ELSE 1 END, "
                        order_params = kw_patterns * 2

                    if namespace and namespace.strip() and namespace.strip().upper() not in ("ALL", "*"):
                        sql = f"""
                            SELECT
                                content,
                                metadata,
                                namespace,
                                1 - (embedding <=> %s::vector) AS similarity
                            FROM knowledge_documents
                            WHERE (1 - (embedding <=> %s::vector) >= 0.45 {entity_filter})
                              AND namespace = %s
                            ORDER BY {order_boost} embedding <=> %s::vector
                            LIMIT 50
                        """
                        query_params = [embedding_str, embedding_str] + extra_params + [namespace] + order_params + [embedding_str]
                        cur.execute(sql, query_params)
                    else:
                        sql = f"""
                            SELECT
                                content,
                                metadata,
                                namespace,
                                1 - (embedding <=> %s::vector) AS similarity
                            FROM knowledge_documents
                            WHERE (1 - (embedding <=> %s::vector) >= 0.45 {entity_filter})
                            ORDER BY {order_boost} embedding <=> %s::vector
                            LIMIT 50
                        """
                        query_params = [embedding_str, embedding_str] + extra_params + order_params + [embedding_str]
                        cur.execute(sql, query_params)

                    rows = cur.fetchall()

                    # TASK-234: Fallback exact scan cerdas hanya bila hasil HNSW kosong (0 baris)
                    if len(rows) == 0:
                        cur.execute("SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off;")
                        cur.execute(sql, query_params)
                        rows = cur.fetchall()

                # TASK-066: Boost dokumen dengan pasal yang cocok ke posisi teratas
                rows = _boost_pasal_matches(rows, pasal_numbers, boost_top_n=5)
                # Boost dokumen jika menyebut nama instansi/daerah pengusul spesifik (evaluasi regulasi)
                rows = _boost_entity_matches(rows, query, boost_top_n=5)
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
                    # Evaluasi Regulasi Metadata
                    dok_surat = metadata.get("dokumen_surat", {}) if isinstance(metadata.get("dokumen_surat"), dict) else {}
                    pengusul = metadata.get("entitas_pengusul", {}) if isinstance(metadata.get("entitas_pengusul"), dict) else {}
                    regulasi_meta = metadata.get("regulasi", {}) if isinstance(metadata.get("regulasi"), dict) else {}

                    if title:
                        citation_parts.append(f"Judul: {title}")
                    if regulasi_meta.get("nomor_tahun"):
                        citation_parts.append(f"Regulasi: {regulasi_meta.get('nomor_tahun')}")
                    if pengusul.get("nama_instansi"):
                        citation_parts.append(f"Instansi: {pengusul.get('nama_instansi')}")
                    if dok_surat.get("nomor_surat"):
                        citation_parts.append(f"No. Surat: {dok_surat.get('nomor_surat')}")
                    if dok_surat.get("link_gdrive"):
                        citation_parts.append(f"Link File: {dok_surat.get('link_gdrive')}")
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

                    # Dinaikkan dari 800 → 1200 char untuk kelengkapan usulan norma
                    if len(content) > 1200:
                        content = content[:1200] + "..."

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
    """Mencari aturan, sanksi, jadwal ronda, hak/kewajiban dari AD/ART Perumahan GHS berdasarkan query."""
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
            """, (embedding_str, embedding_str, embedding_str))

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
                """, (embedding_str, embedding_str, embedding_str))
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
                    """, like_params)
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
                    result_text += f"\nIsi:\n{content[:800]}{'...' if len(content) > 800 else ''}\n"
                    result_text += f"(Relevansi: {similarity:.2f})\n\n"

                return result_text
    except Exception as e:
        print(f"Error querying GHS rules: {e}")
        return f"Terjadi kesalahan saat mencari aturan GHS: {e}"

@tool
def list_synced_contacts() -> str:
    """(SUPERADMIN) Menampilkan daftar lengkap kontak WhatsApp tersinkronisasi (RBAC)."""
    try:
        import json
        with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
            data = json.load(f)
            
        if not data:
            return "Daftar kontak kosong."
            
        items = list(data.items())
        MAX_ITEMS = 30
        result = f"Daftar Kontak Tersinkronisasi (Total: {len(items)}):\n"
        for i, (wa_id, data_obj) in enumerate(items[:MAX_ITEMS], 1):
            if isinstance(data_obj, dict):
                result += f"{i}. Nama: {data_obj.get('name')} | ID: {wa_id} | Segmen: {data_obj.get('segment').upper()}\n"
            else:
                result += f"{i}. ID: {wa_id} | Segmen: {str(data_obj).upper()}\n"
            
        if len(items) > MAX_ITEMS:
            result += f"... dan {len(items) - MAX_ITEMS} kontak lainnya.\n"
            
        return result
    except Exception as e:
        return f"Gagal membaca file kontak: {e}"

# --- LTM (Long Term Memory) Tools ---
LTM_EMBEDDING_MODEL = "all-minilm"

def generate_ltm_embedding(text: str) -> List[float]:
    """Menggunakan Ollama (all-minilm) untuk mengubah teks menjadi vector (embedding) khusus untuk LTM (384 dimensi)."""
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
    """
    Menyimpan memori jangka panjang (LTM) ke dalam database secara permanen. (SUPERADMIN ONLY)
    
    Argumen:
    - key: Kata kunci.
    - dense_content: Ringkasan padat.
    - entities: Daftar entitas (koma).
    - facts: Fakta (titik koma).
    - outcome: Hasil.
    """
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
            """, (namespace, key, dense_content, json.dumps(metadata_json), embedding_str))
                conn.commit()
                return f"Memori LTM berhasil disimpan secara permanen di namespace '{namespace}' dengan key '{key}'."
    except Exception as e:
        return f"Terjadi kesalahan saat menyimpan ke database LTM: {e}"

@tool
def search_ltm_memory(query: str, namespace: str = "whatsapp_agent") -> str:
    """(SUPERADMIN) Mencari memori historis di LTM berdasarkan query dan namespace spesifik."""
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
            """, (namespace, embedding_str, embedding_str))
                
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
    """
    Mencari jejak percakapan historis pengguna dari Long Term Memory (LTM).
    Alat ini KHUSUS digunakan untuk pencarian pada namespace 'whatsapp_agent'.
    """
    return search_ltm_memory.invoke({"query": query, "namespace": "whatsapp_agent"})

@tool
def get_group_members(group_id: str) -> str:
    """Mendapatkan daftar lengkap anggota dari sebuah grup WhatsApp berdasarkan group_id."""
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
        try:
            import json
            with open("/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json", "r") as f:
                rbac_data = json.load(f)
        except Exception:
            rbac_data = {}
            
        MAX_MEMBERS = 30
        result = f"Daftar Anggota Grup '{subject}' (Total: {len(participants)} orang):\n"
        for i, p_info in enumerate(participants[:MAX_MEMBERS], 1):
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
        
        if len(participants) > MAX_MEMBERS:
            result += f"... dan {len(participants) - MAX_MEMBERS} anggota lainnya.\n"
            
        return result
    except Exception as e:
        return f"Gagal mengambil daftar anggota grup. Pastikan bot terhubung. Error: {e} - Coba gunakan sync_contacts terlebih dahulu."

@tool
def find_contact_by_name(name_query: str) -> str:
    """
    Mencari ID WhatsApp (nomor telepon) dari sebuah kontak berdasarkan namanya.
    Gunakan alat ini jika kamu perlu menyebut/mention seseorang atau mencari nomornya tapi kamu hanya tahu nama panggilannya.
    """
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

# Daftar domain tidak kredibel / content farm / kamus generik yang difilter saat riset kedinasan
_UNRELIABLE_DOMAINS = {
    "brainly.co.id", "kompasiana.com", "scribd.com", "studocu.com", "quora.com",
    "coursehero.com", "roboguru.ruangguru.com", "slideshare.net", "kbbi.co.id", "kbbi.web.id"
}

# Katalog Domain Terpercaya & Terverifikasi (Pemerintah, Hukum, Kantor Berita, Media Nasional)
_TRUSTED_SOURCE_CATALOG = {
    "kemendagri.go.id": {"badge": "🏛️ [KEMENDAGRI RESMI]", "weight": 10},
    "bangda.kemendagri.go.id": {"badge": "🏛️ [DITJEN BANGDA RESMI]", "weight": 10},
    "anri.go.id": {"badge": "🏛️ [ANRI KEARSIPAN]", "weight": 10},
    "perpusnas.go.id": {"badge": "🏛️ [PERPUSTAKAAN NASIONAL]", "weight": 10},
    "jdihn.go.id": {"badge": "⚖️ [JDIH NASIONAL]", "weight": 10},
    "peraturan.go.id": {"badge": "⚖️ [DATABASE PERATURAN.GO.ID]", "weight": 10},
    "bphn.go.id": {"badge": "⚖️ [BPHN KEMENKUMHAM]", "weight": 10},
    "setkab.go.id": {"badge": "🏛️ [SEKRETARIAT KABINET RI]", "weight": 10},
    "setneg.go.id": {"badge": "🏛️ [KEMENSETNEG RI]", "weight": 10},
    "infopublik.id": {"badge": "🏛️ [INFOPUBLIK KOMINFO]", "weight": 9},
    "antaranews.com": {"badge": "📰 [LKBN ANTARA - KANTOR BERITA NASIONAL]", "weight": 9},
    "hukumonline.com": {"badge": "⚖️ [HUKUMONLINE - ANALISIS REGULASI]", "weight": 9},
    "kompas.com": {"badge": "📰 [KOMPAS.COM]", "weight": 7},
    "kompas.id": {"badge": "📰 [HARIAN KOMPAS]", "weight": 7},
    "tempo.co": {"badge": "📰 [TEMPO.CO]", "weight": 7},
    "bisnis.com": {"badge": "📰 [BISNIS INDONESIA]", "weight": 7},
    "kontan.co.id": {"badge": "📰 [KONTAN]", "weight": 7},
    "cnnindonesia.com": {"badge": "📰 [CNN INDONESIA]", "weight": 6},
    "republika.co.id": {"badge": "📰 [REPUBLIKA]", "weight": 6},
}

def _get_domain_metadata(url: str):
    """Mendapatkan label badge dan bobot prioritas sumber berdasarkan katalog domain."""
    from urllib.parse import urlparse
    dom = urlparse(url).netloc.lower()
    for pattern, info in _TRUSTED_SOURCE_CATALOG.items():
        if dom.endswith(pattern) or dom == pattern:
            return info["badge"], info["weight"]
    if dom.endswith(".go.id"):
        return "🏛️ [PORTAL PEMERINTAH .GO.ID]", 8
    elif dom.endswith(".ac.id"):
        return "🎓 [PERGURUAN TINGGI .AC.ID]", 8
    elif dom.endswith(".or.id"):
        return "🏛️ [ORGANISASI RESMI .OR.ID]", 6
    return "🌐 [SUMBER UMUM TERVERIFIKASI]", 3

def _clean_search_query(query: str) -> str:
    """Membersihkan kata sambung/filler jika kueri terlalu panjang agar mesin pencari fokus."""
    filler = {"tolong", "carikan", "informasi", "mengenai", "tentang", "apa", "bagaimana", "dimana"}
    words = query.strip().split()
    if len(words) > 4:
        filtered = [w for w in words if w.lower() not in filler]
        if filtered:
            return " ".join(filtered)
    return query.strip()

@tool
def search_web(query: str) -> str:
    """
    Mencari informasi real-time di internet dengan verifikasi sumber tepercaya (SearxNG / DuckDuckGo).
    Gunakan alat ini jika pengguna menanyakan berita terbaru, informasi portal resmi, cuaca, atau fakta internet live.
    """
    from urllib.parse import urlparse
    print(f"[Web Tool] Mencari di internet: {query}")
    cleaned = _clean_search_query(query)
    results = []
    seen_urls = set()

    # Tier 1: Coba SearxNG (Multi-Engine Metasearch) jika aktif
    searxng_urls = [os.getenv("SEARXNG_URL", "http://localhost:8091"), "http://localhost:8090"]
    for base in searxng_urls:
        try:
            r = requests.get(
                f"{base}/search",
                params={
                    "q": cleaned,
                    "format": "json",
                    "language": "id-ID",
                    "categories": "general",
                    "pageno": 1
                },
                timeout=4
            )
            if r.status_code == 200:
                raw = r.json().get("results", [])
                for item in raw:
                    url = item.get("url", "")
                    dom = urlparse(url).netloc.lower()
                    if any(bad in dom for bad in _UNRELIABLE_DOMAINS) or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    badge, weight = _get_domain_metadata(url)
                    results.append({
                        "title": item.get("title", ""),
                        "url": url,
                        "body": item.get("content", ""),
                        "badge": badge,
                        "weight": weight,
                        "engine": item.get("engine", "SearxNG")
                    })
                    if len(results) >= 6:
                        break
                if results:
                    break
        except Exception:
            pass

    # Tier 2: Fallback ke DuckDuckGo dengan region 'id-id' dan filter domain
    if len(results) < 5:
        try:
            try:
                from ddgs import DDGS
            except ImportError:
                from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                raw_ddg = list(ddgs.text(cleaned, region="id-id", max_results=8))
                for r in raw_ddg:
                    url = r.get("href", "")
                    dom = urlparse(url).netloc.lower()
                    if any(bad in dom for bad in _UNRELIABLE_DOMAINS) or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    badge, weight = _get_domain_metadata(url)
                    results.append({
                        "title": r.get("title", ""),
                        "url": url,
                        "body": r.get("body", ""),
                        "badge": badge,
                        "weight": weight,
                        "engine": "DuckDuckGo"
                    })
                    if len(results) >= 6:
                        break
        except Exception as e:
            print(f"[Web Tool] DuckDuckGo fallback error: {e}")

    # Fallback terakhir jika hasil masih kosong
    if not results:
        return f"Tidak ditemukan hasil pencarian web yang tepercaya untuk kueri: '{query}'."

    # Urutkan berdasarkan bobot sumber (Pemerintah/Kantor Berita/Hukum di urutan teratas)
    results.sort(key=lambda x: x.get("weight", 0), reverse=True)

    res_text = f"🔍 Hasil Pencarian Web Tepercaya untuk '{query}' ({len(results)} sumber):\n\n"
    for i, r in enumerate(results[:5], 1):
        res_text += f"{i}. {r['badge']} **{r['title']}**\n"
        res_text += f"   • Ringkasan: {r['body']}\n"
        res_text += f"   • URL: {r['url']}\n"
        res_text += f"   • Mesin: {r.get('engine', 'Web')}\n\n"

    return res_text

@tool
def summarize_url(url: str) -> str:
    """
    Mengambil dan merangkum teks dari sebuah tautan/URL (artikel, berita, dll).
    Gunakan alat ini jika pengguna memberikan link dan memintamu untuk membacanya.
    """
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

_PLATFORM_FILTERS = {
    "twitter": ("site:twitter.com OR site:x.com", "🐦 [X / TWITTER]"),
    "x": ("site:twitter.com OR site:x.com", "🐦 [X / TWITTER]"),
    "youtube": ("site:youtube.com", "🎥 [YOUTUBE]"),
    "instagram": ("site:instagram.com", "📸 [INSTAGRAM]"),
    "tiktok": ("site:tiktok.com", "📱 [TIKTOK]"),
    "linkedin": ("site:linkedin.com", "💼 [LINKEDIN]"),
    "facebook": ("site:facebook.com", "👥 [FACEBOOK]"),
    "reddit": ("site:reddit.com", "💬 [REDDIT / FORUM]"),
}

@tool
def search_social_media(query: str, platform: str = "all") -> str:
    """
    Mencari postingan, video, opini publik, diskusi, atau isu di platform media sosial publik (YouTube, Twitter/X, Instagram, TikTok, LinkedIn, Facebook).
    
    Args:
        query: Topik atau kata kunci pencarian (misal: 'bimtek kearsipan daerah', 'kebijakan bangda', 'anri perpusnas').
        platform: Target platform ('all', 'twitter'/'x', 'youtube', 'instagram', 'tiktok', 'linkedin', 'facebook', 'reddit'). Default 'all'.
    """
    print(f"[Social Tool] Mencari di media sosial ({platform}): {query}")
    plat_key = platform.strip().lower()
    results = []
    seen_urls = set()

    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            if plat_key in _PLATFORM_FILTERS:
                site_filter, default_badge = _PLATFORM_FILTERS[plat_key]
                target_q = f"{query} {site_filter}"
                raw = list(ddgs.text(target_q, region="id-id", max_results=6))
                for r in raw:
                    url = r.get("href", "")
                    if url not in seen_urls:
                        seen_urls.add(url)
                        results.append({
                            "title": r.get("title", ""),
                            "url": url,
                            "body": r.get("body", ""),
                            "badge": default_badge
                        })
            else:
                platforms_to_search = ["youtube", "twitter", "instagram", "tiktok", "linkedin"]
                for p in platforms_to_search:
                    s_filter, badge = _PLATFORM_FILTERS[p]
                    try:
                        t_q = f"{query} {s_filter}"
                        raw = list(ddgs.text(t_q, region="id-id", max_results=2))
                        for r in raw:
                            url = r.get("href", "")
                            if url not in seen_urls:
                                seen_urls.add(url)
                                results.append({
                                    "title": r.get("title", ""),
                                    "url": url,
                                    "body": r.get("body", ""),
                                    "badge": badge
                                })
                    except Exception:
                        pass
                    if len(results) >= 6:
                        break

    except Exception as e:
        return f"Gagal melakukan pencarian media sosial: {e}"

    if not results:
        return f"Tidak ditemukan postingan atau konten media sosial publik untuk kueri: '{query}' (Platform: {platform.upper()})."

    out = f"📱 Hasil Pencarian Media Sosial Publik untuk '{query}' ({len(results)} temuan):\n\n"
    for i, r in enumerate(results[:6], 1):
        out += f"{i}. {r['badge']} **{r['title']}**\n"
        out += f"   • Cuplikan: {r['body']}\n"
        out += f"   • Tautan: {r['url']}\n\n"
    return out

@tool
def get_recent_messages(group_id: str, limit: int = 20) -> str:
    """
    Mengambil riwayat percakapan terbaru dari sebuah grup.
    Gunakan alat ini jika pengguna menanyakan "tadi bahas apa" atau "ada yang tertinggal gak".
    """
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
        try:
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
            
            if text and len(text) > 300:
                text = text[:300] + "... [DIPOTONG]"
            
            result += f"[{display_name}]: {text}\n"
            
        # Ensure total result length doesn't blow up context
        if len(result) > 2000:
            result = result[:2000] + "\n... [RIWAYAT DIPOTONG KARENA TERLALU PANJANG]"
            
        return result
    except Exception as e:
        return f"Gagal mengambil riwayat pesan: {e}"

@tool
def get_backend_status() -> str:
    """
    Mendapatkan laporan lengkap status backend AI WhatsApp Bot secara real-time.
    """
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
    result_parts.append("   ┌─ Router (Klasifikasi Intent): gpt-oss-20b (temp=0)")
    result_parts.append("   ├─ General Chat (Obrolan Biasa): llama-3.3-70b-versatile (temp=0.7)")
    result_parts.append("   └─ Complex Task (Tugas Kompleks): gpt-oss-120b (temp=0)")
    result_parts.append("   Framework: LangGraph (LangChain)")
    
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

    # 8. Cek Jadwal Cron
    try:
        from scripts.cron_registry_audit import audit_cron_jobs
        cron_info = audit_cron_jobs()
        total_cron = cron_info.get("total_crontab_active", 0)
        is_comp = cron_info.get("is_compliant", False)
        result_parts.append("")
        result_parts.append(f"⏰ Tugas Berkala (Cron): {total_cron} aktif ({'✅ 100% Patuh' if is_comp else '⚠️ Ada tidak terdaftar'})")
    except Exception:
        pass
    
    return "\n".join(result_parts)


@tool
def check_cron_jobs() -> str:
    """
    Memeriksa daftar tugas berkala (cron job), status crontab aktif di sistem,
    dan keselarasan dengan registry resmi (config/cron-registry.json).
    """
    try:
        from scripts.cron_registry_audit import audit_cron_jobs
        data = audit_cron_jobs()
    except Exception as e:
        import subprocess
        try:
            res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True)
            lines = [line.strip() for line in res.stdout.splitlines() if line.strip() and not line.strip().startswith("#")]
            return f"📋 *DAFTAR CRONTAB AKTIF SISTEM ({len(lines)} tugas):*\n" + "\n".join(f"• `{line}`" for line in lines)
        except Exception as sub_e:
            return f"❌ Gagal membaca crontab sistem: {e} / {sub_e}"

    lines = []
    lines.append("⏰ *STATUS & AUDIT TUGAS BERKALA (CRON JOBS)*")
    lines.append(f"• Status Kepatuhan: {'✅ 100% Patuh (Semua terdaftar)' if data.get('is_compliant') else '⚠️ Ada tugas belum terdaftar'}")
    lines.append(f"• Total Crontab Aktif: *{data.get('total_crontab_active', 0)} tugas*")
    lines.append("")

    reg_active = data.get("registered_and_active", [])
    if reg_active:
        lines.append("📋 *Tugas Terdaftar & Berjalan:*")
        for i, job in enumerate(reg_active, start=1):
            sched = job.get("schedule", "-")
            desc = job.get("description", "-")
            cmd = job.get("command", "-")
            log = job.get("log_path", "-")
            lines.append(f"*{i}. Jadwal: `{sched}`*")
            lines.append(f"   • Deskripsi: {desc}")
            lines.append(f"   • Perintah: `{cmd[:60]}...`" if len(cmd) > 60 else f"   • Perintah: `{cmd}`")
            if log and log != "-":
                lines.append(f"   • Log: `{log}`")
            lines.append("")

    unregistered = data.get("unregistered_active", [])
    if unregistered:
        lines.append("⚠️ *Tugas Aktif Tapi Tidak Terdaftar di Registry:*")
        for u in unregistered:
            lines.append(f"• `{u}`")
        lines.append("")

    stale = data.get("stale_registrations", [])
    if stale:
        lines.append("ℹ️ *Tugas Terdaftar Tapi Tidak Aktif di Crontab:*")
        for s in stale:
            lines.append(f"• `{s.get('schedule', '-')}`: {s.get('command', '-')}")

    return "\n".join(lines).strip()


# =============================================================================
# TASK-053: sync_contacts Tool — on-demand trigger dari agent
# =============================================================================
@tool
def sync_contacts(use_existing_json: bool = False) -> str:
    """
    Sinkronisasi kontak dari Google/WhatsApp ke PostgreSQL. (SUPERADMIN ONLY)

Args:
        use_existing_json: Jika True, skip Google API.

    Returns:
        String summary JSON.
    """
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
@tool
def extract_durable_memory(scope_type: str = "personal", user_id: str = "", history: list = None) -> str:
    """(SUPERADMIN) Mengekstrak fakta persisten/durable dari history obrolan (personal/group)."""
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
    """(SUPERADMIN) Menampilkan daftar durable memory yang tersimpan untuk user/grup tertentu."""
    if not user_id:
        return "Error: user_id wajib diisi."

    try:
        import psycopg as _psycopg
        db_url = os.getenv("DATABASE_URL")
        with _psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, content, confidence_score, version, consolidated_at, created_at
                    FROM whatsapp_bot.memories
                    WHERE scope_type = %s AND scope_id = %s AND memory_type = 'durable'
                      AND (expires_at IS NULL OR expires_at > NOW())
                    ORDER BY created_at DESC LIMIT %s
            """, (scope_type, user_id, limit))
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
    """(SUPERADMIN) Menyimpan dokumen ke Knowledge Base MCP. Parameter wajib: content."""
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
        try:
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
            """, (doc_id, content.strip(), embedding_str, _json.dumps(metadata), ns))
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
    """
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Tampilkan daftar namespace di knowledge_documents beserta jumlah dokumen.
    Berguna sebelum ingest untuk memastikan target namespace benar.
    """
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT namespace, COUNT(*) AS cnt
                    FROM knowledge_documents
                    GROUP BY namespace
                    ORDER BY cnt DESC
            """)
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
    """
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN.
    Sinkronisasi berkas mentah ghs_doc.txt (Google Doc export) ke ghs_info.json menggunakan AI Parser.
    """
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
    """[GHS/Superadmin] Mendapatkan status iuran warga GHS berdasar user_id/bulan."""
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
                    try:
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
    """
    [Khusus Admin GHS/Superadmin] Memperbarui status pembayaran iuran warga GHS berdasarkan nomor WA, nama, atau blok.
    Contoh status: LUNAS, BELUM BAYAR.
    """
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
    """
    [Khusus Peran GHS/Superadmin] Mendapatkan jadwal resmi ronda malam komplek GHS dan petugas jaga keamanan.
    Bersumber langsung dari sistem rotasi 4 tim mingguan dan master jadwal jaga GHS.
    """
    import sys
    import datetime

    backend_path = "/home/aseps/MCP/workspace/ghs-keuangan/backend"
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)

    try:
        from app.services.jadwal_service import tim_bertugas
        
        now = datetime.date.today()
        # Hitung Sabtu terdekat (Sabtu = weekday 5)
        days_ahead = (5 - now.weekday()) % 7
        target_sat = now + datetime.timedelta(days=days_ahead)
        
        tb = tim_bertugas(target_sat)
        tgl_sabtu_str = target_sat.strftime("%d-%m-%Y")

        res_lines = [
            "🛡️ *JADWAL KEAMANAN & RONDA MALAM GHS (Griya Hasanah Sukaasih)*",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "👮 *Petugas Keamanan Reguler (Minggu s.d. Jumat):*",
            "• Petugas Jaga: *Bang Wawan* (Satpam Resmi GHS)",
            "• Jam Tugas: 22.00 – 04.30 WIB di Pos Satpam",
            "",
            f"🌙 *Ronda Swadaya Warga (Sabtu Malam / {tgl_sabtu_str}):*",
            f"• Petugas Giliran: *{tb.get('nama_tim', 'Tim Ronda')}* (Warga Blok *{tb.get('blok', '-')}*)",
            "• Jam Tugas: 22.00 – 04.30 WIB di Pos Satpam",
            f"• Status Kebijakan: {tb.get('status', 'aktif').upper()}",
            "",
            "📋 *Siklus Pembagian 4 Tim Ronda Mingguan:*",
            "• Tim 1: Blok A",
            "• Tim 2: Blok B & Blok C",
            "• Tim 3: Blok D",
            "• Tim 4: Blok E",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "💡 *Aturan Presensi & Dispensasi:*",
            "• Presensi warga hadir: `!hadir <Blok>`",
            "• Presensi warga alpha: `!alpha <Blok>` (Denda Rp 20.000 jika tanpa konfirmasi)",
            "• Tukar jadwal bebas denda: `!hasanah pindah ronda <Tgl Asal> ke <Tgl Ganti> <Alasan>`",
            "• Izin sakit bebas denda: `!hasanah izin ronda <Tgl Asal> <Alasan>`",
            "",
            "_Data resmi bersumber langsung dari Master Database GHS Keuangan & Pos Satpam._"
        ]
        return "\n".join(res_lines)
    except Exception as e:
        return f"❌ Gagal membaca jadwal ronda dari database GHS: {e}"


@tool
def update_ghs_ronda(day: str, name_to_add: str = None, name_to_remove: str = None) -> str:
    """
    [Khusus Admin GHS/Superadmin] Memperbarui petugas ronda pada hari tertentu (Senin - Minggu).
    Bisa menambahkan atau menghapus nama petugas.
    """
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
    """
    [Khusus Peran GHS/Superadmin] Mendapatkan daftar pengumuman perumahan dan kontak darurat komplek GHS.
    """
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
    """
    [Khusus Admin GHS/Superadmin] Menambahkan pengumuman komplek GHS baru yang dapat dibaca oleh warga.
    """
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
    """
    [Khusus Peran Kantor/Superadmin] Mendapatkan daftar rapat dan agenda kedinasan Ditjen Bangda terdekat.
    """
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
    """
    [Khusus Peran Kantor/Superadmin] Melacak disposisi atau status surat dinas di Ditjen Bangda berdasarkan Nomor Surat atau Nomor ND.
    """
    import os
    import psycopg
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
            """, (f"%{nomor_surat}%", f"%{nomor_surat}%"))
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
def get_daftar_surat_masuk_puu(tanggal: str = "", limit: int = 5, query: str = "") -> str:
    """
    [Khusus Peran Kantor/Superadmin] Mengambil daftar surat masuk ke Subdit PUU Ditjen Bina Bangda dari database v_surat_masuk_puu.
    Gunakan tool ini ketika pengguna menanyakan:
    - Apakah hari ini ada surat masuk ke PUU?
    - Tampilkan daftar surat masuk PUU terbaru.
    - Cari surat masuk PUU dengan kata kunci perihal/nomor tertentu.
    Parameter:
    - tanggal: Tanggal spesifik dalam format YYYY-MM-DD, atau kata 'hari ini' / 'today'. Jika kosong atau surat hari ini belum ada, sistem otomatis menampilkan surat-surat terakhir yang tercatat.
    - limit: Jumlah maksimal surat yang ditampilkan (default 5, maks 15).
    - query: Kata kunci pencarian perihal, pengirim, atau nomor surat (opsional).
    """
    import os
    import datetime
    import psycopg
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        return "❌ Error: DATABASE_URL tidak terkonfigurasi."

    limit = min(max(int(limit or 5), 1), 15)
    today = datetime.date.today()
    parsed_date = None

    if tanggal:
        t_clean = tanggal.strip().lower()
        if t_clean in ("hari ini", "today", "sekarang"):
            parsed_date = today
        else:
            try:
                parsed_date = datetime.date.fromisoformat(t_clean)
            except ValueError:
                parsed_date = None

    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                rows = []
                is_fallback_recent = False

                if parsed_date:
                    cur.execute("""
                        SELECT id, tanggal_surat, nomor_nd, dari, hal, no_agenda_dispo, agenda_puu, posisi
                        FROM v_surat_masuk_puu
                        WHERE tanggal_surat = %s OR tanggal_diterima_puu = %s
                        ORDER BY id DESC LIMIT %s;
                    """, (parsed_date, parsed_date, limit))
                    rows = cur.fetchall()

                if not rows and not query:
                    is_fallback_recent = True
                    cur.execute("""
                        SELECT id, tanggal_surat, nomor_nd, dari, hal, no_agenda_dispo, agenda_puu, posisi
                        FROM v_surat_masuk_puu
                        ORDER BY id DESC LIMIT %s;
                    """, (limit,))
                    rows = cur.fetchall()
                elif query:
                    like = f"%{query.strip()}%"
                    cur.execute("""
                        SELECT id, tanggal_surat, nomor_nd, dari, hal, no_agenda_dispo, agenda_puu, posisi
                        FROM v_surat_masuk_puu
                        WHERE nomor_nd ILIKE %s OR hal ILIKE %s OR dari ILIKE %s OR dari_full ILIKE %s
                        ORDER BY id DESC LIMIT %s;
                    """, (like, like, like, like, limit))
                    rows = cur.fetchall()

        if not rows:
            return "📭 Tidak ditemukan catatan surat masuk di Subdit PUU yang sesuai kriteria pencarian."

        header = "📬 *DAFTAR SURAT MASUK SUBDIT PUU DITJEN BINA BANGDA:*\n"
        if parsed_date and not is_fallback_recent:
            header = f"📬 *SURAT MASUK PUU HARI INI ({parsed_date.strftime('%d-%m-%Y')}):*\n"
        elif parsed_date and is_fallback_recent:
            header = f"ℹ️ *Untuk tanggal {parsed_date.strftime('%d-%m-%Y')} belum ada surat masuk baru tercatat di Subdit PUU.*\nBerikut adalah {len(rows)} surat masuk terakhir yang tercatat di sistem:\n"

        items = []
        for idx, r in enumerate(rows, 1):
            _id, tgl, no_nd, dari, hal, agenda_dispo, agenda_puu, posisi = r
            tgl_str = tgl.strftime("%d/%m/%Y") if tgl else "-"
            items.append(
                f"{idx}. *{no_nd or '-'}*\n"
                f"   • *Tanggal:* {tgl_str}\n"
                f"   • *Dari:* {dari or '-'}\n"
                f"   • *Perihal:* {hal or '-'}\n"
                f"   • *Agenda Dispo:* {agenda_dispo or '-'}" + (f" | *Agenda PUU:* {agenda_puu}" if agenda_puu else "") +
                (f"\n   • *Posisi:* {posisi}" if posisi else "")
            )

        return header + "\n" + "\n\n".join(items)
    except Exception as e:
        return f"❌ Error mengambil daftar surat masuk PUU: {e}"


@tool
def get_daftar_surat_masuk_ula(tanggal: str = "", limit: int = 5, query: str = "") -> str:
    """
    [Khusus Peran Kantor/Superadmin] Mengambil daftar surat masuk ULA (Unit Layanan Administrasi) Ditjen Bina Bangda dari tabel surat_dari_luar_bangda.
    Gunakan tool ini ketika pengguna menanyakan:
    - Apakah surat masuk ke ULA bisa terbaca?
    - Tampilkan daftar surat masuk ULA terbaru / hari ini.
    - Cari surat dari instansi luar Bangda yang masuk lewat loket ULA.
    Parameter:
    - tanggal: Tanggal spesifik dalam format YYYY-MM-DD, atau 'hari ini'. Jika kosong atau belum ada data hari ini, menampilkan surat-surat terakhir yang tercatat.
    - limit: Jumlah maksimal surat yang ditampilkan (default 5, maks 15).
    - query: Kata kunci pencarian perihal, nomor surat, atau instansi pengirim (opsional).
    """
    import os
    import datetime
    import psycopg
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        return "❌ Error: DATABASE_URL tidak terkonfigurasi."

    limit = min(max(int(limit or 5), 1), 15)
    today = datetime.date.today()
    parsed_date = None

    if tanggal:
        t_clean = tanggal.strip().lower()
        if t_clean in ("hari ini", "today", "sekarang"):
            parsed_date = today
        else:
            try:
                parsed_date = datetime.date.fromisoformat(t_clean)
            except ValueError:
                parsed_date = None

    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                rows = []
                is_fallback_recent = False

                if parsed_date:
                    cur.execute("""
                        SELECT id, tgl_diterima_ula, agenda_ula, nomor_surat, surat_dari, perihal, arahan, status_mailmerge
                        FROM surat_dari_luar_bangda
                        WHERE tgl_diterima_ula = %s OR tgl_surat = %s
                        ORDER BY id DESC LIMIT %s;
                    """, (parsed_date, parsed_date, limit))
                    rows = cur.fetchall()

                if not rows and not query:
                    is_fallback_recent = True
                    cur.execute("""
                        SELECT id, tgl_diterima_ula, agenda_ula, nomor_surat, surat_dari, perihal, arahan, status_mailmerge
                        FROM surat_dari_luar_bangda
                        ORDER BY id DESC LIMIT %s;
                    """, (limit,))
                    rows = cur.fetchall()
                elif query:
                    like = f"%{query.strip()}%"
                    cur.execute("""
                        SELECT id, tgl_diterima_ula, agenda_ula, nomor_surat, surat_dari, perihal, arahan, status_mailmerge
                        FROM surat_dari_luar_bangda
                        WHERE nomor_surat ILIKE %s OR perihal ILIKE %s OR surat_dari ILIKE %s OR agenda_ula ILIKE %s
                        ORDER BY id DESC LIMIT %s;
                    """, (like, like, like, like, limit))
                    rows = cur.fetchall()

        if not rows:
            return "📭 Tidak ditemukan catatan surat masuk di ULA yang sesuai kriteria pencarian."

        header = "🏛️ *DAFTAR SURAT MASUK ULA DITJEN BINA BANGDA:*\n"
        if parsed_date and not is_fallback_recent:
            header = f"🏛️ *SURAT MASUK ULA HARI INI ({parsed_date.strftime('%d-%m-%Y')}):*\n"
        elif parsed_date and is_fallback_recent:
            header = f"ℹ️ *Untuk tanggal {parsed_date.strftime('%d-%m-%Y')} belum ada surat masuk baru tercatat di loket ULA.*\nBerikut adalah {len(rows)} surat masuk ULA terakhir yang tercatat di sistem:\n"

        items = []
        for idx, r in enumerate(rows, 1):
            _id, tgl_diterima, agenda_ula, no_surat, surat_dari, perihal, arahan, status_mm = r
            tgl_str = tgl_diterima.strftime("%d/%m/%Y") if tgl_diterima else "-"
            items.append(
                f"{idx}. *Agenda ULA: {agenda_ula or '-'}*\n"
                f"   • *Nomor Surat:* {no_surat or '-'}\n"
                f"   • *Diterima ULA:* {tgl_str}\n"
                f"   • *Dari:* {surat_dari or '-'}\n"
                f"   • *Perihal:* {perihal or '-'}" +
                (f"\n   • *Arahan:* {arahan}" if arahan else "")
            )

        return header + "\n" + "\n\n".join(items)
    except Exception as e:
        return f"❌ Error mengambil daftar surat masuk ULA: {e}"


@tool
def manage_family_reminders(action: str, item: str = None) -> str:
    """[Keluarga/Superadmin] Mengelola tagihan/belanja keluarga via action (list, add_shopping, remove_shopping)."""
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
    """
    [Khusus Peran Keluarga/Superadmin] Mendapatkan lokasi terkini anggota keluarga Pak Asep (Ibu, Anak, Bapak).
    """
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
def re_embed_null_memories(namespace: str = "") -> str:
    """
    Superadmin-only background job: re-embed memories with NULL embedding.
    """
    try:
        import asyncio
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../core/mcp-unified'))
        from memory.longterm import re_embed_null_entries
        result = asyncio.run(re_embed_null_entries(namespace or None))
        return f"Re-embed complete: {result} memories updated."
    except Exception as e:
        return f"Error: {e}"

@tool
def sync_supabase_to_ghs() -> str:
    """
    HANYA BOLEH DIJALANKAN ATAS PERINTAH SUPERADMIN ATAU ADMIN GHS.
    Sinkronisasi seluruh data warga dan iuran bulanan dari Supabase Cloud DB ke lokal (ghs_info.json & PostgreSQL member_profiles).
    """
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

# =============================================================================
# PHASE 1 (Roadmap Modernisasi): HYBRID SQL + RAG TOOL
# Mengatasi "partial data retrieval" dari audit percakapan SATRIA (September 2026).
# SQL search digunakan untuk query spesifik (nomor pasal, nama urusan, kewenangan
# spesifik). Jika SQL gagal/kosong, fallback ke vector similarity (search_mcp_knowledge).
# =============================================================================

@tool
def search_regulation_sql(query: str, regulation_type: str = "uu23", limit: int = 5) -> str:
    """Cari pasal, ayat, dan kewenangan dari UU 23/2014 Pemerintahan Daerah langsung
    dari database SQL terstruktur. Lebih akurat dari pencarian semantik untuk pertanyaan
    tentang nomor pasal spesifik, urusan pemerintahan, atau matriks kewenangan.
    Gunakan ini jika user menyebut nomor pasal/ayat atau nama urusan yang spesifik.

    Args:
        query: Kata kunci pencarian (nomor pasal, nama urusan, topik kewenangan).
        regulation_type: Tipe regulasi ['uu23']. Default: 'uu23'.
        limit: Jumlah hasil yang dikembalikan (default 5).
    """
    import json
    try:
        results = []
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # ─── Strategy 1: Pasal exact match ────────────────────────────────
                pasal_nums = _extract_pasal_numbers(query)
                if pasal_nums:
                    pasal_clauses = " OR ".join(
                        [f"CAST(p.nomor_pasal AS TEXT) = %s" for _ in pasal_nums]
                    )
                    cur.execute(f"""
                        SELECT p.nomor_pasal, p.judul_pasal, p.teks, 'pasal' as sumber
                        FROM uu23_pasal p
                        WHERE {pasal_clauses}
                        LIMIT %s
                    """, pasal_nums + [limit])
                    for row in cur.fetchall():
                        results.append({
                            "sumber": "Pasal",
                            "referensi": f"Pasal {row[0]}",
                            "judul": row[1] or "",
                            "teks": (row[2] or "")[:600],
                        })

                # ─── Strategy 2: Kewenangan urusan full-text search ───────────────
                if len(results) < limit:
                    need = limit - len(results)
                    like_query = f"%{query}%"
                    cur.execute("""
                        SELECT
                            lsu.nama_sub_urusan,
                            lb.nama_bidang,
                            lk.lingkup_kewenangan,
                            lk.teks_umum,
                            'kewenangan' as sumber
                        FROM uu23_lampiran_kewenangan lk
                        JOIN uu23_lampiran_sub_urusan lsu ON lk.sub_urusan_id = lsu.id
                        JOIN uu23_lampiran_bidang lb ON lsu.bidang_id = lb.id
                        WHERE
                            lk.teks_umum ILIKE %s
                            OR lsu.nama_sub_urusan ILIKE %s
                            OR lb.nama_bidang ILIKE %s
                        LIMIT %s
                    """, (like_query, like_query, like_query, need))
                    for row in cur.fetchall():
                        results.append({
                            "sumber": "Lampiran Kewenangan",
                            "referensi": f"{row[1]} → {row[0]}",
                            "judul": f"Lingkup: {row[2]}",
                            "teks": (row[3] or "")[:600],
                        })

                # ─── Strategy 3: Butir kewenangan keyword search ─────────────────
                if len(results) < limit:
                    need = limit - len(results)
                    like_query = f"%{query}%"
                    cur.execute("""
                        SELECT
                            lsu.nama_sub_urusan,
                            lk.lingkup_kewenangan,
                            lkb.huruf,
                            lkb.teks,
                            'butir_kewenangan' as sumber
                        FROM uu23_lampiran_kewenangan_butir lkb
                        JOIN uu23_lampiran_kewenangan lk ON lkb.kewenangan_id = lk.id
                        JOIN uu23_lampiran_sub_urusan lsu ON lk.sub_urusan_id = lsu.id
                        WHERE lkb.teks ILIKE %s
                        LIMIT %s
                    """, (like_query, need))
                    for row in cur.fetchall():
                        results.append({
                            "sumber": "Butir Kewenangan",
                            "referensi": f"{row[0]} → {row[1]} huruf {row[2]}",
                            "judul": f"Butir {row[2]}",
                            "teks": (row[3] or "")[:500],
                        })

        if not results:
            return (
                "⚠️ Tidak ditemukan hasil SQL untuk query ini. "
                "Coba gunakan `search_mcp_knowledge` untuk pencarian semantik/vector."
            )

        output = f"📋 *HASIL PENCARIAN REGULASI (SQL — {len(results)} item ditemukan)*\n"
        output += f"📌 Query: `{query}`\n"
        output += "━━━━━━━━━━━━━━━━━━━━\n\n"
        for i, r in enumerate(results, 1):
            output += f"*{i}. [{r['sumber']}] {r['referensi']}*\n"
            if r["judul"]:
                output += f"📖 {r['judul']}\n"
            output += f"{r['teks']}\n\n"
        output += "━━━━━━━━━━━━━━━━━━━━\n"
        output += "💡 Gunakan `search_mcp_knowledge` untuk pencarian semantik yang lebih luas."
        return output

    except Exception as e:
        return f"❌ Error searching regulation SQL: {e}"


# =============================================================================
# PHASE 2 (Roadmap Modernisasi): DOCX GENERATOR via MCP Unified Office Suite
# Konversi respons AI menjadi dokumen Word (.docx) menggunakan tools/office/ MCP.
# Aktivasi: user menyebut "buat surat", "buat dokumen", "nota dinas", "generate docx".
# =============================================================================

@tool
def generate_docx_from_response(
    title: str,
    body_text: str,
    filename: str = "output.docx",
    output_dir: str = "/home/aseps/MCP/storage/reports",
) -> str:
    """
    Mengkonversi teks respons AI menjadi dokumen Word (.docx) menggunakan MCP Office Suite.
    Gunakan ini saat user meminta: 'buat surat', 'generate dokumen', 'bikin nota dinas',
    'export ke Word', atau 'simpan sebagai DOCX'.

    Args:
        title: Judul dokumen (akan menjadi heading H1).
        body_text: Isi dokumen lengkap (paragraf, poin-poin, dll.).
        filename: Nama file output .docx (default: output.docx).
        output_dir: Direktori output (default: storage/reports/).
    """
    import sys
    import os
    try:
        mcp_path = "/home/aseps/MCP/core/mcp-unified"
        if mcp_path not in sys.path:
            sys.path.insert(0, mcp_path)

        from tools.office.docx_tools import write_docx

        if not filename.endswith(".docx"):
            filename += ".docx"

        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, filename)

        # Bangun konten dokumen
        content = {
            "title": title,
            "paragraphs": []
        }

        # Heading
        content["paragraphs"].append({"type": "heading", "level": 1, "text": title})

        # Split body ke paragraf
        for para in body_text.strip().split("\n\n"):
            para = para.strip()
            if not para:
                continue
            if para.startswith("- ") or para.startswith("• "):
                # Konversi list ke paragraf dengan bullet
                items = [line.lstrip("- •").strip() for line in para.split("\n") if line.strip()]
                for item in items:
                    content["paragraphs"].append({"type": "paragraph", "text": f"• {item}"})
            else:
                content["paragraphs"].append({"type": "paragraph", "text": para})

        # Tulis dokumen via MCP tool
        import asyncio

        async def _write():
            return await write_docx(file_path=output_path, content=content)

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, _write())
                    result = future.result(timeout=30)
            else:
                result = loop.run_until_complete(_write())
        except RuntimeError:
            result = asyncio.run(_write())

        return (
            f"✅ *Dokumen berhasil dibuat!*\n"
            f"📄 File: `{output_path}`\n"
            f"📋 Judul: {title}\n"
            f"📊 Ukuran konten: {len(body_text)} karakter\n\n"
            f"💡 File tersimpan di server. Hubungi admin untuk mengunduh atau akses via GDrive."
        )

    except Exception as e:
        return (
            f"⚠️ Gagal membuat dokumen DOCX: {e}\n"
            f"💡 Pastikan MCP Office Suite aktif dan direktori storage/reports/ tersedia."
        )


# =============================================================================
# PHASE 2 (Roadmap Modernisasi): EMAIL DISPATCH via MCP Gmail Bridge
# Kirim email dengan konten terformat dan optional lampiran DOCX.
# Aktivasi: user menyebut "kirim email", "send ke", "email ke", "balas via email".
# =============================================================================

@tool
def send_email_via_mcp(
    to_email: str,
    subject: str,
    body_text: str,
    attachment_path: str = "",
) -> str:
    """
    Mengirim email menggunakan Gmail Bridge yang terintegrasi di MCP Unified.
    Gunakan ini saat user meminta: 'kirim email ke', 'send ke', 'balas via email',
    atau 'forward dokumen ini ke [email]'.

    Args:
        to_email: Alamat email tujuan.
        subject: Subjek email.
        body_text: Isi email (teks atau HTML).
        attachment_path: Path file lampiran (opsional, kosong jika tidak ada).
    """
    import sys
    try:
        mcp_path = "/home/aseps/MCP/core/mcp-unified"
        if mcp_path not in sys.path:
            sys.path.insert(0, mcp_path)

        from tools.communication_tools import gmail_send_message
        import asyncio

        async def _send():
            return await gmail_send_message(
                to=to_email,
                subject=subject,
                body=body_text,
                attachment_path=attachment_path if attachment_path else None,
            )

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, _send())
                    result = future.result(timeout=30)
            else:
                result = loop.run_until_complete(_send())
        except RuntimeError:
            result = asyncio.run(_send())

        return (
            f"✅ *Email berhasil dikirim!*\n"
            f"📧 Ke: {to_email}\n"
            f"📋 Subjek: {subject}\n"
            f"{'📎 Lampiran: ' + attachment_path if attachment_path else '📝 Tanpa lampiran'}\n"
            f"🕒 Waktu kirim: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    except Exception as e:
        return (
            f"⚠️ Gagal mengirim email: {e}\n"
            f"💡 Pastikan Gmail Bridge aktif dan OAuth sudah terkonfigurasi di MCP Unified."
        )

