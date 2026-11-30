"""
MAF Workflow & ReAct Agent khusus Sub-Modul Hasanah Bot (Perumahan Griya Hasanah Sukaasih).
Menggantikan StateGraph LangGraph dengan orkestrasi Microsoft Agent Framework (MAF v1.19.0)
beserta 5 Pilar Agent Harness:
- Terisolasi penuh pada domain 'ghs' -> MemForge namespace 'ghs:komunitas:hasanah'
- PromptInjectionScrubberMiddleware, MAFTokenTrackerMiddleware, ToolExecutionTrackerMiddleware
- ToolApprovalMiddleware + OrchestratorFunctionSafetyMiddleware (Harmony Guardrails)
"""

from __future__ import annotations

import asyncio
import datetime
import json as _json
import os
from typing import Any, Dict, Optional, Sequence, TypedDict

from mcp_tools import save_ltm_memory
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
from shared.observability import orchestrator_metrics, track_node
from token_callback import TokenTrackerCallback

from .prompts import (
    build_ghs_rules_injection,
    detect_ghs_rules_keywords,
    get_hasanah_persona,
)
from .tools import get_hasanah_tools


# Batas waktu berjenjang (dapat di-override env). Total orchestrator default 38 s
# sehingga rantai aman: LLM < orchestrator < gateway (40 s) < watchdog (45 s).
_ROUTER_LLM_TIMEOUT_SEC = float(os.getenv("HASANAH_ROUTER_LLM_TIMEOUT_SEC", "8"))
_GENERAL_LLM_TIMEOUT_SEC = float(os.getenv("HASANAH_GENERAL_LLM_TIMEOUT_SEC", "18"))
_COMPLEX_TIMEOUT_SEC = float(os.getenv("HASANAH_COMPLEX_TIMEOUT_SEC", "30"))
_LTM_SAVE_TIMEOUT_SEC = float(os.getenv("HASANAH_LTM_SAVE_TIMEOUT_SEC", "5"))
_COMPLEX_MAX_ITERATIONS = int(os.getenv("HASANAH_MAX_ITERATIONS", "6"))

# Kata kunci deterministik: bila cocok, tidak perlu memanggil LLM router.
_COMPLEX_INTENT_KEYWORDS = (
    "jam berapa", "hari apa", "tanggal berapa", "pukul berapa",
    "jadwal", "ronda", "iuran", "tagihan", "tunggakan", "bayar",
    "denda", "tamu", "patroli", "mutasi", "hadir", "alpha", "pengumuman",
    "aturan", "ad/art", "ad-art", "anggaran dasar", "anggaran rumah tangga",
    "cron", "anggota grup", "pesan terakhir", "ringkas", "rangkum",
    "http://", "https://", "cari di web", "googling", "cek internet",
    "berapa", "kapan", "siapa", "di mana", "dimana", "bagaimana cara",
    "tolong cek", "tolong carikan", "carikan",
)


def _classify_hasanah_intent(text: str) -> Optional[str]:
    """
    Klasifikasi deterministik sebelum fallback LLM.

    Return "COMPLEX_TASK", "GENERAL_CHAT", atau None (ambigu -> LLM).
    """
    normalized = (text or "").strip().lower()
    if not normalized:
        return "GENERAL_CHAT"
    if is_simple_greeting(normalized):
        return "GENERAL_CHAT"
    if normalized.startswith("!"):
        return "COMPLEX_TASK"
    if detect_ghs_rules_keywords(normalized):
        return "COMPLEX_TASK"
    if any(keyword in normalized for keyword in _COMPLEX_INTENT_KEYWORDS):
        return "COMPLEX_TASK"
    words = normalized.split()
    if "?" in normalized or len(words) >= 8:
        return None
    return "GENERAL_CHAT"


class HasanahAgentState(TypedDict):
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


def _build_safe_token_cb(state: Dict[str, Any], agent_id: str, llm: Any) -> TokenTrackerCallback:
    conversation = state.get("conversation_id") or "unknown"
    return TokenTrackerCallback(
        task_id=f"{conversation}@{agent_id}",
        agent_id="hasanah",
        model_name=getattr(llm, "model_name", "unknown"),
    )


@track_node("hasanah.router")
async def hasanah_intent_router_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print(f"[Hasanah/Router] Menganalisis pesan warga/petugas dari {_sanitize_message(state['user_id'])}")
    last_message = state["messages"][-1].content if state.get("messages") else ""

    # 1) Sapaan: tidak perlu LLM.
    if is_simple_greeting(last_message):
        orchestrator_metrics.increment("hasanah_router_route_total", route="greeting")
        return {"intent": "GENERAL_CHAT", "tool_domain": "ghs"}

    # 2) Aturan deterministik: perintah/jadwal/iuran/aturan/URL langsung COMPLEX.
    rule_intent = _classify_hasanah_intent(last_message)
    if rule_intent is not None:
        orchestrator_metrics.increment("hasanah_router_route_total", route="rule")
        return {"intent": rule_intent, "tool_domain": "ghs"}

    # 3) Fallback LLM hanya untuk pesan ambigu, dengan batas waktu ketat.
    prompt = f"""
You are an intent router for HasanahBot (asisten warga & keamanan Perumahan Griya Hasanah Sukaasih / GHS).
Classify the user message into EXACTLY ONE of these two intents:

1. COMPLEX_TASK
Select this if the user asks about:
- Current time, date, or day ("jam berapa", "hari apa", "tanggal berapa").
- Jadwal ronda, iuran kas RT, pengumuman warga, aturan/AD-ART perumahan, denda, tamu, atau keamanan.
- Group members or recent WhatsApp messages.
- Searching the web or summarizing a URL.

2. GENERAL_CHAT
Select this for casual chat, greetings, or general conversation among neighbors/security officers.

User message: {last_message}

Return ONLY the exact string: GENERAL_CHAT or COMPLEX_TASK.
"""
    intent = "GENERAL_CHAT"
    route = "llm_unavailable"
    llm = get_llm(role="router", platform=state["platform"])
    if llm:
        try:
            cb = _build_safe_token_cb(state, state.get("sender_id") or state.get("user_id", "unknown"), llm)
            scrubbed_prompt, _ = scrub_prompt_injection(_truncate_prompt(prompt))
            raw_intent = await asyncio.wait_for(
                invoke_llm_async(llm, [HumanMessage(content=scrubbed_prompt)], cb=cb),
                timeout=_ROUTER_LLM_TIMEOUT_SEC,
            )
            route = "llm"
            if "COMPLEX" in raw_intent.strip().upper():
                intent = "COMPLEX_TASK"
        except asyncio.TimeoutError:
            route = "llm_timeout"
            print(f"[Hasanah/Router] LLM router timeout {_ROUTER_LLM_TIMEOUT_SEC:.1f}s; fallback GENERAL_CHAT")
        except Exception as exc:
            route = "llm_error"
            print(f"[Hasanah/Router] Fallback ke GENERAL_CHAT: {exc}")

    orchestrator_metrics.increment("hasanah_router_route_total", route=route)
    return {"intent": intent, "tool_domain": "ghs"}


def hasanah_intent_router_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(hasanah_intent_router_node_async(state))


@track_node("hasanah.general_chat")
async def hasanah_general_chat_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print("[Hasanah/Agent] Masuk ke jalur General Chat GHS (MAF)")
    llm = get_llm(role="chat", platform=state["platform"])
    if llm:
        try:
            effective_user_id = (
                state.get("sender_id")
                if state.get("group_name") and state.get("sender_id")
                else state["user_id"]
            )
            persona = get_hasanah_persona(
                effective_user_id, state["platform"], sender_name=state.get("sender_name")
            )

            memforge_context = ""
            if state.get("messages"):
                last_msg = state["messages"][-1].content
                memforge_context = await MemForgeContextAdapter.recall_async(
                    user_message=last_msg,
                    tool_domain="ghs",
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
            response = await asyncio.wait_for(
                invoke_llm_async(llm, [sys_msg] + sanitized_msgs, cb=cb),
                timeout=_GENERAL_LLM_TIMEOUT_SEC,
            )
        except asyncio.TimeoutError:
            response = (
                "⚠️ Maaf, proses jawaban memakan waktu terlalu lama. "
                "Silakan coba lagi dengan pesan yang lebih singkat."
            )
        except Exception as exc:
            response = f"Maaf, HasanahBot sedang mengalami gangguan koneksi. (Error: {exc})"
    else:
        response = f"Echo (Mode Offline GHS): {state['messages'][-1].content}"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": "ghs",
    }


def hasanah_general_chat_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(hasanah_general_chat_node_async(state))


@track_node("hasanah.complex_task")
async def hasanah_complex_task_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    print("[Hasanah/Agent] Masuk ke jalur Tugas Komunitas GHS (MAF Harness)")
    last_user_msg = state["messages"][-1].content if state.get("messages") else ""
    last_message_lower = last_user_msg.lower()

    llm = get_llm(role="complex", platform=state["platform"])
    if not llm:
        return {
            "messages": [AIMessage(content="(Mode Offline GHS)")],
            "final_response": "(Mode Offline GHS)",
            "tool_domain": "ghs",
        }

    try:
        effective_user_id = (
            state.get("sender_id")
            if state.get("group_name") and state.get("sender_id")
            else state["user_id"]
        )
        persona = get_hasanah_persona(
            effective_user_id, state["platform"], sender_name=state.get("sender_name")
        )

        time_keywords = ["jam berapa", "hari apa", "tanggal berapa", "sekarang", "waktu", "date", "time"]
        if any(kw in last_message_lower for kw in time_keywords):
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            prompt = (
                f"{persona}\n\n"
                f"Pertanyaan pengguna: {last_user_msg}\n\n"
                f"Waktu saat ini: {now}\n\n"
                "Jawab dengan informasi waktu yang akurat ini."
            )
            cb = _build_safe_token_cb(state, effective_user_id, llm)
            reply = await invoke_llm_async(llm, [HumanMessage(content=_truncate_prompt(prompt))], cb=cb)
            return {
                "messages": [AIMessage(content=reply)],
                "final_response": reply,
                "tool_domain": "ghs",
            }

        ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
        tools = get_hasanah_tools(
            effective_user_id=effective_user_id,
            sender_name=state.get("sender_name"),
            last_user_msg=last_user_msg,
        )

        group_context = ""
        if state.get("group_name"):
            group_context = (
                f"\n<group_info>\n"
                f"Saat ini kamu sedang merespons di dalam Grup WhatsApp warga GHS: '{state['group_name']}' "
                f"(ID Grup: {state['user_id']}).\n"
                f"Pesan ini dikirim oleh: {state.get('sender_name') or 'Warga/Petugas'} "
                f"(ID Pengirim: {state.get('sender_id')}).\n"
                "</group_info>\n"
            )

        tool_instructions = f"\n{build_ghs_rules_injection()}" if ghs_rules_detected else ""

        memforge_context = ""
        if last_user_msg:
            memforge_context = await MemForgeContextAdapter.recall_async(
                user_message=last_user_msg,
                tool_domain="ghs",
                user_id=effective_user_id,
            )

        cron_keywords = ["cron", "crontab", "tugas berkala", "tugas terjadwal", "jadwal cron", "pengingat"]
        is_cron_query = any(kw in last_message_lower for kw in cron_keywords)
        cron_context = ""
        if is_cron_query:
            from mcp_tools import check_cron_jobs
            try:
                cron_data = check_cron_jobs.invoke({}) if hasattr(check_cron_jobs, "invoke") else check_cron_jobs()
                cron_context = f"\n[REAL_TIME_CRON_JOBS]\n{cron_data}\n[/REAL_TIME_CRON_JOBS]\n"
            except Exception as e:
                cron_context = f"\n[REAL_TIME_CRON_JOBS]\nGagal membaca status cron: {e}\n[/REAL_TIME_CRON_JOBS]\n"

        mem_section = f"\n{memforge_context}" if memforge_context else ""
        sys_prompt = f"{persona}\n{group_context}\n{tool_instructions}{cron_context}{mem_section}"

        sys_tokens = token_manager.count_tokens(sys_prompt)
        history_budget = max(1000, 6000 - sys_tokens)
        trimmed_history = trim_messages_by_budget(
            list(state["messages"]),
            max_tokens=history_budget,
            token_mgr=token_manager,
        )

        response, _ = await asyncio.wait_for(
            run_maf_agent_with_failover(
                llm=llm,
                agent_name="HasanahBotAgent",
                instructions=sys_prompt,
                messages_history=trimmed_history,
                tools=tools,
                max_iterations=_COMPLEX_MAX_ITERATIONS,
                task_id=f"{state.get('conversation_id') or 'unknown'}@{effective_user_id}",
                agent_id="hasanah",
            ),
            timeout=_COMPLEX_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        response = (
            "⚠️ Maaf, permintaan ini memakan waktu terlalu lama. "
            "Silakan coba lagi dengan pertanyaan yang lebih singkat."
        )
    except Exception as exc:
        response = f"(Error pada HasanahBot Agent: {exc})"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": "ghs",
    }


def hasanah_complex_task_node(state: Dict[str, Any]) -> Dict[str, Any]:
    return run_coro_sync(hasanah_complex_task_node_async(state))


def hasanah_fast_greeting_node(state: Dict[str, Any]) -> Dict[str, Any]:
    reply = "Halo! Saya HasanahBot (Asisten Warga & Keamanan Perumahan GHS). Ada yang bisa saya bantu?"
    return {
        "messages": [AIMessage(content=reply)],
        "final_response": reply,
        "tool_domain": "ghs",
    }


@track_node("hasanah.context_memory")
async def hasanah_context_memory_node_async(state: Dict[str, Any]) -> Dict[str, Any]:
    """Menyimpan memori interaksi kompleks HasanahBot ke namespace terisolasi ghs:komunitas:hasanah."""
    final_response = state.get("final_response", "")
    user_id = state.get("user_id", "unknown")
    sender_name = state.get("sender_name", "")
    conversation_id = state.get("conversation_id", "")
    last_msg = state["messages"][-1].content if state.get("messages") else ""

    if not final_response:
        return state

    try:
        ltm_content = _json.dumps(
            {
                "dense_content": f"[GHS] Warga/Petugas {sender_name or user_id} bertanya: "
                f"{last_msg[:200]}. Respons HasanahBot: {final_response[:300]}",
                "entities": [user_id, "ghs", sender_name or ""],
                "facts": [
                    "Domain: ghs",
                    f"Timestamp: {datetime.datetime.now().isoformat()}",
                ],
                "outcome": "success" if not final_response.startswith("❌") else "fail",
            },
            ensure_ascii=False,
        )
        payload = {
            "key": f"ghs_{user_id}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "dense_content": ltm_content[:1800],
            "entities": _json.dumps([user_id, "ghs"]),
            "facts": _json.dumps(["domain:ghs"]),
            "outcome": "success",
        }
        # Simpan LTM (embedding HTTP + PostgreSQL) di luar event loop agar
        # tidak memblokir permintaan lain; batasi agar tidak memperpanjang respons.
        await asyncio.wait_for(
            asyncio.to_thread(save_ltm_memory.invoke, payload),
            timeout=_LTM_SAVE_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        print(f"[Hasanah/ContextMemory] Simpan LTM > {_LTM_SAVE_TIMEOUT_SEC:.1f}s (dilewati, non-fatal)")
    except Exception as exc:
        print(f"[Hasanah/ContextMemory] Gagal simpan LTM (non-fatal): {exc}")

    MemForgeContextAdapter.remember(
        user_message=last_msg,
        final_response=final_response,
        tool_domain="ghs",
        user_id=user_id,
        sender_name=sender_name,
        conversation_id=conversation_id or "",
    )
    return state


def hasanah_context_memory_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Shim sinkron (kompatibilitas) untuk pemanggil non-async."""
    return run_coro_sync(hasanah_context_memory_node_async(state))


def _route_hasanah_intent(state: Dict[str, Any]) -> str:
    msg = state["messages"][-1].content if state.get("messages") else ""
    if is_greeting(msg):
        return "fast_greeting_agent"
    if state.get("intent") == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"


class MAFHasanahWorkflow:
    """Pipeline Workflow MAF deterministik untuk Sub-Modul Hasanah Bot."""

    def compile(self) -> "MAFHasanahWorkflow":
        return self

    async def ainvoke(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        state = dict(initial_state)
        router_update = await hasanah_intent_router_node_async(state)
        state.update(router_update)

        branch = _route_hasanah_intent(state)
        if branch == "fast_greeting_agent":
            out = hasanah_fast_greeting_node(state)
            state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
            state["final_response"] = out.get("final_response", "")
            state["tool_domain"] = out.get("tool_domain", "ghs")
            return state

        if branch == "complex_task_agent":
            out = await hasanah_complex_task_node_async(state)
            state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
            state["final_response"] = out.get("final_response", "")
            state["tool_domain"] = out.get("tool_domain", "ghs")
            state = await hasanah_context_memory_node_async(state)
            return state

        out = await hasanah_general_chat_node_async(state)
        state["messages"] = list(state.get("messages", [])) + list(out.get("messages", []))
        state["final_response"] = out.get("final_response", "")
        state["tool_domain"] = out.get("tool_domain", "ghs")
        return state

    def invoke(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        return run_coro_sync(self.ainvoke(initial_state))


hasanah_workflow = MAFHasanahWorkflow()
compiled_hasanah_app = hasanah_workflow.compile()


async def run_hasanah_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: Optional[str] = None,
    sender_name: Optional[str] = None,
    group_name: Optional[str] = None,
    history: Optional[list] = None,
    conversation_id: Optional[str] = None,
) -> str:
    """Entry point khusus untuk memproses pesan melalui MAF Workflow Sub-Modul Hasanah Bot."""
    initial_messages = build_initial_messages(message, history=history, max_tokens=4000, token_mgr=token_manager)

    initial_state: Dict[str, Any] = {
        "messages": initial_messages,
        "user_id": user_id,
        "platform": platform,
        "sender_id": sender_id,
        "sender_name": sender_name,
        "group_name": group_name,
        "conversation_id": conversation_id,
        "ecc_persona": None,
        "intent": "",
        "final_response": "",
        "tool_domain": "ghs",
    }

    result = await compiled_hasanah_app.ainvoke(initial_state)
    return result["final_response"]
