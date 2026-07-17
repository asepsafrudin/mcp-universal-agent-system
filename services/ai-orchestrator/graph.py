import os
import json
from typing import TypedDict, Annotated, Sequence
import operator

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
import datetime
import sqlite3
from rbac import get_persona_for_user, USER_SEGMENTS

# =============================================================================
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
    r"\b Perda \b", r"\b PP \b", r"\b Permen \b",
    r"\b Perda ", r"\b perda ", r"\b uu ", r"\b uu.", r"\buu\b",
    r"\bpuu\b", r"\bperundang[-\s]?undangan\b", r"\bregulation\b",
    r"\bperpres\b", r"\binpres\b", r"\braperda\b", r"\bRaperda\b",
    r"\bRUU\b", r"\bRUU ", r"\bKeppres\b", r"\bInpres\b",
    r"\bPergub\b", r"\bPerbup\b", r"\bPerwali\b",
]
_REGULATION_PATTERN = _re_module.compile("|".join(REGULATION_KEYWORDS), _re_module.IGNORECASE)


def detect_regulation_keywords(text):
    if not text or not isinstance(text, str):
        return False
    return bool(_REGULATION_PATTERN.search(text))


def build_regulation_injection():
    return (
        "[SYSTEM OVERRIDE — RECENCY INJECTION] Pertanyaan user terdeteksi "
        "mengandung kata kunci regulasi/UU/Perda/Pasal/dll. "
        "WAJIB panggil tool `search_mcp_knowledge` dengan namespace yang sesuai "
        "SEBELUM menjawab. JANGAN menjawab dari training knowledge saja — "
        "tool sudah terisi dengan dokumen PUU Kemdagri (knowledge_documents) "
        "yang lebih otoritatif. Setelah dapat hasil dari tool, synthesize jawaban "
        "dan WAJIB sertakan sitasi (Judul, Pasal, Tahun) yang dikembalikan tool."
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
    return (
        "[SYSTEM OVERRIDE — GHS RULES INJECTION] Pertanyaan Anda terdeteksi "
        "berkaitan dengan tata tertib/aturan/denda/ronda/AD-ART perumahan GHS. "
        "WAJIB panggil tool `search_ghs_rules` untuk mencari pasal aturan yang relevan "
        "SEBELUM menjawab. JANGAN menjawab hanya menggunakan pengetahuan umum Anda. "
        "Setelah mendapat hasil dari tool, jelaskan aturan tersebut secara ramah dan sertakan sitasi pasal/bab terkait."
    )


from mcp_tools import (
    search_mcp_knowledge,
    sync_google_contacts,
    list_synced_contacts,
    save_ltm_memory,
    search_ltm_memory,
    search_whatsapp_memory,
    get_group_members,
    sync_whatsapp_contacts,
    find_contact_by_name,
    search_web,
    summarize_url,
    get_recent_messages,
    set_reminder,
    sync_all_contacts,
    sync_contacts,
    sync_contacts_two_way,
    get_backend_status,
    extract_durable_memory,   # TASK-055 Fase 2
    list_durable_memory,      # TASK-055 Fase 2
    set_kb_query_context,     # TASK-065
    _log_kb_query,            # TASK-065
    ingest_knowledge,         # TASK-067
    list_knowledge_namespaces,  # TASK-067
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
)
from mcp_bridge import get_dynamic_mcp_tools

# --- Tools ---
@tool
def get_current_time() -> str:
***REMOVED***Mendapatkan informasi jam, tanggal, dan waktu saat ini secara real-time."""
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

# --- LLM Initialization (Dynamic per Role & Platform) ---
def get_llm(role: str, platform: str):
***REMOVED***Mendapatkan LLM berdasarkan peran node dan platform (untuk API Key khusus)."""
    # Gunakan Groq Fallback dengan model kompatibel
    api_key = os.getenv("GROQ_API_KEY")
    if platform == "telegram" and os.getenv("GROQ_API_KEY_BOT_TELEGRAM"):
        api_key = os.getenv("GROQ_API_KEY_BOT_TELEGRAM")
    elif platform == "whatsapp" and os.getenv("GROQ_API_KEY_BOT_WHATSAPP"):
        api_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP")
        
    if not api_key:
        return None

    # Tentukan Model berdasarkan Role
    if role == "router":
        return ChatGroq(api_key=api_key, model="openai/gpt-oss-20b", temperature=0)
    elif role == "complex":
        return ChatGroq(api_key=api_key, model="openai/gpt-oss-120b", temperature=0)
    else: # "chat"
        return ChatGroq(api_key=api_key, model="llama-3.3-70b-versatile", temperature=0.7)

# --- Nodes ---
def intent_router_node(state: AgentState) -> AgentState:
***REMOVED***
    Analyzes the user's message and decides which specialty agent should handle it.
    Currently supports: GENERAL_CHAT and COMPLEX_TASK.
***REMOVED***
    print(f"[Router] Menganalisis pesan dari {state['user_id']} ({state['platform']})")
    last_message = state['messages'][-1].content
    
    # Very basic heuristic/LLM router
    prompt = f"""
You are an intent router for a unified AI bot.
Your job is to read the User message and classify it into EXACTLY ONE of these two intents:

1. COMPLEX_TASK
Select this if the user:
- Asks for the current time, date, day, or year (e.g., "jam berapa", "hari apa", "tanggal berapa", "sekarang").
- Asks to search the web or get real-time information.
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
***REMOVED***
            res = llm.invoke([HumanMessage(content=prompt)])
            intent_response = res.content.strip().upper()
            if "COMPLEX" in intent_response:
                intent = "COMPLEX_TASK"
        except Exception as e:
            print(f"[Router] Gagal memanggil LLM: {e}, fallback ke GENERAL_CHAT")
            
    print(f"[Router] Terdeteksi intent: {intent}")
    return {"intent": intent}


def general_chat_node(state: AgentState) -> AgentState:
***REMOVED***Handles general conversational queries quickly."""
    print("[Agent] Masuk ke jalur General Chat")
    
    llm = get_llm(role="chat", platform=state['platform'])
    if llm:
***REMOVED***
            # Dynamic persona from RBAC
            # Jika di dalam grup, gunakan sender_id untuk menentukan persona
            effective_user_id = state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id']
            persona = get_persona_for_user(effective_user_id, state['platform'], sender_name=state.get('sender_name'))
                
            sys_msg = SystemMessage(content=persona)
            res = llm.invoke([sys_msg] + state['messages'])
            response = res.content
        except Exception as e:
            response = f"Maaf, saya sedang mengalami gangguan koneksi. (Error: {e})"
    else:
        response = f"Echo (Mode Offline): {state['messages'][-1].content}"
        
    return {"messages": [AIMessage(content=response)], "final_response": response}


def complex_task_node(state: AgentState) -> AgentState:
***REMOVED***Delegates complex tasks to LangGraph ReAct Agent with real-time tool data injection."""
    print("[Agent] Masuk ke jalur Tugas Kompleks (OpenHands Delegation)")
    last_message = state['messages'][-1].content.lower()
    
    llm = get_llm(role="complex", platform=state['platform'])
    
    if llm:
***REMOVED***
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
                    print(f"[Agent] Rejecting status query from unauthorized user: {effective_user_id} (segment: {user_segment})")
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
                prompt = f"""{persona}

Pertanyaan pengguna: {state['messages'][-1].content}

Berikut adalah data REAL-TIME dari sistem backend yang harus kamu sampaikan kepada pengguna. 
JANGAN mengarang data. Gunakan data di bawah ini untuk menjawab:

{pre_fetched_context}

Sampaikan data ini dalam format yang rapi dan mudah dibaca oleh pengguna. 
Jika ada komponen yang error atau tidak terhubung, sampaikan dengan jujur.
"""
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
                prompt = f"""{persona}

Pertanyaan pengguna: {state['messages'][-1].content}

Waktu saat ini: {pre_fetched_context}

Jawab dengan informasi waktu yang akurat ini.
"""
                res = llm.invoke([HumanMessage(content=prompt)])
                response = res.content
                return {"messages": [AIMessage(content=response)], "final_response": response}
            
            # --- ROLE-BASED TOOLS GATING ---
            user_segment = USER_SEGMENTS.get(state['user_id'], "default")
            
            # Base/Public tools (accessible by everyone)
            tools = [get_current_time, search_web, summarize_url, set_reminder]
            
            # Tambahkan tools dinamis dari mcp-unified
    ***REMOVED***
                dynamic_tools = get_dynamic_mcp_tools()
                tools.extend(dynamic_tools)
                print(f"[Agent] Loaded {len(dynamic_tools)} dynamic MCP tools.")
            except Exception as e:
                print(f"[Agent] Error loading dynamic tools: {e}")
            
            if user_segment == "superadmin":
                tools.extend([
                    sync_google_contacts, list_synced_contacts,
                    save_ltm_memory, search_ltm_memory,
                    sync_whatsapp_contacts, sync_all_contacts, sync_contacts, sync_contacts_two_way,
                    extract_durable_memory, list_durable_memory,
                    ingest_knowledge, list_knowledge_namespaces,
                    get_backend_status,
                    search_mcp_knowledge, search_whatsapp_memory, get_group_members, find_contact_by_name, get_recent_messages,
                    # GHS Tools
                    sync_ghs_document, get_ghs_dues, update_ghs_dues, get_ronda_schedule, update_ghs_ronda, get_ghs_announcements, add_ghs_announcement, sync_supabase_to_ghs,
                    search_ghs_rules,
                    # Kantor Tools
                    get_meeting_agenda, get_disposisi_status,
                    # Keluarga Tools
                    manage_family_reminders, get_family_location
                ])
            elif user_segment == "kantor":
                tools.extend([
                    search_mcp_knowledge, find_contact_by_name, get_recent_messages,
                    get_meeting_agenda, get_disposisi_status
                ])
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
                    search_ghs_rules
                ])
                if is_ghs_admin:
                    tools.extend([
                        update_ghs_dues, update_ghs_ronda, add_ghs_announcement, sync_supabase_to_ghs
                    ])
                 
            agent = create_react_agent(llm, tools=tools)
            
            # Jika di dalam grup, gunakan sender_id untuk menentukan persona (agar Superadmin tetap dikenali)
            effective_user_id = state.get('sender_id') if state.get('group_name') and state.get('sender_id') else state['user_id']
            persona = get_persona_for_user(effective_user_id, state['platform'], sender_name=state.get('sender_name'))
            
            group_context = ""
            if state.get('group_name'):
                group_id_str = state['user_id']
                group_context = f"\n<group_info>\nSaat ini kamu sedang merespons di dalam Grup WhatsApp bernama: '{state['group_name']}' (ID Grup: {group_id_str}).\nPesan ini dikirim oleh: {state.get('sender_name') or 'Seseorang'} (ID Pengirim: {state.get('sender_id')}).\n</group_info>\n"
            
            tool_instructions = ""
            sys_msg = SystemMessage(content=f"{persona}\n{group_context}\n{tool_instructions}")

            # ============ TASK-064: Recency injection untuk regulasi ============
            messages_for_agent = [sys_msg] + list(state['messages'])
            last_user_msg = state['messages'][-1].content if state['messages'] else ""
            keyword_detected = detect_regulation_keywords(last_user_msg)
            if keyword_detected:
                print(f"[Agent] Regulation keyword detected in: '{last_user_msg[:80]}...' — injecting recency instruction")
                messages_for_agent.append(HumanMessage(content=build_regulation_injection()))
            
            # ============ GHS Rules Injection ============
            ghs_rules_detected = False
            if user_segment in ["ghs", "superadmin"]:
                ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
                if ghs_rules_detected:
                    print(f"[Agent] GHS rules keyword detected in: '{last_user_msg[:80]}...' — injecting GHS recency instruction")
                    messages_for_agent.append(HumanMessage(content=build_ghs_rules_injection()))
            # =============================================
            # =====================================================================

            # TASK-065: Set konteks observability untuk search_mcp_knowledge
            set_kb_query_context(
                user_id=state.get('user_id'),
                platform=state.get('platform'),
                raw_user_message=last_user_msg,
                keyword_detected=keyword_detected,
            )

            result = agent.invoke({"messages": messages_for_agent})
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
def route_intent(state: AgentState) -> str:
    if state["intent"] == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"


# --- Briefing Generator (Standalone) ---
async def generate_briefing(context: str = None) -> str:
***REMOVED***
    Menghasilkan konten briefing pagi yang memotivasi & menghibur berdasarkan karakteristik grup.
    Dijalankan sebagai fungsi standalone (tidak melalui graph percakapan).
***REMOVED***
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
    
    # Gunakan API key Groq untuk briefing
    api_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("LLM tidak tersedia. Pastikan GROQ_API_KEY_BOT_WHATSAPP atau GROQ_API_KEY di .env.")
    
    llm = ChatGroq(api_key=api_key, model="llama-3.3-70b-versatile", temperature=0.7)
    
    try:
        res = llm.invoke([HumanMessage(content=prompt)])
        return res.content.strip()
    except Exception as e:
        print(f"[Briefing] Gagal generate konten: {e}")
        raise


# --- Build Graph ---
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("router", intent_router_node)
workflow.add_node("general_chat_agent", general_chat_node)
workflow.add_node("complex_task_agent", complex_task_node)

# Add Edges
workflow.set_entry_point("router")
workflow.add_conditional_edges(
    "router",
    route_intent,
    {
        "complex_task_agent": "complex_task_agent",
        "general_chat_agent": "general_chat_agent"
    }
)
workflow.add_edge("general_chat_agent", END)
workflow.add_edge("complex_task_agent", END)

# Compile
os.makedirs("brain", exist_ok=True)

# --- Entry Point ---
async def run_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: str = None,
    sender_name: str = None,
    group_name: str = None,
    history: list = None,  # TASK-047: list of {role, content} dari Recent Conversation Memory
) -> str:
***REMOVED***Fungsi utama untuk memproses pesan melalui LangGraph.

***REMOVED***
        history (list, optional): Daftar turn percakapan sebelumnya untuk konteks LLM.
            Format: [{role: 'user'|'assistant'|'system', content: str}, ...]
            Diurutkan dari lama ke baru. Jika None/empty, LLM berjalan stateless.
***REMOVED***
    # Bangun initial messages: history (urutan kronologis) + pesan baru di akhir
    initial_messages = []
    if history and isinstance(history, list):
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

    initial_state = {
        "messages": initial_messages,
        "user_id": user_id,
        "platform": platform,
        "sender_id": sender_id,
        "sender_name": sender_name,
        "group_name": group_name,
        "intent": "",
        "final_response": ""
    }

    # Gunakan in-memory SQLite untuk memory checkpointing
    db_path = "/home/aseps/MCP/services/ai-orchestrator/memory.sqlite"

    import uuid
    # Gunakan UUID unik agar SqliteSaver tidak me-load ulang riwayat lama
    # (karena history sudah dikelola dan di-passing oleh backend Node.js)
    unique_thread_id = f"{user_id}_{uuid.uuid4().hex}"
    config = {"configurable": {"thread_id": unique_thread_id}}

    with sqlite3.connect(db_path, check_same_thread=False) as conn:
        memory = SqliteSaver(conn)
        app = workflow.compile(checkpointer=memory)

        # Eksekusi graph
        result = app.invoke(initial_state, config=config)
        return result["final_response"]
