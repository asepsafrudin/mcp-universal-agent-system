import os
import sys
try:
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../core/mcp-unified')))
    from memory.token_manager import token_manager
except Exception:
    class _FallbackTM:
        def count_tokens(self, text): return max(1, len(text or "") // 4)
    token_manager = _FallbackTM()
import json

# TASK-116 Epic 3 (116-K): MemForge Native Hooks
# Import dengan graceful fallback agar graph.py tidak crash jika paket belum tersedia
try:
    from memory.hooks import remember_result_background, recall_context_sync
    _MEMFORGE_HOOKS_AVAILABLE = True
except ImportError as _e:
    print(f"[MemForge] Hooks tidak tersedia (non-fatal): {_e}")
    _MEMFORGE_HOOKS_AVAILABLE = False
    def remember_result_background(*args, **kwargs): pass
    def recall_context_sync(*args, **kwargs): return ""

from typing import TypedDict, Annotated, Sequence
import operator

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
import datetime
from rbac import get_persona_for_user, USER_SEGMENTS

def apply_ecc_persona(base_persona: str, ecc_persona_name: str) -> str:
    if not ecc_persona_name:
        return base_persona
    persona_path = os.path.join(os.path.dirname(__file__), 'personas', f"{ecc_persona_name}.md")
    if os.path.exists(persona_path):
        try:
            with open(persona_path, 'r', encoding='utf-8') as f:
                return f.read() + "\n\n" + base_persona
        except Exception as e:
            print(f"Error loading ECC persona: {e}")
    return base_persona

from langchain_core.messages import trim_messages
from token_callback import TokenTrackerCallback
# TASK-064 (Fase 4 Quality-of-Life): Keyword detection untuk regulasi
# =============================================================================
# Karena LLM (llama-3.3-70b) tidak otomatis trigger search_mcp_knowledge untuk
# pertanyaan regulasi (TASK-063 Test 2 gagal: "UU 23 Pasal 343" return "tidak
# ditemukan"), kita inject instruksi di level kode.
#
# Prinsip: pemicu deterministik di kode (bukan diharapkan dari LLM),
# recency bias — instruksi disisipkan SETELAH pesan user di state['messages']
# (di posisi terakhir) supaya LLM paling memperhatikan.
# =============================================================================
import re as _re_module
REGULATION_KEYWORDS = [
    r"\buu\b", r"\bundang[-\s]?undang\b", r"\bperda\b",
    r"peraturan\s+daerah", r"\bpermen\b", r"peraturan\s+menter[i]?",
    r"\bpemprov\b", r"\bpermkab\b", r"\bpermkot\b",
    r"\bpasal\b", r"\b ayat\b", r"\bbumd\b", r"\bbumdes?\b",
    r"\bapbd\b", r"\bapbn\b", r"\bregulasi\b", r"\bperaturan\b",
    r"\bperpres\b", r"\binpres\b", r"\braperda\b", r"\bRaperda\b",
    r"\bRUU\b", r"\bKeppres\b", r"\bInpres\b",
    r"\bPergub\b", r"\bPerbup\b", r"\bPerwali\b",
    r"\bsaran\b", r"\bmasukan\b", r"\bsarmak\b", r"\bevaluasi\b",
    r"!telaah\b", r"!kaji\b", r"\btelaah\b", r"\bkaji\b",
    r"\bdoktrin\b", r"\bultra\s+vires\b", r"\bsoerjono\b", r"\bsoekanto\b",
    r"\bmochtar\b", r"\bjimly\b", r"\bria\b", r"\bharmonisasi\b",
    r"\bdisharmoni\b", r"\bkonstitusional\b", r"\bpreseden\b",
    r"\btata\s+naskah\b", r"\bnaskah\s+dinas\b", r"\bformat\s+surat\b",
    r"\bkode\s+klasifikasi\b", r"\brpjmd\b", r"\brpjpd\b", r"\brkpd\b",
    r"\brtrw\b", r"\btata\s+ruang\b", r"\bpersub\b", r"\bsotk\b",
    r"\bkeuangan\s+desa\b", r"\bsiskeudes\b", r"\bhkpd\b", r"\bpdrd\b",
    r"\bretribusi\b", r"\bpdp\b", r"\bdata\s+pribadi\b", r"\badminduk\b",
    r"\bsmki\b", r"\b1/2023\b", r"\b83/2022\b", r"\b9/2025\b",
    r"\b86/2017\b", r"\b13/2016\b", r"\b20/2018\b", r"\b113/2014\b",
    r"\bmk\s+137\b",
]
_REGULATION_PATTERN = _re_module.compile("|".join(REGULATION_KEYWORDS), _re_module.IGNORECASE)


def detect_regulation_keywords(text):
    if not text or not isinstance(text, str):
        return False
    return bool(_REGULATION_PATTERN.search(text))


def build_regulation_injection():
    """Instruksi format dan template eksekutif WhatsApp untuk respon saran/masukan regulasi, telaah doktrin, dan dokumen."""
    return (
        "ATURAN KONSULTASI REGULASI & PENYAJIAN SARAN/MASUKAN (KEMENDAGRI STANDARDS):\n"
        "1. Panggil tool `search_mcp_knowledge` terlebih dahulu.\n"
        "2. PANDUAN DOKTRIN HUKUM KEMENDAGRI (UPDATE 2026):\n"
        "   - Tata Naskah Dinas (Permendagri 1/2023): Font Arial 11 pt, margin 2-1.5-2.5-2 cm, naskah pengaturan (Regeling) dilarang bergelar/NIP, naskah dinas penugasan wajib bergelar & NIP, serta TTE BSrE BSSN.\n"
        "   - Evaluasi RPJPD/RPJMD Provinsi (Permendagri 86/2017): Dilakukan Ditjen Bangda maksimal 15 hari kerja sejak berkas lengkap (6 berkas), output Kepmen Mendagri, penyempurnaan Pemda 7 hari kerja.\n"
        "   - Evaluasi RTRW (Permendagri 13/2016): Syarat mutlak Persetujuan Substansi (Persub) Menteri ATR/BPN dan album peta BIG, batas 15 hari kerja.\n"
        "   - Larangan Pembatalan Perda oleh Eksekutif (Putusan MK 137/2015 & 56/2016): Mendagri/Gubernur TIDAK BERWENANG membatalkan Perda sepihak (monopoli MA via Hak Uji Materil). Rekomendasikan negosiasi/revisi dan sanksi fiskal TKD (UU HKPD 1/2022 Pasal 99).\n"
        "   - Keuangan Desa (Permendagri 20/2018): Permendagri 113/2014 telah DICABUT, wajib merujuk Permendagri 20/2018 dan SISKEUDES.\n"
        "   - PDP Adminduk (UU 27/2022 & Permendagri 57/2021): Zero local storage aplikasi daerah, notifikasi insiden kebocoran wajib 3x24 jam ke warga & BSSN.\n"
        "3. Jika user meminta telaah hukum, audit draf, kajian kebijakan, atau menguji pasal (!telaah / !kaji / evaluasi regulasi), gunakan `legal_evaluate_doctrine_tool` atau `legal_analyze_dependencies_tool`.\n"
        "   Sajikan hasil telaah dengan format Executive Brief: (a) Status Kelayakan (🟢 Lulus / 🟡 Perlu Revisi / 🔴 Rawan Ultra Vires), (b) Uji Kewenangan Delegasi & Konstitusionalitas (Jimly Asshiddiqie), (c) Uji Efektivitas Lapangan & Daya Laku Sosiologis (Soerjono Soekanto), (d) Uji Beban Biaya & RIA (Inpres 7/2017), dan (e) Rekomendasi Klausul Aman (Safe Drafting).\n"
        "4. Jika user meminta dokumen, surat, atau saran masukan (dari K/L atau Pemda), JANGAN gunakan format daftar polos monoton. Gunakan TEMPLATE KARTU EKSEKUTIF WHATSAPP berikut agar rapi, berwibawa, dan tidak membosankan:\n\n"
        "🏛️ *ARSIP MASUKAN REGULASI*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📌 *Instansi Pengusul:* [Nama Instansi / Pemda]\n"
        "📜 *Regulasi Sasaran:* [UU / Regulasi Target]\n"
        "📬 *Nomor Surat:* `[Nomor Surat Dinas]`\n"
        "📅 *Tanggal Surat:* [Tanggal Surat]  |  *Sifat:* [Sifat Surat]\n"
        "🎯 *Tujuan:* [Penerima Surat]\n\n"
        "📝 *Perihal & Ringkasan:*\n"
        "> [Perihal dan ringkasan isi surat/masukan secara lugas]\n\n"
        "⚖️ *Pokok Rekomendasi & Norma:*\n"
        "• [Butir rekomendasi / pasal yang diusulkan atau dipertahankan]\n\n"
        "📥 *Akses Berkas Dokumen:*\n"
        "🔗 [Buka / Unduh Dokumen Asli](Link File GDrive)\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Catatan: Jika ada lebih dari satu dokumen yang relevan, sajikan masing-masing dokumen dalam kartu berbingkai terpisah seperti format di atas. Pastikan tautan Google Drive disertakan secara utuh."
    )


GHS_RULES_KEYWORDS = [
    r"\bad\b", r"\bart\b", r"\bad/art\b", r"\bad-art\b",
    r"\banggaran\s+dasar\b", r"\banggaran\s+rumah\s+tangga\b",
    r"\baturan\b", r"\btata\s+tertib\b", r"\bdenda\b",
    r"\bronda\b", r"\bsanksi\b", r"\biuran\b", r"\bpaguyuban\b",
    r"\bwarga\b", r"\btata\s+kelola\b"
]
_GHS_RULES_PATTERN = _re_module.compile("|".join(GHS_RULES_KEYWORDS), _re_module.IGNORECASE)


def detect_ghs_rules_keywords(text):
    if not text or not isinstance(text, str):
        return False
    return bool(_GHS_RULES_PATTERN.search(text))


def build_ghs_rules_injection():
    """Instruksi singkat agar agent memanggil search_ghs_rules untuk pertanyaan GHS."""
    return (
        "Jika pertanyaan terkait aturan/denda/ronda/AD-ART GHS, panggil tool "
        "`search_ghs_rules` terlebih dahulu dan sertakan sitasi pasal/bab."
    )

MEMORY_KEYWORDS = [
    r"\bingat\b", r"\bmemori\b", r"\bmemory\b", r"\bltm\b", r"\bcari memori\b", r"\bsimpan\b",
    r"\blupa\b", r"\briwayat\b", r"\bchat\b", r"\bpesan\b", r"\bwhatsapp\b", r"\bwa\b"
]
_MEMORY_PATTERN = _re_module.compile("|".join(MEMORY_KEYWORDS), _re_module.IGNORECASE)
def detect_memory_keywords(text): return bool(_MEMORY_PATTERN.search(text)) if text else False

KNOWLEDGE_KEYWORDS = [
    r"\bingest\b", r"\bknowledge\b", r"\bnamespace\b", r"\bbelajar\b", r"\bpengetahuan\b"
]
_KNOWLEDGE_PATTERN = _re_module.compile("|".join(KNOWLEDGE_KEYWORDS), _re_module.IGNORECASE)
def detect_knowledge_keywords(text): return bool(_KNOWLEDGE_PATTERN.search(text)) if text else False

KANTOR_KEYWORDS = [
    r"\bkantor\b", r"\bmeeting\b", r"\brapat\b", r"\bagenda\b", r"\bdisposisi\b", r"\btugas\b", r"\bsurat\b"
]
_KANTOR_PATTERN = _re_module.compile("|".join(KANTOR_KEYWORDS), _re_module.IGNORECASE)
def detect_kantor_keywords(text): return bool(_KANTOR_PATTERN.search(text)) if text else False

KELUARGA_KEYWORDS = [
    r"\bkeluarga\b", r"\breminder\b", r"\blokasi\b", r"\bdimana\b", r"\bistri\b", r"\banak\b"
]
_KELUARGA_PATTERN = _re_module.compile("|".join(KELUARGA_KEYWORDS), _re_module.IGNORECASE)
def detect_keluarga_keywords(text): return bool(_KELUARGA_PATTERN.search(text)) if text else False

CONTACT_KEYWORDS = [
    r"\bkontak\b", r"\bsync\b", r"\bgrup\b", r"\banggota\b", r"\bmember\b", r"\bnomor\b"
]
_CONTACT_PATTERN = _re_module.compile("|".join(CONTACT_KEYWORDS), _re_module.IGNORECASE)
def detect_contact_keywords(text): return bool(_CONTACT_PATTERN.search(text)) if text else False

# PHASE 2: Document & Email keyword detectors
DOCUMENT_KEYWORDS = [
    r"\bbuat\s+surat\b", r"\bbuat\s+dokumen\b", r"\bnota\s+dinas\b", r"\bgenerate\s+docx\b",
    r"\bexport\s+ke\s+word\b", r"\bsimpan\s+sebagai\b", r"\bdocx\b", r"\bword\s+dokumen\b",
    r"\blaporan\s+word\b", r"\bbuatkan\s+draft\b", r"\bbuatkan\s+surat\b",
    r"\bsurat\s+resmi\b", r"\bdraf\s+surat\b", r"\btemplate\s+surat\b",
]
_DOCUMENT_PATTERN = _re_module.compile("|".join(DOCUMENT_KEYWORDS), _re_module.IGNORECASE)
def detect_document_keywords(text): return bool(_DOCUMENT_PATTERN.search(text)) if text else False

EMAIL_KEYWORDS = [
    r"\bkirim\s+email\b", r"\bsend\s+email\b", r"\bemail\s+ke\b", r"\bforward\s+ke\b",
    r"\bbalas\s+via\s+email\b", r"\bkirim\s+ke\b.*\@", r"\bsend\s+ke\b",
]
_EMAIL_PATTERN = _re_module.compile("|".join(EMAIL_KEYWORDS), _re_module.IGNORECASE)
def detect_email_keywords(text): return bool(_EMAIL_PATTERN.search(text)) if text else False


from mcp_tools import (
    search_mcp_knowledge,
    list_synced_contacts,
    save_ltm_memory,
    search_ltm_memory,
    search_whatsapp_memory,
    get_group_members,
    find_contact_by_name,
    search_web,
    summarize_url,
    search_social_media,
    get_recent_messages,
    sync_contacts,
    get_backend_status,
    extract_durable_memory,   # TASK-055 Fase 2
    list_durable_memory,      # TASK-055 Fase 2
    set_kb_query_context,     # TASK-065
    _log_kb_query,            # TASK-065
    ingest_knowledge,         # TASK-067
    list_knowledge_namespaces,  # TASK-067
    re_embed_null_memories,   # Ronde-4: repair NULL embeddings
    # ROLE-BASED TOOLS
    sync_ghs_document,
    get_ghs_dues,
    update_ghs_dues,
    get_ronda_schedule,
    update_ghs_ronda,
    get_ghs_announcements,
    add_ghs_announcement,
    get_meeting_agenda,
    get_disposisi_status,
    manage_family_reminders,
    get_family_location,
    sync_supabase_to_ghs,
    search_ghs_rules,
    # ROADMAP MODERNISASI — Phase 1 & 2
    search_regulation_sql,     # Hybrid SQL+RAG (Phase 1)
    generate_docx_from_response,  # DOCX Generator (Phase 2)
    send_email_via_mcp,        # Email Dispatch (Phase 2)
)
# QUICK WIN #2: Import legal analysis tools yang sebelumnya tidak pernah
# diekspos ke ReAct agent WhatsApp. Aktif saat keyword regulasi terdeteksi
# untuk segmen superadmin dan kantor.
try:
    from mcp_tools import legal_evaluate_doctrine_tool, legal_analyze_dependencies_tool
except ImportError:
    # Fallback: bungkus dari mcp-unified tools langsung
    try:
        import sys
        _mcp_tools_path = "/home/aseps/MCP/core/mcp-unified"
        if _mcp_tools_path not in sys.path:
            sys.path.insert(0, _mcp_tools_path)
        from tools.legal_tools import legal_evaluate_doctrine, legal_analyze_dependencies
        from langchain_core.tools import tool as _lc_tool

        @_lc_tool
        def legal_evaluate_doctrine_tool(regulation_title: str, regulation_text: str, regulation_type: str = "perda") -> str:
            """Evaluasi produk hukum (Perda/Permen/Inpres/SK) berdasarkan 6 Dimensi BPHN Kemenkumham. Gunakan untuk analisis kualitas, kelengkapan, dan konsistensi regulasi."""
            import asyncio
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(
                    legal_evaluate_doctrine(
                        regulation_title=regulation_title,
                        regulation_text=regulation_text,
                        regulation_type=regulation_type,
                    )
                )
                if isinstance(result, dict):
                    return str(result)
                return result
            finally:
                loop.close()

        @_lc_tool
        def legal_analyze_dependencies_tool(regulation_id: str = "", regulation_title: str = "") -> str:
            """Peta hierarki dependensi regulasi: cari peraturan yang menjadi dasar hukum, turunan, dan yang terdampak dari suatu regulasi."""
            result = legal_analyze_dependencies(regulation_id=regulation_id, regulation_title=regulation_title)
            if isinstance(result, dict):
                return str(result)
            return result

    except Exception as _le:
        print(f"[LegalTools] ⚠️ Gagal import legal tools (non-fatal): {_le}")
        legal_evaluate_doctrine_tool = None
        legal_analyze_dependencies_tool = None

from mcp_bridge import get_dynamic_mcp_tools

# --- Tools ---
@tool
def get_current_time() -> str:
    """Mendapatkan informasi jam, tanggal, dan waktu saat ini secara real-time."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# --- State Definition ---
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    intent: str
    final_response: str
    user_id: str
    platform: str
    sender_id: str
    sender_name: str
    group_name: str
    conversation_id: str
    ecc_persona: str
    # PHASE 3 (Roadmap Modernisasi): Context memory field
    # Menyimpan domain tools yang digunakan dalam sesi ini untuk LTM.
    tool_domain: str  # e.g. "regulation", "document", "contact", "general"

# --- LLM Initialization (Dynamic per Role & Platform) ---

# TASK-188: Frontend Agent — persona frontend dirutekan ke model kuat (OpenRouter/Groq),
# BUKAN rantai default (Groq mixtral/llama3 atau Ollama lokal) yang cenderung hasilkan "AI slop".
FRONTEND_PERSONAS = {"frontend-designer", "frontend-critic"}


def _frontend_llm(ecc_persona: str):
    """Strong-model LLM untuk persona frontend.
    OpenRouter primer: gemini-2.5-flash (vision critic) / qwen3-32b (designer) bila OPENROUTER_API_KEY;
    fallback OpenAI gpt-4o. Return None jika gagal agar rantai default mengambil alih."""
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        if ecc_persona == "frontend-critic":
            model = os.getenv("FRONTEND_VISION_MODEL", "google/gemini-2.5-flash")
        else:
            model = os.getenv("FRONTEND_TEXT_MODEL", "qwen/qwen3-32b")
        try:
            return ChatOpenAI(
                api_key=or_key,
                base_url="https://openrouter.ai/api/v1",
                model=model,
                temperature=0.2,
                timeout=60,
                max_retries=2,
                **_real_httpx_clients(60),
            )
        except Exception as e:
            print(f"[LLM] OpenRouter frontend init failed: {e}")
    oai = os.getenv("OPENAI_API_KEY")
    if oai:
        try:
            return ChatOpenAI(api_key=oai, model="gpt-4o", temperature=0.2, timeout=30, max_retries=2, **_real_httpx_clients())
        except Exception as e:
            print(f"[LLM] OpenAI frontend init failed: {e}")
    return None


# TASK-188 stack fix: fork `httpx2` (dep openai 3.19.2) merusak transport — request.stream
# gagal assert isinstance(...ByteStream). Bypass: injeksikan REAL httpx client (legacy path
# didukung openai fork via is_legacy_httpx_*). Shared utk connection pooling.
import httpx as _httpx

_REAL_HTTPX_SYNC = None
_REAL_HTTPX_ASYNC = None


def _real_httpx_clients(timeout: int = 60):
    global _REAL_HTTPX_SYNC, _REAL_HTTPX_ASYNC
    if _REAL_HTTPX_SYNC is None:
        _REAL_HTTPX_SYNC = _httpx.Client(timeout=timeout)
    if _REAL_HTTPX_ASYNC is None:
        _REAL_HTTPX_ASYNC = _httpx.AsyncClient(timeout=timeout)
    return dict(http_client=_REAL_HTTPX_SYNC, http_async_client=_REAL_HTTPX_ASYNC)


def get_llm(role: str, platform: str, ecc_persona: str = None):
    """Mendapatkan LLM berdasarkan peran node dan platform dengan rantai provider sehat (Groq -> DeepSeek -> OpenRouter -> OpenAI).
    Persona frontend (frontend-designer/frontend-critic) dirutekan ke model kuat (TASK-188)."""
    # TASK-188: persona frontend -> strong model (bukan rantai default)
    if ecc_persona and ecc_persona in FRONTEND_PERSONAS:
        fl = _frontend_llm(ecc_persona)
        if fl is not None:
            return fl
        # gagal -> fall through ke rantai default

    temperature = 0 if role in ("router", "complex") else 0.7

    # 1. Untuk tugas complex reasoning, utamakan DeepSeek V3 atau OpenRouter Gemini 2.5 Flash jika tersedia
    if role == "complex":
        deepseek_key = os.getenv("DEEPSEEK_API_KEY")
        if deepseek_key:
            try:
                common = dict(api_key=deepseek_key, timeout=30, max_retries=2, base_url="https://api.deepseek.com", **_real_httpx_clients())
                model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
                return ChatOpenAI(**common, model=model, temperature=0)
            except Exception as e:
                print(f"[LLM] DeepSeek complex init failed: {e}, falling back to Groq/OpenRouter")

    # 2. Try Groq (Ultra-cepat untuk router & chat, menggunakan model aktif openai/gpt-oss-120b)
    groq_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY")
    if groq_key:
        try:
            common = dict(api_key=groq_key, timeout=30, max_retries=2, base_url="https://api.groq.com/openai/v1", **_real_httpx_clients())
            model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] Groq init failed: {e}, falling back to OpenRouter/DeepSeek")

    # 3. Try OpenRouter (google/gemini-2.5-flash)
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        try:
            common = dict(api_key=or_key, timeout=30, max_retries=2, base_url="https://openrouter.ai/api/v1", **_real_httpx_clients())
            model = os.getenv("OPENROUTER_CHAT_MODEL", "google/gemini-2.5-flash")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] OpenRouter init failed: {e}, falling back to DeepSeek")

    # 4. Try DeepSeek (jika belum terpilih di atas)
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key:
        try:
            common = dict(api_key=deepseek_key, timeout=30, max_retries=2, base_url="https://api.deepseek.com", **_real_httpx_clients())
            model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] DeepSeek init failed: {e}, falling back to OpenAI")

    # 5. Try OpenAI Direct (hanya jika diaktifkan eksplisit atau provider di atas tidak diset)
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key and os.getenv("SATRIA_ENABLE_OPENAI_DIRECT", "0") == "1":
        try:
            common = dict(api_key=openai_key, timeout=30, max_retries=2, **_real_httpx_clients())
            return ChatOpenAI(**common, model="gpt-4o", temperature=temperature)
        except Exception as e:
            print(f"[LLM] OpenAI init failed: {e}")

    return None


import re

# --- Prompt Truncation Utility ---
def _truncate_prompt(text: str, max_chars: int = 15000) -> str:
    """Memotong teks/prompt yang terlalu panjang agar aman dari token limit LLM."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n[...truncated...]"

# --- PII Sanitization Utility ---
def _sanitize_message(text: str) -> str:
    """Mask email addresses and phone numbers in the given text.
    Emails are replaced with ***@***.*** and phone numbers with ***-***-****.
    """
    if not text:
        return text
    # Mask emails
    email_pattern = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
    text = email_pattern.sub("***@***.***", text)
    # Mask phone numbers (simple patterns of digits with separators)
    phone_pattern = re.compile(r"\b\d{2,4}[-\.\s]?\d{2,4}[-\.\s]?\d{2,4}\b")
    text = phone_pattern.sub("***-***-****", text)
    return text


def is_simple_greeting(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    normalized = text.strip().lower()
    if not normalized:
        return True
    
    # Heuristik 105-D: Pesan pendek (<= 5 kata) yang bukan query kompleks.
    words = normalized.split()
    
    greeting_phrases = {
        "hai", "halo", "hi", "pagi", "siang", "malam", "assalamualaikum",
        "assalamu'alaikum", "selamat pagi", "selamat siang", "selamat malam",
        "terima kasih", "makasih", "ok", "oke", "mantap", "sip", "baik"
    }
    
    # Exact match sapaan
    if normalized in greeting_phrases:
        return True
    
    # Punctuation only
    if len(normalized) <= 4 and all(not ch.isalnum() for ch in normalized):
        return True
        
    # Heuristik panjang
    if len(words) <= 5:
        # Pengecualian kata-kata yang menandakan complex query (status, waktu, regulasi, kontak)
        complex_indicators = [
            "jam", "hari", "tanggal", "sekarang", "waktu", "date", "time", 
            "status", "backend", "cek", "cari", "buat", "update", "hapus", "sync",
            "apa", "siapa", "bagaimana", "dimana", "kapan", "kenapa", "mengapa",
            "uu", "pasal", "perda", "aturan", "kontak", "memori", "ltm", "ingest"
        ]
        if not any(ci in normalized for ci in complex_indicators):
            return True
            
    return False

# --- Nodes ---
def intent_router_node(state: AgentState) -> AgentState:
    # Analyzes the user's message and decides which specialty agent should handle it.
    # Currently supports: GENERAL_CHAT and COMPLEX_TASK.
    print(f"[Router] Menganalisis pesan dari {_sanitize_message(state['user_id'])} ({state['platform']})")
    last_message = state['messages'][-1].content

    if is_simple_greeting(last_message):
        print("[Router] Pesan singkat/sapaan terdeteksi, skip LLM router")
        return {"intent": "GENERAL_CHAT"}
    
    # Very basic heuristic/LLM router
    prompt = f"""
You are an intent router for a unified AI bot.
Your job is to read the User message and classify it into EXACTLY ONE of these two intents:

1. COMPLEX_TASK
Select this if the user:
- Asks for the current time, date, day, or year (e.g., "jam berapa", "hari apa", "tanggal berapa", "sekarang").
- Asks to search the web, social media, YouTube, Twitter/X, or get real-time information.
- Asks to search for documents, rules, legislation (PUU), archives, policies, or SOPs (e.g., "carikan aturan", "apa undang-undangnya", "cek arsip").
- Asks to sync, update, or list contacts (e.g., "sync kontak", "update google contacts", "tampilkan data kontak", "lihat kontak").
- Asks to find a contact, check group members, check recent group messages, or search WhatsApp memory (e.g., "siapa nama kontak ini", "apa riwayat pesan tadi", "siapa saja anggota grup").
- Asks to modify files, write long code, read external systems, or do step-by-step actions.

2. GENERAL_CHAT
Select this for everything else, such as:
- Simple questions, casual chat, greetings, or fact-checking (EXCEPT questions about time/date).
- Jokes, empathy, or general knowledge.

User message: {last_message}

Return ONLY the exact string: GENERAL_CHAT or COMPLEX_TASK.
"""
    intent = "GENERAL_CHAT"
    llm = get_llm(role="router", platform=state['platform'])
    if llm:
        try:
            cb = TokenTrackerCallback(task_id=state.get('conversation_id', 'unknown'), agent_id=state.get('sender_id') or state.get('user_id', 'unknown'), model_name=getattr(llm, 'model_name', 'unknown'))
            prompt = _truncate_prompt(prompt)
            res = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": [cb]})
            intent_response = res.content.strip().upper()
            if "COMPLEX" in intent_response:
                intent = "COMPLEX_TASK"
        except Exception as e:
            print(f"[Router] Gagal memanggil LLM: {e}, fallback ke GENERAL_CHAT")
            
    print(f"[Router] Terdeteksi intent: {intent}")
    return {"intent": intent}



_agent_cache = {}



def general_chat_node(state: AgentState) -> AgentState:
    """Handles general conversational queries quickly."""
    print("[Agent] Masuk ke jalur General Chat")
    
    llm = get_llm(role="chat", platform=state['platform'], ecc_persona=state.get('ecc_persona'))
    if llm:
        try:
            # Dynamic persona from RBAC
            # Jika di dalam grup, gunakan sender_id untuk menentukan persona
            effective_user_id = state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id']
            persona = get_persona_for_user(effective_user_id, state['platform'], sender_name=state.get('sender_name'))
            persona = apply_ecc_persona(persona, state.get('ecc_persona'))
                
            # TASK-116 Epic 3 (116-K): Injeksi Konteks MemForge untuk General Chat
            memforge_context = ""
            if _MEMFORGE_HOOKS_AVAILABLE and state.get('messages'):
                try:
                    last_msg = state['messages'][-1].content
                    memforge_context = recall_context_sync(
                        user_message=last_msg,
                        tool_domain="general",
                        user_id=effective_user_id
                    )
                except Exception:
                    pass

            mem_section = f"\n{memforge_context}" if memforge_context else ""
            sys_msg = SystemMessage(content=f"{persona}{mem_section}")
            cb = TokenTrackerCallback(task_id=state.get('conversation_id', 'unknown'), agent_id=effective_user_id, model_name=getattr(llm, 'model_name', 'unknown'))
            res = llm.invoke([sys_msg] + state['messages'], config={"callbacks": [cb]})
            response = res.content
        except Exception as e:
            response = f"Maaf, saya sedang mengalami gangguan koneksi. (Error: {e})"
    else:
        response = f"Echo (Mode Offline): {state['messages'][-1].content}"
        
    return {"messages": [AIMessage(content=response)], "final_response": response}


def complex_task_node(state: AgentState) -> AgentState:
    # Delegates complex tasks to MAF Engine / LangGraph ReAct Agent with real-time tool data injection.
    print("[Agent] Masuk ke jalur Tugas Kompleks (MAF Engine Delegation)")
    last_message = state['messages'][-1].content.lower()
    
    llm = get_llm(role="complex", platform=state['platform'], ecc_persona=state.get('ecc_persona'))
    
    if llm:
        try:
            # --- PRE-FETCH REAL-TIME DATA UNTUK QUERY SPESIFIK ---
            pre_fetched_context = ""
            is_status_query = False
            is_time_query = False
            
            # Deteksi pertanyaan tentang status/model backend
            status_keywords = ["status", "backend", "model ai", "model apa", "system info", 
                               "service health", "laporan status", "cek server", "aktif", 
                               "berjalan", "service", "laporan sistem", "cek backend"]
            if any(kw in last_message for kw in status_keywords):
                effective_user_id = state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id']
                user_segment = USER_SEGMENTS.get(effective_user_id, "default")
                if user_segment == "superadmin":
                    print("[Agent] Pre-fetching backend status for superadmin...")
                    is_status_query = True
                    status_data = get_backend_status.invoke({})
                    pre_fetched_context += f"\n[REAL_TIME_BACKEND_STATUS]\n{status_data}\n[/REAL_TIME_BACKEND_STATUS]\n"
                else:
                    print(f"[Agent] Rejecting status query from unauthorized user: {_sanitize_message(effective_user_id)} (segment: {user_segment})")
                    response = "Maaf, Anda tidak memiliki akses (role: superadmin) untuk melihat informasi status sistem backend."
                    return {"messages": [AIMessage(content=response)], "final_response": response}
            
            # Deteksi pertanyaan tentang waktu
            time_keywords = ["jam berapa", "hari apa", "tanggal berapa", "sekarang", "waktu", "date", "time"]
            if any(kw in last_message for kw in time_keywords):
                print("[Agent] Pre-fetching current time...")
                is_time_query = True
                import datetime as dt
                now = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                pre_fetched_context += f"\n[CURRENT_TIME]\n{now}\n[/CURRENT_TIME]\n"
            
            # Jika query status backend, langsung gunakan data real-time tanpa create_react_agent
            if is_status_query:
                persona = get_persona_for_user(
                    state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id'],
                    state['platform'],
                    sender_name=state.get('sender_name')
                )
                persona = apply_ecc_persona(persona, state.get('ecc_persona'))
                prompt = (
                    f"{persona}\n\n"
                    f"Pertanyaan pengguna: {state['messages'][-1].content}\n\n"
                    f"Berikut adalah data REAL-TIME dari sistem backend yang harus kamu sampaikan kepada pengguna. \n"
                    f"JANGAN mengarang data. Gunakan data di bawah ini untuk menjawab:\n\n"
                    f"{pre_fetched_context}\n\n"
                    f"Sampaikan data ini dalam format yang rapi dan mudah dibaca oleh pengguna. \n"
                    f"Jika ada komponen yang error atau tidak terhubung, sampaikan dengan jujur."
                )
                prompt = _truncate_prompt(prompt)
                res = llm.invoke([HumanMessage(content=prompt)])
                response = res.content
                return {"messages": [AIMessage(content=response)], "final_response": response}
            
            # Jika query waktu, langsung gunakan data real-time
            if is_time_query:
                persona = get_persona_for_user(
                    state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id'],
                    state['platform'],
                    sender_name=state.get('sender_name')
                )
                persona = apply_ecc_persona(persona, state.get('ecc_persona'))
                prompt = (
                    f"{persona}\n\n"
                    f"Pertanyaan pengguna: {state['messages'][-1].content}\n\n"
                    f"Waktu saat ini: {pre_fetched_context}\n\n"
                    f"Jawab dengan informasi waktu yang akurat ini."
                )
                prompt = _truncate_prompt(prompt)
                res = llm.invoke([HumanMessage(content=prompt)])
                response = res.content
                return {"messages": [AIMessage(content=response)], "final_response": response}
            
            # --- ROLE-BASED TOOLS GATING ---
            last_user_msg = state['messages'][-1].content if state['messages'] else ""
            keyword_detected = detect_regulation_keywords(last_user_msg)
            
            user_segment = USER_SEGMENTS.get(state['user_id'], "default")
            
            ghs_rules_detected = False
            memory_detected = False
            knowledge_detected = False
            kantor_detected = False
            keluarga_detected = False
            contact_detected = False
            
            if user_segment in ["ghs", "superadmin"]:
                ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
            if user_segment in ["superadmin", "kantor"]:
                memory_detected = detect_memory_keywords(last_user_msg)
                kantor_detected = detect_kantor_keywords(last_user_msg)
            if user_segment == "superadmin":
                knowledge_detected = detect_knowledge_keywords(last_user_msg)
                keluarga_detected = detect_keluarga_keywords(last_user_msg)
                contact_detected = detect_contact_keywords(last_user_msg)
            
            # PHASE 2: detect document/email intent
            document_detected = detect_document_keywords(last_user_msg)
            email_detected = detect_email_keywords(last_user_msg)

            # Base/Public tools (accessible by everyone)
            tools = [get_current_time, search_web, summarize_url, search_social_media, get_backend_status]

            # Tambahkan tools dinamis dari mcp-unified SESUAI ROLE (Phase 1 upgrade)
            try:
                # Role-aware loading: setiap segment mendapat subset tools yang relevan
                dynamic_tools = get_dynamic_mcp_tools(user_segment=user_segment)
                tools.extend(dynamic_tools)
                print(f"[Agent] Loaded {len(dynamic_tools)} dynamic MCP tools for segment='{user_segment}'.")
            except Exception as e:
                print(f"[Agent] Error loading dynamic tools: {e}")
            
            if user_segment == "superadmin":
                if contact_detected:
                    tools.extend([sync_contacts, list_synced_contacts, get_group_members, find_contact_by_name, get_recent_messages])
                if memory_detected:
                    tools.extend([save_ltm_memory, search_ltm_memory, extract_durable_memory, list_durable_memory, search_whatsapp_memory])
                if knowledge_detected:
                    tools.extend([ingest_knowledge, list_knowledge_namespaces, re_embed_null_memories])
                if kantor_detected:
                    tools.extend([get_meeting_agenda, get_disposisi_status])
                if keluarga_detected:
                    tools.extend([manage_family_reminders, get_family_location])
                if keyword_detected:
                    # PHASE 1: Hybrid SQL + RAG — search_regulation_sql diutamakan
                    tools.extend([search_regulation_sql, search_mcp_knowledge])
                    if legal_evaluate_doctrine_tool:
                        tools.append(legal_evaluate_doctrine_tool)
                    if legal_analyze_dependencies_tool:
                        tools.append(legal_analyze_dependencies_tool)
                if ghs_rules_detected:
                    tools.extend([
                        sync_ghs_document, get_ghs_dues, update_ghs_dues, get_ronda_schedule, update_ghs_ronda,
                        get_ghs_announcements, add_ghs_announcement, sync_supabase_to_ghs, search_ghs_rules
                    ])
                # PHASE 2: Document & Email tools untuk superadmin
                if document_detected:
                    tools.append(generate_docx_from_response)
                if email_detected:
                    tools.append(send_email_via_mcp)
            elif user_segment == "kantor":
                tools.extend([
                    find_contact_by_name, get_recent_messages,
                    get_meeting_agenda, get_disposisi_status
                ])
                # FASE 2: Pengguna kantor memiliki akses ke memori persisten lintas sesi
                if memory_detected:
                    tools.extend([search_ltm_memory, list_durable_memory, search_whatsapp_memory])
                if keyword_detected:
                    # PHASE 1: Kantor juga dapat Hybrid SQL
                    tools.extend([search_regulation_sql, search_mcp_knowledge])
                    if legal_evaluate_doctrine_tool:
                        tools.append(legal_evaluate_doctrine_tool)
                    if legal_analyze_dependencies_tool:
                        tools.append(legal_analyze_dependencies_tool)
                # PHASE 2: Document generation untuk kantor
                if document_detected:
                    tools.append(generate_docx_from_response)
                if email_detected:
                    tools.append(send_email_via_mcp)
            elif user_segment == "keluarga":
                tools.extend([
                    search_whatsapp_memory, get_group_members, find_contact_by_name, get_recent_messages,
                    manage_family_reminders, get_family_location
                ])
            elif user_segment == "ghs":
                is_ghs_admin = "rt" in (state.get('sender_name') or '').lower() or "628999999999" in state['user_id']
                tools.extend([
                    get_group_members, get_recent_messages,
                    get_ghs_dues, get_ronda_schedule, get_ghs_announcements,
                ])
                if is_ghs_admin:
                    tools.extend([
                        update_ghs_dues, update_ghs_ronda, add_ghs_announcement, sync_supabase_to_ghs
                    ])
                if ghs_rules_detected:
                    tools.append(search_ghs_rules)

            # Public Knowledge RAG Tool: tersedia untuk seluruh pengguna jika berkaitan dengan regulasi/evaluasi
            if keyword_detected and search_mcp_knowledge not in tools:
                tools.append(search_mcp_knowledge)

            # Agent Caching
            cache_key = f"{user_segment}_{hash((keyword_detected, ghs_rules_detected, memory_detected, knowledge_detected, kantor_detected, keluarga_detected, contact_detected))}"
            if cache_key in _agent_cache:
                agent = _agent_cache[cache_key]
            else:
                agent = create_react_agent(llm, tools=tools)
                _agent_cache[cache_key] = agent
            
            # Jika di dalam grup, gunakan sender_id untuk menentukan persona (agar Superadmin tetap dikenali)
            effective_user_id = state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id']
            persona = get_persona_for_user(effective_user_id, state['platform'], sender_name=state.get('sender_name'))
            persona = apply_ecc_persona(persona, state.get('ecc_persona'))
            
            group_context = ""
            if state.get('group_name'):
                group_id_str = state['user_id']
                group_context = f"\n<group_info>\nSaat ini kamu sedang merespons di dalam Grup WhatsApp bernama: '{state['group_name']}' (ID Grup: {group_id_str}).\nPesan ini dikirim oleh: {state.get('sender_name') or 'Seseorang'} (ID Pengirim: {state.get('sender_id')}).\n</group_info>\n"
            
            tool_instructions = ""
            last_user_msg = state['messages'][-1].content if state['messages'] else ""
            keyword_detected = detect_regulation_keywords(last_user_msg)
            if keyword_detected:
                print(f"[Agent] Regulation keyword detected in: '{last_user_msg[:80]}...' — adding tool instruction")
                tool_instructions += f"\n{build_regulation_injection()}"

            ghs_rules_detected = False
            if user_segment in ["ghs", "superadmin"]:
                ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
                if ghs_rules_detected:
                    print(f"[Agent] GHS rules keyword detected in: '{last_user_msg[:80]}...' — adding tool instruction")
                    tool_instructions += f"\n{build_ghs_rules_injection()}"

            # TASK-116 Epic 3 (116-K): Injeksi Konteks MemForge Native via recall_context_sync
            memforge_context = ""
            if _MEMFORGE_HOOKS_AVAILABLE and last_user_msg:
                try:
                    resolved_domain = "regulation" if keyword_detected else ("document" if document_detected else ("kantor" if kantor_detected else ("keluarga" if keluarga_detected else "general")))
                    memforge_context = recall_context_sync(
                        user_message=last_user_msg,
                        tool_domain=resolved_domain,
                        user_id=effective_user_id
                    )
                except Exception as _rce:
                    print(f"[MemForge] recall_context_sync non-fatal: {_rce}")

            mem_section = f"\n{memforge_context}" if memforge_context else ""
            sys_msg = SystemMessage(content=f"{persona}\n{group_context}\n{tool_instructions}{mem_section}")
            messages_for_agent = [sys_msg] + list(state['messages'])

            # SmartTokenManager Integration: Trim history to fit token budget
            budget = 6000
            current_tokens = sum(token_manager.count_tokens(m.content) for m in messages_for_agent)
            while current_tokens > budget and len(messages_for_agent) > 2:
                removed = messages_for_agent.pop(1)
                current_tokens -= token_manager.count_tokens(removed.content)
            

            # TASK-065: Set konteks observability untuk search_mcp_knowledge
            set_kb_query_context(
                user_id=state.get('user_id'),
                platform=state.get('platform'),
                raw_user_message=last_user_msg,
                keyword_detected=keyword_detected,
            )

            cb = TokenTrackerCallback(task_id=state.get('conversation_id', 'unknown'), agent_id=effective_user_id, model_name=getattr(llm, 'model_name', 'unknown'))
            # PATCH STABILITAS P1: recursion_limit membatasi iterasi tool-call
            # ReAct agent agar tidak looping tanpa batas (default 25 terlalu lama
            # untuk konteks chat; 12 cukup untuk search + jawab).
            result = agent.invoke({"messages": messages_for_agent}, config={"callbacks": [cb], "recursion_limit": 12})
            response = result["messages"][-1].content

            # TASK-065: Deteksi fallback — LLM tidak panggil tool meski keyword regulasi terdeteksi
            if keyword_detected and "<function=search_mcp_knowledge>" not in response:
                print(f"[KB Observability] FALLBACK detected: keyword match but no search_mcp_knowledge tool call")
                _log_kb_query(
                    query=last_user_msg,
                    namespace="",
                    tool_called=False,
                    result_count=0,
                    top_pasal="",
                    top_similarity=None,
                    response_time_ms=0,
                    fallback_reason="llm_did_not_call_search_mcp_knowledge"
                )
        except Exception as e:
            response = f"(Error pada model Agentic: {e})"
    else:
        response = "(Mode Offline)"
    
    return {"messages": [AIMessage(content=response)], "final_response": response}


# --- Edges (Routing Logic) ---
def is_greeting(text: str) -> bool:
    if not text: return False
    t = text.strip().lower()
    return t in ["halo", "hi", "hello", "p", "test", "tes", "ping", "oy", "oi", "halo!", "hi!"]

def route_intent(state: AgentState) -> str:
    msg = state['messages'][-1].content if state['messages'] else ""
    if is_greeting(msg):
        return "fast_greeting_agent"
    if state["intent"] == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"

def fast_greeting_node(state: AgentState) -> dict:
    msg = state['messages'][-1].content if state['messages'] else ""
    return {"messages": [AIMessage(content=f"Halo! Ada yang bisa saya bantu?")], "final_response": f"Halo! Ada yang bisa saya bantu?"}


# --- Briefing Generator (Standalone) ---
async def generate_briefing(context: str = None) -> str:
    # Menghasilkan konten briefing pagi yang memotivasi & menghibur berdasarkan karakteristik grup.
    # Dijalankan sebagai fungsi standalone (tidak melalui graph percakapan).
    print(f"[Briefing] Meminta konten briefing ke LLM (context={context})...")
    
    char_instruction = f"Karakteristik spesifik untuk grup ini: {context}\nPastikan kamu menyesuaikan topik, tone bahasa, dan jokes dengan karakteristik tersebut." if context else "Gunakan bahasa santai, hangat, dan memotivasi."
    
    prompt = (
        "Buatkan pesan briefing pagi yang seru, hangat, dan memotivasi untuk warga/anggota grup WhatsApp. "
        "Format pesan rapi dengan emoji, poin-poin, dan cetak tebal (bintang) khas WhatsApp.\n\n"
        f"{char_instruction}\n\n"
        "Struktur pesan WAJIB mengandung elemen berikut:\n"
        "1. Sapaan pagi yang ceria dan menyemangati.\n"
        "2. Satu lelucon/jokes ringan penyemangat pagi (sesuaikan dengan karakteristik grup di atas). Buat sesantai dan se-lucu mungkin agar tim tersenyum.\n"
        "3. Topik utama atau nasihat/pesan hari ini sesuai dengan karakteristik grup.\n"
        "4. Kalimat penutup yang memotivasi agar berenergi memulai hari.\n\n"
        "Hindari placeholder seperti [Nama] atau [Tanggal] atau variabel kurung siku lainnya. "
        "Panjang total pesan antara 120-250 kata agar nyaman dibaca di layar HP."
    )
    
    # Gunakan LLM dari get_llm(role="chat") yang sudah mendukung failover (Groq -> OpenRouter -> DeepSeek)
    llm = get_llm(role="chat", platform="whatsapp")
    if not llm:
        raise ValueError("LLM tidak tersedia untuk generate_briefing.")
    
    try:
        prompt = _truncate_prompt(prompt)
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        return res.content.strip()
    except Exception as e:
        print(f"[Briefing] Gagal generate konten: {e}")
        raise


# --- Build Graph ---
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("router", intent_router_node)
workflow.add_node("general_chat_agent", general_chat_node)
workflow.add_node("fast_greeting_agent", fast_greeting_node)
workflow.add_node("complex_task_agent", complex_task_node)


# =============================================================================
# PHASE 3 (Roadmap Modernisasi): CONTEXT MEMORY NODE
# Setelah setiap sesi complex_task selesai, simpan ringkasan ke LTM dengan
# format JSON padat sesuai protokol LTM (AGENTS.md §5).
# =============================================================================
def context_memory_node(state: AgentState) -> AgentState:
    """Menyimpan ringkasan interaksi kompleks ke Long-Term Memory (LTM).
    Hanya aktif untuk sesi yang menggunakan tool domain regulasi/dokumen/kontak.
    Tidak memblokir pipeline — error diabaikan (fire-and-forget).

    TASK-116 (116-K): Augmented dengan MemForge Native hooks untuk
    menyimpan memori ke namespace terisolasi per domain (background).
    """
    tool_domain = state.get("tool_domain", "general")
    final_response = state.get("final_response", "")
    user_id = state.get("user_id", "unknown")
    sender_name = state.get("sender_name", "")
    conversation_id = state.get("conversation_id", "")
    last_msg = state["messages"][-1].content if state.get("messages") else ""

    # Hanya simpan untuk domain yang substantif
    if tool_domain in ("general", "") or not final_response:
        return state

    try:
        import json as _json
        import datetime as _dt

        # Format quantized LTM per protokol AGENTS.md §5
        ltm_content = _json.dumps({
            "dense_content": f"[{tool_domain.upper()}] User {sender_name or user_id} bertanya: "
                             f"{last_msg[:200]}. Respons AI: {final_response[:300]}",
            "entities": [user_id, tool_domain, sender_name or ""],
            "facts": [
                f"Domain: {tool_domain}",
                f"Timestamp: {_dt.datetime.now().isoformat()}",
            ],
            "outcome": "success" if final_response and not final_response.startswith("❌") else "fail",
        }, ensure_ascii=False)

        # Simpan ke LTM via tool langsung (sync call, non-blocking try)
        save_ltm_memory.invoke({
            "key": f"{tool_domain}_{user_id}_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "dense_content": ltm_content[:1800],
            "entities": _json.dumps([user_id, tool_domain]),
            "facts": _json.dumps([f"domain:{tool_domain}"]),
            "outcome": "success",
        })
        print(f"[ContextMemory] LTM saved for user={user_id}, domain={tool_domain}")
    except Exception as e:
        print(f"[ContextMemory] Gagal simpan LTM (non-fatal): {e}")

    # TASK-116 (116-K): MemForge Native background remember
    # Menyimpan ke namespace terisolasi per domain via agent_remember tool.
    # Fire-and-forget — tidak blocking, tidak raise exception.
    if _MEMFORGE_HOOKS_AVAILABLE:
        try:
            remember_result_background(
                user_message=last_msg,
                final_response=final_response,
                tool_domain=tool_domain,
                user_id=user_id,
                sender_name=sender_name,
                conversation_id=conversation_id or "",
            )
        except Exception as _mfe:
            print(f"[MemForge] remember_result_background non-fatal: {_mfe}")

    return state



workflow.add_node("context_memory", context_memory_node)

# Add Edges
workflow.set_entry_point("router")
workflow.add_conditional_edges(
    "router",
    route_intent,
    {
        "complex_task_agent": "complex_task_agent",
        "general_chat_agent": "general_chat_agent",
        "fast_greeting_agent": "fast_greeting_agent"
    }
)
workflow.add_edge("general_chat_agent", END)
workflow.add_edge("fast_greeting_agent", END)
# PHASE 3: complex_task_agent → context_memory → END
workflow.add_edge("complex_task_agent", "context_memory")
workflow.add_edge("context_memory", END)

# Compile
os.makedirs("brain", exist_ok=True)
compiled_app = workflow.compile()

# --- Entry Point ---
async def run_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: str = None,
    sender_name: str = None,
    group_name: str = None,
    history: list = None,  # TASK-047: list of {role, content} dari Recent Conversation Memory
    conversation_id: str = None,  # TASK-050 / token observability
    persona: str = None,  # TASK-104 ECC Persona
) -> str:
    """Fungsi utama untuk memproses pesan melalui LangGraph.

        history (list, optional): Daftar turn percakapan sebelumnya untuk konteks LLM.
            Format: [{role: 'user'|'assistant'|'system', content: str}, ...]
            Diurutkan dari lama ke baru. Jika None/empty, LLM berjalan stateless.
    """
    # Bangun initial messages: history (urutan kronologis) + pesan baru di akhir
    initial_messages = []
    if history and isinstance(history, list):
        history = history[-10:]
        for turn in history:
            role = (turn or {}).get("role", "user")
            text_content = (turn or {}).get("content", "")
            if not text_content:
                continue
            if role == "assistant":
                initial_messages.append(AIMessage(content=text_content))
            elif role == "system":
                initial_messages.append(SystemMessage(content=text_content))
            else:
                initial_messages.append(HumanMessage(content=text_content))
    # Pesan user saat ini selalu di akhir
    initial_messages.append(HumanMessage(content=message))
    
    # Task 1: History Trimming via token limits to prevent unbounded history growth
    from langchain_core.messages import trim_messages
    try:
        # Pangkas history berdasarkan panjang string kasar (fallback)
        # Jika LLM tokenizer dapat digunakan, bisa diinject di param token_counter
        # Trimming 4000 karakter terakhir dari pesan
        trimmed_messages = trim_messages(
            initial_messages,
            max_tokens=4000, 
            strategy="last",
            token_counter=lambda msgsges: sum(token_manager.count_tokens(m.content or "") for m in msgsges)
        )
        if trimmed_messages:
            initial_messages = trimmed_messages
    except Exception as e:
        print(f"[History] Trimming warning: {e}")

    initial_state = {
        "messages": initial_messages,
        "user_id": user_id,
        "platform": platform,
        "sender_id": sender_id,
        "sender_name": sender_name,
        "group_name": group_name,
        "conversation_id": conversation_id,
        "ecc_persona": persona,
        "intent": "",
        "final_response": "",
        "tool_domain": "general",  # PHASE 3: context memory domain tracking
    }

    # Eksekusi graph (compiled once at module load)
    # PATCH STABILITAS P1: ainvoke (bukan invoke) — node sinkron dijalankan
    # LangGraph di thread pool, sehingga event loop FastAPI TIDAK terblokir
    # selama pipeline LLM berjalan. Ini perbaikan utama untuk respons yang
    # "macet total" saat ada request berat / user paralel.
    # Catatan: butuh langgraph versi modern (>=0.2). Cek: pip show langgraph
    result = await compiled_app.ainvoke(initial_state)
    return result["final_response"]

