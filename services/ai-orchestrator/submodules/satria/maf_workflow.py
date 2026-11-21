"""
MAF Workflow & ReAct Agent khusus Sub-Modul Satria Bot (Ditjen Bina Bangda Kemendagri).
Menggantikan StateGraph LangGraph dengan orkestrasi Microsoft Agent Framework (MAF v1.19.0)
beserta 5 Pilar Agent Harness:
- PromptInjectionScrubberMiddleware (Invariant #2)
- ToolApprovalMiddleware + OrchestratorFunctionSafetyMiddleware (Invariant #1 & #4)
- MAFTokenTrackerMiddleware & ToolExecutionTrackerMiddleware (Audit RAG _log_kb_query)
- MemForgeContextAdapter (Isolasi namespace puu:*, Invariant #7)
"""

from __future__ import annotations

import datetime
import json as _json
from typing import Any, Dict, Optional, Sequence, TypedDict

from mcp_tools import (
    _log_kb_query,
    check_cron_jobs,
    get_backend_status,
    save_ltm_memory,
    set_kb_query_context,
)
from rbac import (
    USER_SEGMENTS,
    build_role_guidance_menu,
    get_persona_for_user,
    get_unified_profile,
)
from shared.llm_provider import get_llm
from shared.maf_harness import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    MemForgeContextAdapter,
    SystemMessage,
    build_initial_messages,
    scrub_prompt_injection,
    trim_messages_by_budget,
)
from shared.text_utils import (
    _sanitize_message,
    _truncate_prompt,
    is_greeting,
    is_simple_greeting,
    token_manager,
)
from shared.tool_adapter import invoke_llm_async, run_coro_sync, run_maf_agent_with_failover
from submodules.hasanah.prompts import build_ghs_rules_injection
from token_callback import TokenTrackerCallback

from .prompts import apply_ecc_persona, build_regulation_injection
from .specialist_runner import set_specialist_caller_context
from .tools import get_satria_tools


class SatriaAgentState(TypedDict):
    messages: Sequence[BaseMessage]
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


def _resolve_effective_user_id(state: Dict[str, Any]) -> str:
    return (
        state.get("sender_id")
        if state.get("group_name") and state.get("sender_id")
        else state["user_id"]
    )


def _build_safe_token_cb(state: Dict[str, Any], agent_id: str, llm: Any) -> TokenTrackerCallback:
    return TokenTrackerCallback(
        task_id=state.get("conversation_id") or "unknown",
        agent_id=agent_id,
        model_name=getattr(llm, "model_name", "unknown"),
    )


_GUIDANCE_COMMANDS = frozenset({"!menu", "!bantuan", "!panduan", "!help"})


def _is_guidance_command(text: str) -> bool:
    """Deteksi perintah bantuan cepat (!menu / !bantuan / !panduan / !help)."""
    cleaned = (text or "").strip().lower()
    for prefix in ("!ai ", "!satria "):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    return cleaned in _GUIDANCE_COMMANDS


async def satria_intent_router_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print(f"[Satria/Router] Menganalisis pesan dari {_sanitize_message(state['user_id'])} ({state['platform']})")
    last_message = state["messages"][-1].content if state.get("messages") else ""

    if is_simple_greeting(last_message) or _is_guidance_command(last_message):
        print("[Satria/Router] Pesan singkat/sapaan/menu terdeteksi, skip LLM router")
        return {"intent": "GENERAL_CHAT"}

    lowered_msg = (last_message or "").lower()
    if any(
        kw in lowered_msg
        for kw in (
            "specialist agent",
            "list_specialist_agents",
            "run_specialist_agent",
            "legal_drafting",
            "legal_counsel",
            "nd_laporan",
            "jalankan agent",
        )
    ):
        print("[Satria/Router] Permintaan specialist agent terdeteksi -> COMPLEX_TASK")
        return {"intent": "COMPLEX_TASK"}

    prompt = f"""
You are an intent router for a unified AI bot.
Your job is to read the User message and classify it into EXACTLY ONE of these two intents:

1. COMPLEX_TASK
Select this if the user:
- Asks for the current time, date, day, or year (e.g., "jam berapa", "hari apa", "tanggal berapa", "sekarang").
- Asks to search the web, social media, YouTube, Twitter/X, or get real-time information.
- Asks to search for documents, rules, legislation (PUU), archives, policies, or SOPs (e.g., "carikan aturan", "apa undang-undangnya", "cek arsip").
- Asks about incoming letters, correspondence, PUU or ULA mail, meeting agenda, or disposition status (e.g., "surat masuk", "surat ke puu", "surat ula", "agenda rapat", "cek disposisi").
- Asks to sync, update, or list contacts (e.g., "sync kontak", "update google contacts", "tampilkan data kontak", "lihat kontak").
- Asks to find a contact, check group members, check recent group messages, or search WhatsApp memory (e.g., "siapa nama kontak ini", "apa riwayat pesan tadi", "siapa saja anggota grup").
- Asks to modify files, write long code, read external systems, or do step-by-step actions.
- Asks to list or run specialist server agents (e.g., "jalankan agent", "specialist agent", "legal_drafting", "legal_counsel", "nd_laporan", "memory").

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
            cb = _build_safe_token_cb(state, state.get("sender_id") or state.get("user_id", "unknown"), llm)
            scrubbed_prompt, _ = scrub_prompt_injection(_truncate_prompt(prompt))
            raw_intent = await invoke_llm_async(llm, [HumanMessage(content=scrubbed_prompt)], cb=cb)
            if "COMPLEX" in raw_intent.strip().upper():
                intent = "COMPLEX_TASK"
        except Exception as exc:
            print(f"[Satria/Router] Gagal memanggil LLM: {exc}, fallback ke GENERAL_CHAT")

    print(f"[Satria/Router] Terdeteksi intent: {intent}")
    return {"intent": intent}


def satria_intent_router_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(satria_intent_router_node_async(state))


async def satria_general_chat_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print("[Satria/Agent] Masuk ke jalur General Chat (MAF)")
    effective_user_id = _resolve_effective_user_id(state)
    last_msg = state["messages"][-1].content if state.get("messages") else ""
    if _is_guidance_command(last_msg):
        menu_text = build_role_guidance_menu(effective_user_id)
        return {"messages": [AIMessage(content=menu_text)], "final_response": menu_text}

    llm = get_llm(role="chat", platform=state["platform"], ecc_persona=state.get("ecc_persona"))
    if llm:
        try:
            persona = get_persona_for_user(
                effective_user_id, state["platform"], sender_name=state.get("sender_name")
            )
            persona = apply_ecc_persona(persona, state.get("ecc_persona"))

            memforge_context = ""
            if state.get("messages"):
                last_msg = state["messages"][-1].content
                memforge_context = MemForgeContextAdapter.recall(
                    user_message=last_msg,
                    tool_domain="general",
                    user_id=effective_user_id,
                )

            mem_section = f"\n{memforge_context}" if memforge_context else ""
            sys_msg = SystemMessage(content=f"{persona}{mem_section}")

            sanitized_msgs = []
            for m in state["messages"]:
                if getattr(m, "role", "user") == "user":
                    clean_c, _ = scrub_prompt_injection(getattr(m, "content", ""))
                    sanitized_msgs.append(HumanMessage(content=clean_c))
                else:
                    sanitized_msgs.append(m)

            cb = _build_safe_token_cb(state, effective_user_id, llm)
            response = await invoke_llm_async(llm, [sys_msg] + sanitized_msgs, cb=cb)
        except Exception as exc:
            response = f"Maaf, saya sedang mengalami gangguan koneksi. (Error: {exc})"
    else:
        response = f"Echo (Mode Offline): {state['messages'][-1].content}"

    return {"messages": [AIMessage(content=response)], "final_response": response}


def satria_general_chat_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(satria_general_chat_node_async(state))


async def satria_complex_task_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print("[Satria/Agent] Masuk ke jalur Tugas Kompleks (MAF Harness Engine)")
    last_user_msg = state["messages"][-1].content if state.get("messages") else ""
    last_message = last_user_msg.lower()

    llm = get_llm(role="complex", platform=state["platform"], ecc_persona=state.get("ecc_persona"))
    resolved_domain = "general"

    if not llm:
        return {
            "messages": [AIMessage(content="(Mode Offline)")],
            "final_response": "(Mode Offline)",
            "tool_domain": resolved_domain,
        }

    try:
        effective_user_id = _resolve_effective_user_id(state)
        raw_seg = USER_SEGMENTS.get(effective_user_id) or USER_SEGMENTS.get(state["user_id"], "default")
        user_segment = raw_seg.get("segment", "default") if isinstance(raw_seg, dict) else raw_seg

        pre_fetched_context = ""
        is_status_query = False
        is_time_query = False

        cron_keywords = ["cron", "crontab", "tugas berkala", "jadwal cron"]
        is_cron_query = any(kw in last_message for kw in cron_keywords)

        status_keywords = [
            "status", "backend", "model ai", "model apa", "system info",
            "service health", "laporan status", "cek server", "aktif",
            "berjalan", "service", "laporan sistem", "cek backend",
        ]
        if is_cron_query or any(kw in last_message for kw in status_keywords):
            is_admin = user_segment in ["superadmin", "kantor"]
            if not is_admin:
                try:
                    profile = get_unified_profile(effective_user_id)
                    is_admin = profile.has_capability("admin_system") or getattr(profile, "functional_role", "") in ["SUPERADMIN", "STAF_UNIT", "PIMPINAN_UNIT"]
                except Exception:
                    is_admin = False
            if is_admin:
                if is_cron_query:
                    print("[Satria/Agent] Pre-fetching cron jobs status...")
                    is_status_query = True
                    cron_data = check_cron_jobs.invoke({}) if hasattr(check_cron_jobs, "invoke") else check_cron_jobs()
                    pre_fetched_context += f"\n[REAL_TIME_CRON_JOBS]\n{cron_data}\n[/REAL_TIME_CRON_JOBS]\n"
                if any(kw in last_message for kw in status_keywords) and not is_cron_query:
                    print("[Satria/Agent] Pre-fetching backend status...")
                    is_status_query = True
                    status_data = get_backend_status.invoke({}) if hasattr(get_backend_status, "invoke") else get_backend_status()
                    pre_fetched_context += f"\n[REAL_TIME_BACKEND_STATUS]\n{status_data}\n[/REAL_TIME_BACKEND_STATUS]\n"
            else:
                response = "Maaf, Anda tidak memiliki akses untuk melihat informasi status sistem atau jadwal berkala backend."
                return {"messages": [AIMessage(content=response)], "final_response": response}

        time_keywords = ["jam berapa", "hari apa", "tanggal berapa", "sekarang", "waktu", "date", "time"]
        if any(kw in last_message for kw in time_keywords):
            is_time_query = True
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            pre_fetched_context += f"\n[CURRENT_TIME]\n{now}\n[/CURRENT_TIME]\n"

        persona = get_persona_for_user(
            effective_user_id, state["platform"], sender_name=state.get("sender_name")
        )
        persona = apply_ecc_persona(persona, state.get("ecc_persona"))
        cb = _build_safe_token_cb(state, effective_user_id, llm)

        if is_status_query:
            prompt = (
                f"{persona}\n\n"
                f"Pertanyaan pengguna: {last_user_msg}\n\n"
                "Berikut adalah data REAL-TIME dari sistem backend yang harus kamu sampaikan kepada pengguna. \n"
                "JANGAN mengarang data. Gunakan data di bawah ini untuk menjawab:\n\n"
                f"{pre_fetched_context}\n\n"
                "Sampaikan data ini dalam format yang rapi dan mudah dibaca oleh pengguna. \n"
                "Jika ada komponen yang error atau tidak terhubung, sampaikan dengan jujur."
            )
            reply = await invoke_llm_async(llm, [HumanMessage(content=_truncate_prompt(prompt))], cb=cb)
            return {"messages": [AIMessage(content=reply)], "final_response": reply}

        if is_time_query:
            prompt = (
                f"{persona}\n\n"
                f"Pertanyaan pengguna: {last_user_msg}\n\n"
                f"Waktu saat ini: {pre_fetched_context}\n\n"
                "Jawab dengan informasi waktu yang akurat ini."
            )
            reply = await invoke_llm_async(llm, [HumanMessage(content=_truncate_prompt(prompt))], cb=cb)
            return {"messages": [AIMessage(content=reply)], "final_response": reply}

        tools, flags = get_satria_tools(
            user_segment=user_segment,
            last_user_msg=last_user_msg,
            effective_user_id=effective_user_id,
        )
        keyword_detected = flags["keyword_detected"]
        ghs_rules_detected = flags["ghs_rules_detected"]
        document_detected = flags["document_detected"]
        kantor_detected = flags["kantor_detected"]
        keluarga_detected = flags["keluarga_detected"]

        group_context = ""
        if state.get("group_name"):
            group_context = (
                f"\n<group_info>\n"
                f"Saat ini kamu sedang merespons di dalam Grup WhatsApp bernama: '{state['group_name']}' "
                f"(ID Grup: {state['user_id']}).\n"
                f"Pesan ini dikirim oleh: {state.get('sender_name') or 'Seseorang'} "
                f"(ID Pengirim: {state.get('sender_id')}).\n"
                "</group_info>\n"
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
        if last_user_msg:
            memforge_context = MemForgeContextAdapter.recall(
                user_message=last_user_msg,
                tool_domain=resolved_domain,
                user_id=effective_user_id,
            )

        mem_section = f"\n{memforge_context}" if memforge_context else ""
        sys_prompt = f"{persona}\n{group_context}\n{tool_instructions}{mem_section}"

        sys_tokens = token_manager.count_tokens(sys_prompt)
        history_budget = max(1000, 6000 - sys_tokens)
        trimmed_history = trim_messages_by_budget(
            list(state["messages"]),
            max_tokens=history_budget,
            token_mgr=token_manager,
        )

        set_kb_query_context(
            user_id=state.get("user_id"),
            platform=state.get("platform"),
            raw_user_message=last_user_msg,
            keyword_detected=keyword_detected,
        )
        set_specialist_caller_context(
            user_segment=user_segment,
            effective_user_id=effective_user_id,
            task_id=state.get("conversation_id") or "unknown",
        )

        response, executed_tools = await run_maf_agent_with_failover(
            llm=llm,
            agent_name="SatriaBotAgent",
            instructions=sys_prompt,
            messages_history=trimmed_history,
            tools=tools,
            max_iterations=12,
            task_id=state.get("conversation_id") or "unknown",
            agent_id=effective_user_id,
        )

        if (
            keyword_detected
            and "search_mcp_knowledge" not in executed_tools
            and "<function=search_mcp_knowledge>" not in response
        ):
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
    except Exception as exc:
        response = f"(Error pada model Agentic: {exc})"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": resolved_domain,
    }


def satria_complex_task_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(satria_complex_task_node_async(state))


def satria_fast_greeting_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "messages": [AIMessage(content="Halo! Ada yang bisa saya bantu?")],
        "final_response": "Halo! Ada yang bisa saya bantu?",
    }


def satria_context_memory_node(state: Dict[str, Any]) -> Dict[str, Any]:
    tool_domain = state.get("tool_domain", "general")
    final_response = state.get("final_response", "")
    user_id = state.get("user_id", "unknown")
    sender_name = state.get("sender_name", "")
    conversation_id = state.get("conversation_id", "")
    last_msg = state["messages"][-1].content if state.get("messages") else ""

    if tool_domain in ("general", "") or not final_response:
        return state

    try:
        ltm_content = _json.dumps(
            {
                "dense_content": f"[{tool_domain.upper()}] User {sender_name or user_id} bertanya: "
                f"{last_msg[:200]}. Respons AI: {final_response[:300]}",
                "entities": [user_id, tool_domain, sender_name or ""],
                "facts": [
                    f"Domain: {tool_domain}",
                    f"Timestamp: {datetime.datetime.now().isoformat()}",
                ],
                "outcome": "success" if final_response and not final_response.startswith("❌") else "fail",
            },
            ensure_ascii=False,
        )

        save_ltm_memory.invoke(
            {
                "key": f"{tool_domain}_{user_id}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "dense_content": ltm_content[:1800],
                "entities": _json.dumps([user_id, tool_domain]),
                "facts": _json.dumps([f"domain:{tool_domain}"]),
                "outcome": "success",
            }
        )
    except Exception as exc:
        print(f"[Satria/ContextMemory] Gagal simpan LTM (non-fatal): {exc}")

    MemForgeContextAdapter.remember(
        user_message=last_msg,
        final_response=final_response,
        tool_domain=tool_domain,
        user_id=user_id,
        sender_name=sender_name,
        conversation_id=conversation_id or "",
    )
    return state


def _route_satria_intent(state: Dict[str, Any]) -> str:
    msg = state["messages"][-1].content if state.get("messages") else ""
    if is_greeting(msg):
        return "fast_greeting_agent"
    if state.get("intent") == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"


async def generate_briefing(context: Optional[str] = None) -> str:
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

    res_text = await invoke_llm_async(llm, [HumanMessage(content=_truncate_prompt(prompt))])
    return res_text.strip()


class MAFSatriaWorkflow:
    """Pipeline Workflow MAF deterministik untuk Sub-Modul Satria Bot."""

    def compile(self) -> "MAFSatriaWorkflow":
        return self

    async def ainvoke(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        state = dict(initial_state)
        router_update = await satria_intent_router_node_async(state)
        state.update(router_update)

        branch = _route_satria_intent(state)
        if branch == "fast_greeting_agent":
            out = satria_fast_greeting_node(state)
            state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
            state["final_response"] = out.get("final_response", "")
            return state

        if branch == "complex_task_agent":
            out = await satria_complex_task_node_async(state)
            state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
            state["final_response"] = out.get("final_response", "")
            state["tool_domain"] = out.get("tool_domain", state.get("tool_domain", "general"))
            state = satria_context_memory_node(state)
            return state

        out = await satria_general_chat_node_async(state)
        state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
        state["final_response"] = out.get("final_response", "")
        return state

    def invoke(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        return run_coro_sync(self.ainvoke(initial_state))


satria_workflow = MAFSatriaWorkflow()
compiled_satria_app = satria_workflow.compile()


async def run_satria_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: Optional[str] = None,
    sender_name: Optional[str] = None,
    group_name: Optional[str] = None,
    history: Optional[list] = None,
    conversation_id: Optional[str] = None,
    persona: Optional[str] = None,
) -> str:
    """Entry point khusus untuk memproses pesan melalui MAF Workflow Sub-Modul Satria Bot."""
    initial_messages = build_initial_messages(message, history=history, max_tokens=4000, token_mgr=token_manager)

    initial_state: Dict[str, Any] = {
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
