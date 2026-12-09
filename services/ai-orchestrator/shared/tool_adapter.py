"""
Adapter Perkakas & Middleware Keamanan untuk Microsoft Agent Framework (MAF v1.19.0).
Menjembatani fungsi Python dan tool MCP menjadi `FunctionTool` MAF dengan dukungan:
1. Dual-mode `.invoke()` (kompatibel dengan panggilan sinkron `.invoke(dict)` maupun asinkron MAF).
2. OrchestratorFunctionSafetyMiddleware + MAFTelemetryGuardrails (Invariant #1, #4 & Storage Isolation).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from shared.maf_harness import (
    MAFTokenTrackerMiddleware,
    PromptInjectionScrubberMiddleware,
    SystemMessage,
    ToolExecutionTrackerMiddleware,
    af,
    ensure_core_agent_framework_importable,
    load_core_maf_module,
    to_maf_messages,
)

ensure_core_agent_framework_importable()
MAFTelemetryGuardrails = load_core_maf_module("telemetry").MAFTelemetryGuardrails  # noqa: E402

logger = logging.getLogger("maf.tool_adapter")
_SENTINEL = object()

_SUDO_PATTERN = re.compile(r"(?:^|[;&|\s])sudo(?:\s|$)", re.IGNORECASE)


class HybridFunctionTool(af.FunctionTool):
    """
    Turunan resmi `agent_framework.FunctionTool` yang tetap mendukung panggilan sinkron
    gaya lama `tool.invoke({"arg": val})` dari kode node Python maupun eksekusi asinkron
    native MAF (`await tool.invoke(arguments=..., context=...)`).
    """

    def invoke(  # type: ignore[override]
        self,
        input_data: Any = _SENTINEL,
        *,
        arguments: Any = None,
        context: Any = None,
        tool_call_id: Optional[str] = None,
        skip_parsing: bool = False,
        **kwargs: Any,
    ) -> Any:
        if input_data is not _SENTINEL:
            if self.func is None:
                raise RuntimeError(f"Tool '{self.name}' tidak memiliki callable func.")
            if isinstance(input_data, dict):
                call_kwargs = dict(input_data)
                call_kwargs.update(kwargs)
                res = self.func(**call_kwargs)
            else:
                res = self.func(input_data, **kwargs)
            if asyncio.iscoroutine(res):
                try:
                    asyncio.get_running_loop()
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        return pool.submit(asyncio.run, res).result()
                except RuntimeError:
                    return asyncio.run(res)
            return res

        return super().invoke(
            arguments=arguments,
            context=context,
            tool_call_id=tool_call_id,
            skip_parsing=skip_parsing,
            **kwargs,
        )


def hybrid_tool(
    func: Optional[Callable[..., Any]] = None,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    input_model: Any = None,
) -> Any:
    """Dekorator pengganti `@langchain_core.tools.tool` yang menghasilkan HybridFunctionTool MAF."""

    def _wrap(f: Callable[..., Any]) -> HybridFunctionTool:
        tool_name = name or getattr(f, "__name__", "mcp_tool")
        doc = (description or getattr(f, "__doc__", "") or "").strip()
        return HybridFunctionTool(
            name=tool_name,
            description=doc or tool_name,
            func=f,
            input_model=input_model,
        )

    if func is not None:
        return _wrap(func)
    return _wrap


def to_maf_tool(tool_obj: Any) -> Any:
    """Mengonversi objek tool (HybridFunctionTool, FunctionTool, atau StructuredTool/callable) ke HybridFunctionTool."""
    if isinstance(tool_obj, HybridFunctionTool):
        return tool_obj

    # TASK-355 Fase C: tool transport MCP (MCPStdioTool / MCPStreamableHTTPTool) sudah
    # MAF-native dan TIDAK punya `.func`, sehingga tidak boleh dibungkus HybridFunctionTool.
    if isinstance(tool_obj, (af.MCPStdioTool, af.MCPStreamableHTTPTool)):
        return tool_obj

    if isinstance(tool_obj, af.FunctionTool):
        return HybridFunctionTool(
            name=tool_obj.name,
            description=tool_obj.description or tool_obj.name,
            func=tool_obj.func,
            input_model=getattr(tool_obj, "input_model", None),
        )

    fn = getattr(tool_obj, "func", None) or getattr(tool_obj, "coroutine", None)
    if fn is None and callable(tool_obj):
        fn = tool_obj

    t_name = getattr(tool_obj, "name", None) or getattr(fn, "__name__", "mcp_tool")
    t_desc = getattr(tool_obj, "description", None) or (getattr(fn, "__doc__", "") or "").strip() or t_name
    t_schema = getattr(tool_obj, "args_schema", None) or getattr(tool_obj, "input_model", None)

    return HybridFunctionTool(
        name=str(t_name),
        description=str(t_desc),
        func=fn,
        input_model=t_schema,
    )


def to_maf_tools(tools_list: Iterable[Any]) -> List[HybridFunctionTool]:
    """Mengonversi daftar tool menjadi list HybridFunctionTool tanpa duplikasi nama."""
    converted: List[HybridFunctionTool] = []
    seen_names: set[str] = set()
    for t in tools_list:
        if t is None:
            continue
        maf_t = to_maf_tool(t)
        if maf_t.name not in seen_names:
            seen_names.add(maf_t.name)
            converted.append(maf_t)
    return converted


class OrchestratorFunctionSafetyMiddleware(af.FunctionMiddleware):
    """
    FunctionMiddleware keamanan (Harmony Harness) yang memblokir:
    - SQL destruktif tanpa WHERE / DROP / TRUNCATE (Invariant #1 AGENTS.md)
    - Penulisan ke direktori kode sumber (Rule #14 Storage Isolation)
    - Penggunaan perintah `sudo` pada argumen command/shell (Invariant #4 AGENTS.md)
    """

    @classmethod
    def check_arguments_safety(cls, tool_name: str, args: Dict[str, Any]) -> Optional[str]:
        if not isinstance(args, dict):
            return None

        for key in ("query", "sql", "statement"):
            val = args.get(key)
            if isinstance(val, str) and not MAFTelemetryGuardrails.validate_sql_safety(val):
                return (
                    f"[BLOCKED BY HARNESS GUARDRAIL] Query SQL destruktif pada tool '{tool_name}' "
                    "ditolak (Invariant #1: wajib konfirmasi 2-langkah)."
                )

        for key in ("target_file", "file_path", "path", "output_path"):
            val = args.get(key)
            if isinstance(val, str) and not MAFTelemetryGuardrails.validate_storage_path(val):
                return (
                    f"[BLOCKED BY HARNESS GUARDRAIL] Penulisan ke path '{val}' ditolak "
                    "(Rule #14: Storage Isolation — gunakan storage/ atau logs/)."
                )

        for key in ("command", "cmd", "script", "shell_command"):
            val = args.get(key)
            if isinstance(val, str) and _SUDO_PATTERN.search(val):
                return (
                    f"[BLOCKED BY HARNESS GUARDRAIL] Perintah 'sudo' pada tool '{tool_name}' "
                    "dilarang keras (Invariant #4)."
                )

        return None

    async def process(self, context: af.FunctionInvocationContext, call_next: Callable[[], Any]) -> None:
        tool_name = getattr(getattr(context, "function", None), "name", "unknown")
        raw_args = getattr(context, "arguments", {})
        args = raw_args.model_dump() if hasattr(raw_args, "model_dump") else (raw_args if isinstance(raw_args, dict) else {})

        rejection = self.check_arguments_safety(tool_name, args)
        if rejection:
            logger.warning("%s", rejection)
            context.result = rejection
            return

        await call_next()


def create_orchestrator_safety_middleware() -> List[Any]:
    """
    Mengembalikan daftar middleware keamanan lengkap untuk agen MAF orchestrator:
    1. `ToolApprovalMiddleware` dari `MAFTelemetryGuardrails`
    2. `OrchestratorFunctionSafetyMiddleware` untuk validasi argumen per pemanggilan fungsi.
    """
    return [
        MAFTelemetryGuardrails.create_safety_middleware(),
        OrchestratorFunctionSafetyMiddleware(),
    ]


def run_coro_sync(coro: Any) -> Any:
    """Menjalankan coroutine secara sinkron dengan fallback ThreadPoolExecutor bila loop sudah berjalan."""
    try:
        asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    except RuntimeError:
        return asyncio.run(coro)


async def invoke_llm_async(llm: Any, messages: Sequence[Any], cb: Any = None) -> str:
    """Memanggil klien LLM (MAFChatClientWrapper atau mock test) secara asinkron."""
    cfg = {"callbacks": [cb]} if cb else None
    if hasattr(llm, "ainvoke"):
        res = await llm.ainvoke(messages, config=cfg)
        return str(getattr(res, "content", res) or "")
    res = llm.invoke(messages, config=cfg)
    return str(getattr(res, "content", res) or "")


async def run_maf_agent_with_failover(
    llm: Any,
    agent_name: str,
    instructions: str,
    messages_history: Sequence[Any],
    tools: List[Any],
    max_iterations: int,
    task_id: str,
    agent_id: str,
) -> Tuple[str, List[str]]:
    """
    Menjalankan `agent_framework.Agent` dengan 5 pilar middleware harness
    (PromptInjectionScrubber, TokenTracker, ToolExecutionTracker, SafetyGuardrails)
    serta failover otomatis antar kandidat provider LLM.
    """
    maf_tools = to_maf_tools(tools)
    maf_history = to_maf_messages(messages_history)
    tracker_mw = ToolExecutionTrackerMiddleware()
    scrubber_mw = PromptInjectionScrubberMiddleware()
    safety_mws = create_orchestrator_safety_middleware()

    if hasattr(llm, "candidates") and hasattr(llm, "build_chat_client"):
        last_err: Optional[Exception] = None
        for idx, cand in enumerate(llm.candidates):
            if hasattr(llm, "build_shared_chat_client"):
                client, _ = llm.build_shared_chat_client(cand, max_iterations=max_iterations)
            else:
                client, _ = llm.build_chat_client(cand, max_iterations=max_iterations)
            token_mw = MAFTokenTrackerMiddleware(
                task_id=task_id,
                agent_id=agent_id,
                model_name=cand.get("model", "unknown"),
            )
            try:
                agent = af.Agent(
                    client=client,
                    name=agent_name,
                    instructions=instructions,
                    tools=maf_tools,
                    middleware=[scrubber_mw, token_mw, tracker_mw, *safety_mws],
                )
                session = agent.create_session()
                result = await agent.run(maf_history, session=session)
                return str(getattr(result, "text", result) or ""), list(tracker_mw.executed_tools)
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "[%s] Kandidat %s (%s) gagal (%d/%d): %s",
                    agent_name,
                    cand.get("provider"),
                    cand.get("model"),
                    idx + 1,
                    len(llm.candidates),
                    exc,
                )
        raise RuntimeError(f"Semua provider MAF {agent_name} gagal: {last_err}")

    if hasattr(llm, "chat_client"):
        token_mw = MAFTokenTrackerMiddleware(
            task_id=task_id,
            agent_id=agent_id,
            model_name=getattr(llm, "model_name", "unknown"),
        )
        agent = af.Agent(
            client=llm.chat_client,
            name=agent_name,
            instructions=instructions,
            tools=maf_tools,
            middleware=[scrubber_mw, token_mw, tracker_mw, *safety_mws],
        )
        session = agent.create_session()
        result = await agent.run(maf_history, session=session)
        return str(getattr(result, "text", result) or ""), list(tracker_mw.executed_tools)

    combined = [SystemMessage(content=instructions)] + list(messages_history)
    text = await invoke_llm_async(llm, combined)
    return text, list(tracker_mw.executed_tools)
