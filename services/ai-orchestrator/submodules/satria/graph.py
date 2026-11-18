"""
StateGraph & ReAct Agent khusus Sub-Modul Satria Bot (Ditjen Bina Bangda Kemendagri).
"""

import datetime
import operator
from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, trim_messages
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import create_react_agent

from rbac import get_persona_for_user, USER_SEGMENTS
from shared.llm_provider import get_llm
from shared.text_utils import (
    _sanitize_message,
    _truncate_prompt,
    is_simple_greeting,
    is_greeting,
    token_manager,
)
from token_callback import TokenTrackerCallback
from mcp_tools import (
    get_backend_status,
    save_ltm_memory,
    set_kb_query_context,
    _log_kb_query,
)

try:
    from memory.hooks import remember_result_background, recall_context_sync
    _MEMFORGE_HOOKS_AVAILABLE = True
except ImportError:
    _MEMFORGE_HOOKS_AVAILABLE = False

    def remember_result_background(*args, **kwargs):
        pass

    def recall_context_sync(*args, **kwargs):
        return ""

from submodules.hasanah.prompts import build_ghs_rules_injection
from .prompts import (
    apply_ecc_persona,
    build_regulation_injection,
)
from .tools import get_satria_tools


class SatriaAgentState(TypedDict):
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
    tool_domain: str


_satria_agent_cache = {}


def satria_intent_router_node(state: SatriaAgentState) -> SatriaAgentState:
    print(f"[Satria/Router] Menganalisis pesan dari {_sanitize_message(state['user_id'])} ({state['platform']})")
    last_message = state["messages"][-1].content

    if is_simple_greeting(last_message):
        print("[Satria/Router] Pesan singkat/sapaan terdeteksi, skip LLM router")
        return {"intent": "GENERAL_CHAT"}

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
    llm = get_llm(role="router", platform=state["platform"])
    if llm:
        try:
            cb = TokenTrackerCallback(
                task_id=state.get("conversation_id", "unknown"),
                agent_id=state.get("sender_id") or state.get("user_id", "unknown"),
                model_name=getattr(llm, "model_name", "unknown"),
            )
            prompt = _truncate_prompt(prompt)
            res = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": [cb]})
            intent_response = res.content.strip().upper()
            if "COMPLEX" in intent_response:
                intent = "COMPLEX_TASK"
        except Exception as e:
            print(f"[Satria/Router] Gagal memanggil LLM: {e}, fallback ke GENERAL_CHAT")

    print(f"[Satria/Router] Terdeteksi intent: {intent}")
    return {"intent": intent}


def satria_general_chat_node(state: SatriaAgentState) -> SatriaAgentState:
    print("[Satria/Agent] Masuk ke jalur General Chat")
    llm = get_llm(role="chat", platform=state["platform"], ecc_persona=state.get("ecc_persona"))
    if llm:
        try:
            effective_user_id = (
                state.get("sender_id")
                if state.get("group_name") and state.get("sender_id")
                else state["user_id"]
            )
            persona = get_persona_for_user(
                effective_user_id, state["platform"], sender_name=state.get("sender_name")
            )
            persona = apply_ecc_persona(persona, state.get("ecc_persona"))

            memforge_context = ""
            if _MEMFORGE_HOOKS_AVAILABLE and state.get("messages"):
                try:
                    last_msg = state["messages"][-1].content
                    memforge_context = recall_context_sync(
                        user_message=last_msg,
                        tool_domain="general",
                        user_id=effective_user_id,
                    )
                except Exception:
                    pass

            mem_section = f"\n{memforge_context}" if memforge_context else ""
            sys_msg = SystemMessage(content=f"{persona}{mem_section}")
            cb = TokenTrackerCallback(
                task_id=state.get("conversation_id", "unknown"),
                agent_id=effective_user_id,
                model_name=getattr(llm, "model_name", "unknown"),
            )
            res = llm.invoke([sys_msg] + list(state["messages"]), config={"callbacks": [cb]})
            response = res.content
        except Exception as e:
            response = f"Maaf, saya sedang mengalami gangguan koneksi. (Error: {e})"
    else:
        response = f"Echo (Mode Offline): {state['messages'][-1].content}"

    return {"messages": [AIMessage(content=response)], "final_response": response}


def satria_complex_task_node(state: SatriaAgentState) -> SatriaAgentState:
    print("[Satria/Agent] Masuk ke jalur Tugas Kompleks (MAF Engine Delegation)")
    last_message = state["messages"][-1].content.lower()

    llm = get_llm(role="complex", platform=state["platform"], ecc_persona=state.get("ecc_persona"))
    resolved_domain = "general"

    if llm:
        try:
            pre_fetched_context = ""
            is_status_query = False
            is_time_query = False

            status_keywords = [
                "status", "backend", "model ai", "model apa", "system info",
                "service health", "laporan status", "cek server", "aktif",
                "berjalan", "service", "laporan sistem", "cek backend",
            ]
            if any(kw in last_message for kw in status_keywords):
                effective_user_id = (
                    state.get("sender_id")
                    if state.get("group_name") and state.get("sender_id")
                    else state["user_id"]
                )
                raw_seg = USER_SEGMENTS.get(effective_user_id) or USER_SEGMENTS.get(state["user_id"], "default")
                user_segment = raw_seg.get("segment", "default") if isinstance(raw_seg, dict) else raw_seg
                if user_segment == "superadmin":
                    print("[Satria/Agent] Pre-fetching backend status for superadmin...")
                    is_status_query = True
                    status_data = get_backend_status.invoke({})
                    pre_fetched_context += f"\n[REAL_TIME_BACKEND_STATUS]\n{status_data}\n[/REAL_TIME_BACKEND_STATUS]\n"
                else:
                    response = "Maaf, Anda tidak memiliki akses (role: superadmin) untuk melihat informasi status sistem backend."
                    return {"messages": [AIMessage(content=response)], "final_response": response}

            time_keywords = ["jam berapa", "hari apa", "tanggal berapa", "sekarang", "waktu", "date", "time"]
            if any(kw in last_message for kw in time_keywords):
                is_time_query = True
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                pre_fetched_context += f"\n[CURRENT_TIME]\n{now}\n[/CURRENT_TIME]\n"

            if is_status_query:
                persona = get_persona_for_user(
                    state.get("sender_id") if state.get("group_name") and state.get("sender_id") else state["user_id"],
                    state["platform"],
                    sender_name=state.get("sender_name"),
                )
                persona = apply_ecc_persona(persona, state.get("ecc_persona"))
                prompt = (
                    f"{persona}\n\n"
                    f"Pertanyaan pengguna: {state['messages'][-1].content}\n\n"
                    f"Berikut adalah data REAL-TIME dari sistem backend yang harus kamu sampaikan kepada pengguna. \n"
                    f"JANGAN mengarang data. Gunakan data di bawah ini untuk menjawab:\n\n"
                    f"{pre_fetched_context}\n\n"
                    f"Sampaikan data ini dalam format yang rapi dan mudah dibaca oleh pengguna. \n"
                    f"Jika ada komponen yang error atau tidak terhubung, sampaikan dengan jujur."
                )
                res = llm.invoke([HumanMessage(content=_truncate_prompt(prompt))])
                return {"messages": [AIMessage(content=res.content)], "final_response": res.content}

            if is_time_query:
                persona = get_persona_for_user(
                    state.get("sender_id") if state.get("group_name") and state.get("sender_id") else state["user_id"],
                    state["platform"],
                    sender_name=state.get("sender_name"),
                )
                persona = apply_ecc_persona(persona, state.get("ecc_persona"))
                prompt = (
                    f"{persona}\n\n"
                    f"Pertanyaan pengguna: {state['messages'][-1].content}\n\n"
                    f"Waktu saat ini: {pre_fetched_context}\n\n"
                    f"Jawab dengan informasi waktu yang akurat ini."
                )
                res = llm.invoke([HumanMessage(content=_truncate_prompt(prompt))])
                return {"messages": [AIMessage(content=res.content)], "final_response": res.content}

            last_user_msg = state["messages"][-1].content if state["messages"] else ""
            effective_user_id = (
                state.get("sender_id")
                if state.get("group_name") and state.get("sender_id")
                else state["user_id"]
            )
            raw_segment = USER_SEGMENTS.get(effective_user_id) or USER_SEGMENTS.get(state["user_id"], "default")
            user_segment = raw_segment.get("segment", "default") if isinstance(raw_segment, dict) else raw_segment

            tools, flags = get_satria_tools(user_segment=user_segment, last_user_msg=last_user_msg)
            keyword_detected = flags["keyword_detected"]
            ghs_rules_detected = flags["ghs_rules_detected"]
            document_detected = flags["document_detected"]
            kantor_detected = flags["kantor_detected"]
            keluarga_detected = flags["keluarga_detected"]

            cache_key = f"{user_segment}_{hash(tuple(sorted(flags.items())))}"
            if cache_key in _satria_agent_cache:
                agent = _satria_agent_cache[cache_key]
            else:
                agent = create_react_agent(llm, tools=tools)
                _satria_agent_cache[cache_key] = agent

            persona = get_persona_for_user(
                effective_user_id, state["platform"], sender_name=state.get("sender_name")
            )
            persona = apply_ecc_persona(persona, state.get("ecc_persona"))

            group_context = ""
            if state.get("group_name"):
                group_context = (
                    f"\n<group_info>\n"
                    f"Saat ini kamu sedang merespons di dalam Grup WhatsApp bernama: '{state['group_name']}' "
                    f"(ID Grup: {state['user_id']}).\n"
                    f"Pesan ini dikirim oleh: {state.get('sender_name') or 'Seseorang'} "
                    f"(ID Pengirim: {state.get('sender_id')}).\n"
                    f"</group_info>\n"
                )

            tool_instructions = ""
            if keyword_detected:
                print(f"[Satria/Agent] Regulation keyword detected in: '{last_user_msg[:80]}...' — adding tool instruction")
                tool_instructions += f"\n{build_regulation_injection()}"

            if user_segment == "superadmin" and ghs_rules_detected:
                tool_instructions += f"\n{build_ghs_rules_injection()}"

            resolved_domain = (
                "regulation"
                if keyword_detected
                else (
                    "document"
                    if document_detected
                    else ("kantor" if kantor_detected else ("keluarga" if keluarga_detected else "general"))
                )
            )

            memforge_context = ""
            if _MEMFORGE_HOOKS_AVAILABLE and last_user_msg:
                try:
                    memforge_context = recall_context_sync(
                        user_message=last_user_msg,
                        tool_domain=resolved_domain,
                        user_id=effective_user_id,
                    )
                except Exception as _rce:
                    print(f"[Satria/MemForge] recall_context_sync non-fatal: {_rce}")

            mem_section = f"\n{memforge_context}" if memforge_context else ""
            sys_msg = SystemMessage(content=f"{persona}\n{group_context}\n{tool_instructions}{mem_section}")
            messages_for_agent = [sys_msg] + list(state["messages"])

            budget = 6000
            current_tokens = sum(token_manager.count_tokens(m.content) for m in messages_for_agent)
            while current_tokens > budget and len(messages_for_agent) > 2:
                removed = messages_for_agent.pop(1)
                current_tokens -= token_manager.count_tokens(removed.content)

            set_kb_query_context(
                user_id=state.get("user_id"),
                platform=state.get("platform"),
                raw_user_message=last_user_msg,
                keyword_detected=keyword_detected,
            )

            cb = TokenTrackerCallback(
                task_id=state.get("conversation_id", "unknown"),
                agent_id=effective_user_id,
                model_name=getattr(llm, "model_name", "unknown"),
            )
            result = agent.invoke({"messages": messages_for_agent}, config={"callbacks": [cb], "recursion_limit": 12})
            response = result["messages"][-1].content

            if keyword_detected and "<function=search_mcp_knowledge>" not in response:
                _log_kb_query(
                    query=last_user_msg,
                    namespace="",
                    tool_called=False,
                    result_count=0,
                    top_pasal="",
                    top_similarity=None,
                    response_time_ms=0,
                    fallback_reason="llm_did_not_call_search_mcp_knowledge",
                )
        except Exception as e:
            response = f"(Error pada model Agentic: {e})"
    else:
        response = "(Mode Offline)"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": resolved_domain,
    }


def satria_fast_greeting_node(state: SatriaAgentState) -> dict:
    return {
        "messages": [AIMessage(content="Halo! Ada yang bisa saya bantu?")],
        "final_response": "Halo! Ada yang bisa saya bantu?",
    }


def satria_context_memory_node(state: SatriaAgentState) -> SatriaAgentState:
    tool_domain = state.get("tool_domain", "general")
    final_response = state.get("final_response", "")
    user_id = state.get("user_id", "unknown")
    sender_name = state.get("sender_name", "")
    conversation_id = state.get("conversation_id", "")
    last_msg = state["messages"][-1].content if state.get("messages") else ""

    if tool_domain in ("general", "") or not final_response:
        return state

    try:
        import json as _json
        import datetime as _dt

        ltm_content = _json.dumps(
            {
                "dense_content": f"[{tool_domain.upper()}] User {sender_name or user_id} bertanya: "
                f"{last_msg[:200]}. Respons AI: {final_response[:300]}",
                "entities": [user_id, tool_domain, sender_name or ""],
                "facts": [
                    f"Domain: {tool_domain}",
                    f"Timestamp: {_dt.datetime.now().isoformat()}",
                ],
                "outcome": "success" if final_response and not final_response.startswith("❌") else "fail",
            },
            ensure_ascii=False,
        )

        save_ltm_memory.invoke(
            {
                "key": f"{tool_domain}_{user_id}_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "dense_content": ltm_content[:1800],
                "entities": _json.dumps([user_id, tool_domain]),
                "facts": _json.dumps([f"domain:{tool_domain}"]),
                "outcome": "success",
            }
        )
    except Exception as e:
        print(f"[Satria/ContextMemory] Gagal simpan LTM (non-fatal): {e}")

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
            print(f"[Satria/MemForge] remember_result_background non-fatal: {_mfe}")

    return state


def _route_satria_intent(state: SatriaAgentState) -> str:
    msg = state["messages"][-1].content if state["messages"] else ""
    if is_greeting(msg):
        return "fast_greeting_agent"
    if state["intent"] == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"


async def generate_briefing(context: str = None) -> str:
    """Menghasilkan konten briefing pagi yang memotivasi & menghibur berdasarkan karakteristik grup."""
    print(f"[Briefing] Meminta konten briefing ke LLM (context={context})...")
    char_instruction = (
        f"Karakteristik spesifik untuk grup ini: {context}\nPastikan kamu menyesuaikan topik, tone bahasa, dan jokes dengan karakteristik tersebut."
        if context
        else "Gunakan bahasa santai, hangat, dan memotivasi."
    )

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

    llm = get_llm(role="chat", platform="whatsapp")
    if not llm:
        raise ValueError("LLM tidak tersedia untuk generate_briefing.")

    res = await llm.ainvoke([HumanMessage(content=_truncate_prompt(prompt))])
    return res.content.strip()


satria_workflow = StateGraph(SatriaAgentState)
satria_workflow.add_node("router", satria_intent_router_node)
satria_workflow.add_node("general_chat_agent", satria_general_chat_node)
satria_workflow.add_node("fast_greeting_agent", satria_fast_greeting_node)
satria_workflow.add_node("complex_task_agent", satria_complex_task_node)
satria_workflow.add_node("context_memory", satria_context_memory_node)

satria_workflow.set_entry_point("router")
satria_workflow.add_conditional_edges(
    "router",
    _route_satria_intent,
    {
        "complex_task_agent": "complex_task_agent",
        "general_chat_agent": "general_chat_agent",
        "fast_greeting_agent": "fast_greeting_agent",
    },
)
satria_workflow.add_edge("general_chat_agent", END)
satria_workflow.add_edge("fast_greeting_agent", END)
satria_workflow.add_edge("complex_task_agent", "context_memory")
satria_workflow.add_edge("context_memory", END)

compiled_satria_app = satria_workflow.compile()


async def run_satria_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: str = None,
    sender_name: str = None,
    group_name: str = None,
    history: list = None,
    conversation_id: str = None,
    persona: str = None,
) -> str:
    """Entry point khusus untuk memproses pesan melalui LangGraph Sub-Modul Satria Bot."""
    initial_messages = []
    if history and isinstance(history, list):
        for turn in history[-10:]:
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
    initial_messages.append(HumanMessage(content=message))

    try:
        trimmed = trim_messages(
            initial_messages,
            max_tokens=4000,
            strategy="last",
            token_counter=lambda msgs: sum(token_manager.count_tokens(m.content or "") for m in msgs),
        )
        if trimmed:
            initial_messages = trimmed
    except Exception as e:
        print(f"[Satria/History] Trimming warning: {e}")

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
        "tool_domain": "general",
    }

    result = await compiled_satria_app.ainvoke(initial_state)
    return result["final_response"]
