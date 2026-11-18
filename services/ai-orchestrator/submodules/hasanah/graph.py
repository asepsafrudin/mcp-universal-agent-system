"""
StateGraph & ReAct Agent khusus Sub-Modul Hasanah Bot (Perumahan Griya Hasanah Sukaasih).
Terisolasi penuh:
- Tidak memuat REGULATION_KEYWORDS atau doktrin Kemendagri
- Selalu menggunakan tool_domain='ghs' -> MemForge namespace 'ghs:komunitas:hasanah'
"""

import datetime
import operator
from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, trim_messages
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import create_react_agent

from shared.llm_provider import get_llm
from shared.text_utils import (
    _sanitize_message,
    _truncate_prompt,
    is_simple_greeting,
    is_greeting,
    token_manager,
)
from token_callback import TokenTrackerCallback
from mcp_tools import save_ltm_memory

try:
    from memory.hooks import remember_result_background, recall_context_sync
    _MEMFORGE_HOOKS_AVAILABLE = True
except ImportError:
    _MEMFORGE_HOOKS_AVAILABLE = False

    def remember_result_background(*args, **kwargs):
        pass

    def recall_context_sync(*args, **kwargs):
        return ""

from .prompts import (
    detect_ghs_rules_keywords,
    build_ghs_rules_injection,
    get_hasanah_persona,
)
from .tools import get_hasanah_tools


class HasanahAgentState(TypedDict):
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


_hasanah_agent_cache = {}


def hasanah_intent_router_node(state: HasanahAgentState) -> HasanahAgentState:
    print(f"[Hasanah/Router] Menganalisis pesan warga/petugas dari {_sanitize_message(state['user_id'])}")
    last_message = state["messages"][-1].content if state.get("messages") else ""

    if is_simple_greeting(last_message):
        return {"intent": "GENERAL_CHAT", "tool_domain": "ghs"}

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
    if detect_ghs_rules_keywords(last_message):
        intent = "COMPLEX_TASK"
    else:
        llm = get_llm(role="router", platform=state["platform"])
        if llm:
            try:
                cb = TokenTrackerCallback(
                    task_id=state.get("conversation_id", "unknown"),
                    agent_id=state.get("sender_id") or state.get("user_id", "unknown"),
                    model_name=getattr(llm, "model_name", "unknown"),
                )
                res = llm.invoke([HumanMessage(content=_truncate_prompt(prompt))], config={"callbacks": [cb]})
                if "COMPLEX" in res.content.strip().upper():
                    intent = "COMPLEX_TASK"
            except Exception as e:
                print(f"[Hasanah/Router] Fallback ke GENERAL_CHAT: {e}")

    return {"intent": intent, "tool_domain": "ghs"}


def hasanah_general_chat_node(state: HasanahAgentState) -> HasanahAgentState:
    print("[Hasanah/Agent] Masuk ke jalur General Chat GHS")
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
            if _MEMFORGE_HOOKS_AVAILABLE and state.get("messages"):
                try:
                    last_msg = state["messages"][-1].content
                    memforge_context = recall_context_sync(
                        user_message=last_msg,
                        tool_domain="ghs",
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
            response = f"Maaf, HasanahBot sedang mengalami gangguan koneksi. (Error: {e})"
    else:
        response = f"Echo (Mode Offline GHS): {state['messages'][-1].content}"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": "ghs",
    }


def hasanah_complex_task_node(state: HasanahAgentState) -> HasanahAgentState:
    print("[Hasanah/Agent] Masuk ke jalur Tugas Komunitas GHS")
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
                f"Jawab dengan informasi waktu yang akurat ini."
            )
            res = llm.invoke([HumanMessage(content=_truncate_prompt(prompt))])
            return {
                "messages": [AIMessage(content=res.content)],
                "final_response": res.content,
                "tool_domain": "ghs",
            }

        ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
        tools = get_hasanah_tools(
            effective_user_id=effective_user_id,
            sender_name=state.get("sender_name"),
            last_user_msg=last_user_msg,
        )

        cache_key = f"hasanah_{effective_user_id}_{ghs_rules_detected}_{len(tools)}"
        if cache_key in _hasanah_agent_cache:
            agent = _hasanah_agent_cache[cache_key]
        else:
            agent = create_react_agent(llm, tools=tools)
            _hasanah_agent_cache[cache_key] = agent

        group_context = ""
        if state.get("group_name"):
            group_context = (
                f"\n<group_info>\n"
                f"Saat ini kamu sedang merespons di dalam Grup WhatsApp warga GHS: '{state['group_name']}' "
                f"(ID Grup: {state['user_id']}).\n"
                f"Pesan ini dikirim oleh: {state.get('sender_name') or 'Warga/Petugas'} "
                f"(ID Pengirim: {state.get('sender_id')}).\n"
                f"</group_info>\n"
            )

        tool_instructions = ""
        if ghs_rules_detected:
            tool_instructions = f"\n{build_ghs_rules_injection()}"

        memforge_context = ""
        if _MEMFORGE_HOOKS_AVAILABLE and last_user_msg:
            try:
                memforge_context = recall_context_sync(
                    user_message=last_user_msg,
                    tool_domain="ghs",
                    user_id=effective_user_id,
                )
            except Exception as _rce:
                print(f"[Hasanah/MemForge] recall_context_sync non-fatal: {_rce}")

        mem_section = f"\n{memforge_context}" if memforge_context else ""
        sys_msg = SystemMessage(content=f"{persona}\n{group_context}\n{tool_instructions}{mem_section}")
        messages_for_agent = [sys_msg] + list(state["messages"])

        budget = 6000
        current_tokens = sum(token_manager.count_tokens(m.content) for m in messages_for_agent)
        while current_tokens > budget and len(messages_for_agent) > 2:
            removed = messages_for_agent.pop(1)
            current_tokens -= token_manager.count_tokens(removed.content)

        cb = TokenTrackerCallback(
            task_id=state.get("conversation_id", "unknown"),
            agent_id=effective_user_id,
            model_name=getattr(llm, "model_name", "unknown"),
        )
        result = agent.invoke({"messages": messages_for_agent}, config={"callbacks": [cb], "recursion_limit": 10})
        response = result["messages"][-1].content
    except Exception as e:
        response = f"(Error pada HasanahBot Agent: {e})"

    return {
        "messages": [AIMessage(content=response)],
        "final_response": response,
        "tool_domain": "ghs",
    }


def hasanah_fast_greeting_node(state: HasanahAgentState) -> dict:
    reply = "Halo! Saya HasanahBot (Asisten Warga & Keamanan Perumahan GHS). Ada yang bisa saya bantu?"
    return {
        "messages": [AIMessage(content=reply)],
        "final_response": reply,
        "tool_domain": "ghs",
    }


def hasanah_context_memory_node(state: HasanahAgentState) -> HasanahAgentState:
    """Menyimpan memori interaksi kompleks HasanahBot ke namespace terisolasi ghs:komunitas:hasanah."""
    final_response = state.get("final_response", "")
    user_id = state.get("user_id", "unknown")
    sender_name = state.get("sender_name", "")
    conversation_id = state.get("conversation_id", "")
    last_msg = state["messages"][-1].content if state.get("messages") else ""

    if not final_response:
        return state

    try:
        import json as _json
        import datetime as _dt

        ltm_content = _json.dumps(
            {
                "dense_content": f"[GHS] Warga/Petugas {sender_name or user_id} bertanya: "
                f"{last_msg[:200]}. Respons HasanahBot: {final_response[:300]}",
                "entities": [user_id, "ghs", sender_name or ""],
                "facts": [
                    "Domain: ghs",
                    f"Timestamp: {_dt.datetime.now().isoformat()}",
                ],
                "outcome": "success" if not final_response.startswith("❌") else "fail",
            },
            ensure_ascii=False,
        )
        save_ltm_memory.invoke(
            {
                "key": f"ghs_{user_id}_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "dense_content": ltm_content[:1800],
                "entities": _json.dumps([user_id, "ghs"]),
                "facts": _json.dumps(["domain:ghs"]),
                "outcome": "success",
            }
        )
    except Exception as e:
        print(f"[Hasanah/ContextMemory] Gagal simpan LTM (non-fatal): {e}")

    if _MEMFORGE_HOOKS_AVAILABLE:
        try:
            remember_result_background(
                user_message=last_msg,
                final_response=final_response,
                tool_domain="ghs",
                user_id=user_id,
                sender_name=sender_name,
                conversation_id=conversation_id or "",
            )
        except Exception as _mfe:
            print(f"[Hasanah/MemForge] remember_result_background non-fatal: {_mfe}")

    return state


def _route_hasanah_intent(state: HasanahAgentState) -> str:
    msg = state["messages"][-1].content if state.get("messages") else ""
    if is_greeting(msg):
        return "fast_greeting_agent"
    if state.get("intent") == "COMPLEX_TASK":
        return "complex_task_agent"
    return "general_chat_agent"


hasanah_workflow = StateGraph(HasanahAgentState)
hasanah_workflow.add_node("router", hasanah_intent_router_node)
hasanah_workflow.add_node("general_chat_agent", hasanah_general_chat_node)
hasanah_workflow.add_node("fast_greeting_agent", hasanah_fast_greeting_node)
hasanah_workflow.add_node("complex_task_agent", hasanah_complex_task_node)
hasanah_workflow.add_node("context_memory", hasanah_context_memory_node)

hasanah_workflow.set_entry_point("router")
hasanah_workflow.add_conditional_edges(
    "router",
    _route_hasanah_intent,
    {
        "complex_task_agent": "complex_task_agent",
        "general_chat_agent": "general_chat_agent",
        "fast_greeting_agent": "fast_greeting_agent",
    },
)
hasanah_workflow.add_edge("general_chat_agent", END)
hasanah_workflow.add_edge("fast_greeting_agent", END)
hasanah_workflow.add_edge("complex_task_agent", "context_memory")
hasanah_workflow.add_edge("context_memory", END)

compiled_hasanah_app = hasanah_workflow.compile()


async def run_hasanah_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: str = None,
    sender_name: str = None,
    group_name: str = None,
    history: list = None,
    conversation_id: str = None,
) -> str:
    """Entry point khusus untuk memproses pesan melalui LangGraph Sub-Modul Hasanah Bot."""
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
        print(f"[Hasanah/History] Trimming warning: {e}")

    initial_state = {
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
